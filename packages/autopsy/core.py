"""Deterministic planning and evidence-first analysis primitives."""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any

PERTURBATIONS: dict[str, dict[str, Any]] = {
    "camera": {"translation_m": [0.01, 0.04], "rotation_deg": [2, 10], "fov_delta_deg": [2, 12]},
    "robot_pose": {"joint_delta_rad": [0.02, 0.12], "ee_translation_m": [0.005, 0.04]},
    "object_layout": {"translation_m": [0.01, 0.08], "rotation_deg": [3, 25]},
    "language": {"method": "reviewed_equivalent_instruction", "requires_review": True},
    "lighting": {"intensity_scale": [0.7, 1.3], "color_temperature_k": [3500, 7000]},
    "background": {"material_change": "configured_simulator_material", "distractors": [0, 3]},
    "sensor_noise": {"image_sigma": [0.0, 0.03], "latency_ms": [0, 100], "frame_dropout": [0.0, 0.1]},
}


def stable_hash(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def make_plan(config: dict[str, Any]) -> dict[str, Any]:
    """Create paired baseline/one-factor plan. Plans are not experiment results."""
    tasks = config.get("tasks", [])
    seeds = config.get("seeds", [])
    families = config.get("perturbations", [])
    severity = config.get("severity", "moderate")
    if not tasks or not seeds:
        raise ValueError("Experiment needs at least one task and one seed.")
    if len(set(tasks)) != len(tasks):
        raise ValueError("Experiment task identifiers must be unique.")
    if len(set(seeds)) != len(seeds):
        raise ValueError("Experiment seeds must be unique.")
    if len(set(families)) != len(families):
        raise ValueError("Perturbation families must be unique; use severity allocation for repeated family levels.")
    if severity not in ("mild", "moderate", "severe"):
        raise ValueError("Perturbed severity must be mild, moderate or severe.")
    for seed in seeds:
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise ValueError("Seeds must be non-negative integers.")
    if any(not isinstance(task, str) or not task.strip() for task in tasks):
        raise ValueError("Task identifiers must be non-empty strings.")
    allocation = config.get("allocation", "cross_product")
    if allocation not in ("cross_product", "balanced_seed_to_task"):
        raise ValueError("allocation must be cross_product or balanced_seed_to_task.")
    if allocation == "balanced_seed_to_task" and len(seeds) < len(tasks):
        raise ValueError("balanced_seed_to_task needs at least as many seeds as tasks.")
    unknown = sorted(set(families) - PERTURBATIONS.keys())
    if unknown:
        raise ValueError(f"Unknown perturbation family: {', '.join(unknown)}")
    cases: list[dict[str, Any]] = []
    if allocation == "balanced_seed_to_task":
        task_seed_pairs = [(tasks[index % len(tasks)], seed) for index, seed in enumerate(seeds)]
    else:
        task_seed_pairs = [(task, seed) for task in tasks for seed in seeds]
    for task, seed in task_seed_pairs:
        cases.append({"task_id": task, "seed": int(seed), "condition": "nominal", "perturbation": None, "severity": "nominal"})
        for family in families:
            cases.append({"task_id": task, "seed": int(seed), "condition": "perturbed", "perturbation": family, "severity": severity})
    experiment_spec = {key: config[key] for key in sorted(config)}
    experiment_id = stable_hash(experiment_spec)[:16]
    rollouts = []
    for case in cases:
        identity = {"experiment_id": experiment_id, **case}
        rollouts.append({"rollout_id": stable_hash(identity)[:20], **case})
    return {
        "schema_version": "1.0.0", "experiment_id": experiment_id,
        "manifest_hash": stable_hash(experiment_spec), "status": "planned",
        "provenance": {"kind": "experiment_plan", "results_available": False},
        "config": config, "planned_rollouts": len(rollouts), "completed_rollouts": 0,
        "rollouts": rollouts,
    }


def wilson_interval(successes: int, trials: int, z: float = 1.959963984540054) -> tuple[float, float] | None:
    if trials <= 0 or successes < 0 or successes > trials:
        return None
    p = successes / trials
    denom = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / denom
    margin = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denom
    return max(0.0, center - margin), min(1.0, center + margin)


def classify_failure(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Apply explicit rules; absent supporting telemetry stays unknown."""
    rules = [
        ("grasp", "object_dropped", "Object was dropped after grasp contact."),
        ("grasp", "grasp_not_established", "Grasp contact was not established."),
        ("execution", "collision", "A collision event was recorded."),
        ("target_selection", "wrong_object_contact", "Contact was recorded with a non-target object."),
        ("recovery", "recoverable_event_unrecovered", "A recoverable event was followed by a missed recovery opportunity."),
    ]
    for category, event_type, rationale in rules:
        event = next((e for e in events if e.get("type") == event_type and e.get("evidence")), None)
        if event:
            return {"primary_class": category, "onset_s": event.get("timestamp_s"), "evidence": event["evidence"], "rule": event_type, "rule_version": "1", "evidence_complete": True}
    return {"primary_class": "unknown_or_ambiguous", "onset_s": None, "evidence": [], "rule": "insufficient_evidence", "rule_version": "1", "evidence_complete": False}


def paired_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize only observed boolean outcomes, keeping missing data visible."""
    by_condition: dict[str, list[bool]] = {}
    for row in rows:
        if isinstance(row.get("success"), bool):
            by_condition.setdefault(row["condition"], []).append(row["success"])
    summary = {}
    for condition, outcomes in by_condition.items():
        n = len(outcomes)
        successes = sum(outcomes)
        ci = wilson_interval(successes, n)
        summary[condition] = {"n": n, "successes": successes, "rate": successes / n, "wilson_95": list(ci) if ci else None}
    return {"conditions": summary, "available": bool(summary), "source_rollout_count": len(rows)}
