"""Paired outcome analysis and deterministic, evidence-limited verdicts."""
from __future__ import annotations

import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from typing import Any

from .core import wilson_interval
from .core import classify_failure

VALID_OUTCOMES = {
    "success", "policy_failure", "invalid_environment", "simulator_error",
    "inference_error", "user_cancelled", "incomplete_execution",
}
VALID_KINDS = {"simulated_evaluation", "synthetic_test_fixture"}


def validate_observations(plan: dict[str, Any], result: dict[str, Any], *, allow_fixture: bool = False) -> list[dict[str, Any]]:
    """Validate an observation export against the exact planned rollout identities."""
    if result.get("schema_version") != "1.0.0":
        raise ValueError("Unsupported results schema_version; expected 1.0.0.")
    if result.get("experiment_id") != plan.get("experiment_id"):
        raise ValueError("Result experiment_id does not match the stored plan.")
    provenance_value = result.get("provenance")
    if not isinstance(provenance_value, dict):
        raise ValueError("provenance must be a JSON object.")
    provenance: dict[str, Any] = provenance_value
    kind = provenance.get("kind")
    if kind not in VALID_KINDS:
        raise ValueError("provenance.kind must be simulated_evaluation or synthetic_test_fixture.")
    if kind == "synthetic_test_fixture" and not allow_fixture:
        raise ValueError("Synthetic fixtures cannot be ingested as evaluation results; use the explicit fixture option only for tests.")
    if kind == "simulated_evaluation":
        required_provenance = ("environment_revision", "simulator_version", "model_revision", "model_weight_hash", "execution_environment")
        missing = [key for key in required_provenance if not provenance.get(key)]
        if missing:
            raise ValueError(f"Simulated results require provenance fields: {', '.join(missing)}.")
        weight_hash = str(provenance["model_weight_hash"]).removeprefix("sha256:")
        if len(weight_hash) != 64 or any(char not in "0123456789abcdefABCDEF" for char in weight_hash):
            raise ValueError("model_weight_hash must be a SHA-256 hexadecimal digest.")
        planned_model = (plan.get("config") or {}).get("model", {})
        if planned_model.get("revision") and provenance["model_revision"] != planned_model["revision"]:
            raise ValueError("Observed model revision differs from the configured plan revision.")
        planned_environment = (plan.get("config") or {}).get("environment", {})
        if planned_environment.get("revision") and provenance["environment_revision"] != planned_environment["revision"]:
            raise ValueError("Observed environment revision differs from the configured plan revision.")
    incoming = result.get("rollouts")
    if not isinstance(incoming, list) or not incoming:
        raise ValueError("Result export must contain a non-empty rollouts array.")
    expected = {r["rollout_id"]: r for r in plan["rollouts"]}
    seen: set[str] = set()
    validated: list[dict[str, Any]] = []
    for row in incoming:
        if not isinstance(row, dict):
            raise ValueError("Each rollout result must be a JSON object.")
        rid = row.get("rollout_id")
        if not isinstance(rid, str):
            raise ValueError("Each rollout requires a string rollout_id.")
        if rid not in expected:
            raise ValueError(f"Rollout {rid!r} is not part of this experiment plan.")
        if rid in seen:
            raise ValueError(f"Duplicate rollout_id in result export: {rid}.")
        seen.add(rid)
        scheduled = expected[rid]
        if isinstance(row.get("seed"), bool) or not isinstance(row.get("seed"), int):
            raise ValueError(f"Rollout {rid}: seed must be an integer.")
        for key in ("task_id", "seed", "condition", "perturbation", "severity"):
            if row.get(key) != scheduled.get(key):
                raise ValueError(f"Rollout {rid}: {key} does not match the experiment plan.")
        outcome = row.get("outcome_status")
        if outcome not in VALID_OUTCOMES:
            raise ValueError(f"Rollout {rid}: invalid outcome_status {outcome!r}.")
        success = row.get("success")
        expected_success = True if outcome == "success" else False if outcome == "policy_failure" else None
        if success is not expected_success:
            raise ValueError(f"Rollout {rid}: success must be {expected_success!r} for outcome_status {outcome!r}.")
        if not isinstance(row.get("events", []), list):
            raise ValueError(f"Rollout {rid}: events must be an array.")
        normalized = {**row, "provenance_kind": kind, "source_provenance": provenance}
        if outcome == "policy_failure":
            normalized["classification"] = classify_failure(row.get("events", []))
        validated.append(normalized)
    return validated


def _wilson(successes: int, trials: int) -> list[float] | None:
    interval = wilson_interval(successes, trials)
    return list(interval) if interval else None


def _paired_test(degraded: int, improved: int) -> float | None:
    n = degraded + improved
    if not n:
        return None
    tail = sum(math.comb(n, k) for k in range(min(degraded, improved) + 1)) / (2**n)
    return min(1.0, 2 * tail)


def _bootstrap_difference(pairs: list[tuple[str, bool, bool]], seed_material: str, replicates: int = 2000) -> dict[str, Any] | None:
    if len(pairs) < 2:
        return None
    seed = int.from_bytes(hashlib.sha256(seed_material.encode()).digest()[:8], "big")
    rng = random.Random(seed)
    tasks: dict[str, list[tuple[bool, bool]]] = defaultdict(list)
    for task, base, perturbed in pairs:
        tasks[task].append((base, perturbed))
    task_ids = sorted(tasks)
    differences: list[float] = []
    for _ in range(replicates):
        sample: list[tuple[bool, bool]] = []
        sampled_tasks = [rng.choice(task_ids) for _ in task_ids] if len(task_ids) > 1 else task_ids
        for task in sampled_tasks:
            bucket = tasks[task]
            sample.extend(rng.choice(bucket) for _ in bucket)
        if sample:
            differences.append(sum(a for a, _ in sample) / len(sample) - sum(b for _, b in sample) / len(sample))
    differences.sort()
    low = differences[int(0.025 * (len(differences) - 1))]
    high = differences[int(0.975 * (len(differences) - 1))]
    return {"low": low, "high": high, "replicates": replicates, "method": "task_cluster_paired_bootstrap" if len(task_ids) > 1 else "paired_seed_bootstrap", "seed": seed}


def analyze_rollouts(experiment: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Analyze only valid observed policy outcomes and expose infrastructure failures."""
    outcomes = [r for r in rows if r.get("outcome_status") in ("success", "policy_failure")]
    infrastructure = Counter(r.get("outcome_status") for r in rows if r.get("outcome_status") not in ("success", "policy_failure"))
    by_condition: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in outcomes:
        by_condition[row["condition"]].append(row)
    baseline = by_condition.get("nominal", [])
    base_n = len(baseline)
    base_successes = sum(r["success"] for r in baseline)
    base_rate = base_successes / base_n if base_n else None
    baseline_stats = {"n": base_n, "successes": base_successes, "rate": base_rate, "wilson_95": _wilson(base_successes, base_n)} if base_n else None

    baseline_by_key = {(r["task_id"], r["seed"]): r for r in baseline}
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in outcomes:
        if row["condition"] == "perturbed":
            groups[(row.get("perturbation") or "unspecified", row["severity"])].append(row)

    robustness: list[dict[str, Any]] = []
    failure_classes: Counter[str] = Counter()
    failure_groups: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    for row in rows:
        if row.get("outcome_status") == "policy_failure":
            classification = row.get("classification") or {}
            primary_class = classification.get("primary_class", "unknown_or_ambiguous")
            failure_classes[primary_class] += 1
            if row.get("condition") == "perturbed":
                failure_groups[(row.get("perturbation") or "unspecified", row.get("severity", "unknown"))][primary_class] += 1

    for (family, severity), group in sorted(groups.items()):
        paired: list[tuple[str, bool, bool]] = []
        for row in group:
            base = baseline_by_key.get((row["task_id"], row["seed"]))
            if base:
                paired.append((row["task_id"], bool(base["success"]), bool(row["success"])))
        n = len(paired)
        pert_successes = sum(int(p) for _, _, p in paired)
        base_paired_successes = sum(int(b) for _, b, _ in paired)
        baseline_paired_rate = base_paired_successes / n if n else None
        pert_rate = pert_successes / n if n else None
        degraded = sum(b and not p for _, b, p in paired)
        improved = sum(not b and p for _, b, p in paired)
        valid_baseline_pairs = base_paired_successes
        retained = (pert_rate / baseline_paired_rate) if baseline_paired_rate not in (None, 0) and pert_rate is not None else None
        boot = _bootstrap_difference(paired, f"{experiment['experiment_id']}:{family}:{severity}")
        robustness.append({
            "perturbation": family, "severity": severity,
            "baseline": {"n": n, "successes": base_paired_successes, "rate": baseline_paired_rate, "wilson_95": _wilson(base_paired_successes, n)} if n else None,
            "perturbed": {"n": n, "successes": pert_successes, "rate": pert_rate, "wilson_95": _wilson(pert_successes, n)} if n else None,
            "paired_n": n, "baseline_success_to_perturbed_failure": degraded,
            "baseline_failure_to_perturbed_success": improved,
            "absolute_degradation": baseline_paired_rate - pert_rate if baseline_paired_rate is not None and pert_rate is not None else None,
            "robustness_retention": retained,
            "paired_breakage_rate": degraded / valid_baseline_pairs if valid_baseline_pairs else None,
            "paired_breakage_wilson_95": _wilson(degraded, valid_baseline_pairs),
            "paired_bootstrap_95": boot, "mcnemar_exact_p": _paired_test(degraded, improved),
            "paired_breakage_denominator": valid_baseline_pairs,
        })
    matched_by_family = {f"{family}@{severity}": metric for (family, severity), metric in zip(sorted(groups), robustness)}
    task_metrics: dict[str, dict[str, Any]] = defaultdict(lambda: {"n": 0, "successes": 0})
    for row in outcomes:
        metric = task_metrics[row["task_id"]]
        metric["n"] += 1
        metric["successes"] += int(row["success"])
    for metric in task_metrics.values():
        metric["rate"] = metric["successes"] / metric["n"] if metric["n"] else None
        metric["wilson_95"] = _wilson(metric["successes"], metric["n"])

    valid_pairs = sum(int(m["paired_n"]) for m in robustness)
    failure_cases: list[dict[str, Any]] = []
    for row in rows:
        if row.get("outcome_status") == "policy_failure":
            classification = row.get("classification") or {}
            failure_cases.append({
                "rollout_id": row["rollout_id"], "task_id": row["task_id"],
                "perturbation": row.get("perturbation"), "severity": row["severity"],
                "primary_class": classification.get("primary_class", "unknown_or_ambiguous"),
                "onset_s": classification.get("onset_s"), "evidence": classification.get("evidence", []),
                "rule": classification.get("rule"), "rule_version": classification.get("rule_version"),
                "evidence_complete": classification.get("evidence_complete", False),
            })
    provenance_values = {json.dumps(row.get("source_provenance", {"kind": row.get("provenance_kind", "unknown")}), sort_keys=True) for row in rows}
    provenance = json.loads(next(iter(provenance_values))) if len(provenance_values) == 1 else ({"kind": "mixed", "sources": [json.loads(value) for value in sorted(provenance_values)]} if provenance_values else experiment.get("provenance", {}))
    paired_metrics: list[dict[str, Any]] = [metric for metric in robustness if metric["paired_n"]]
    macro_baseline: list[float] = [float(metric["baseline"]["rate"]) for metric in paired_metrics]
    macro_perturbed: list[float] = [float(metric["perturbed"]["rate"]) for metric in paired_metrics]
    macro_breakage: list[float] = [float(metric["paired_breakage_rate"]) for metric in paired_metrics if metric["paired_breakage_rate"] is not None]
    denominators = sum(int(metric["paired_n"]) for metric in paired_metrics)
    micro_base_successes = sum(int(metric["baseline"]["successes"]) for metric in paired_metrics)
    micro_pert_successes = sum(int(metric["perturbed"]["successes"]) for metric in paired_metrics)
    micro_breakage = sum(int(metric["baseline_success_to_perturbed_failure"]) for metric in paired_metrics)
    micro_base_breakage_denominator = sum(int(metric["paired_breakage_denominator"]) for metric in paired_metrics)
    failure_onsets = sorted(float(item["onset_s"]) for item in failure_cases if isinstance(item["onset_s"], (int, float)) and not isinstance(item["onset_s"], bool))
    latency_values = sorted(float(row["inference_latency_ms"]) for row in rows if isinstance(row.get("inference_latency_ms"), (int, float)) and row["inference_latency_ms"] >= 0)
    aggregate_metrics = {
        "micro": {
            "definition": "pool all valid matched rollout-condition pairs; a shared nominal case is counted once for each perturbation condition",
            "paired_n": denominators,
            "baseline_success_rate": micro_base_successes / denominators if denominators else None,
            "perturbed_success_rate": micro_pert_successes / denominators if denominators else None,
            "paired_breakage_rate": micro_breakage / micro_base_breakage_denominator if micro_base_breakage_denominator else None,
            "paired_breakage_denominator": micro_base_breakage_denominator,
        },
        "macro": {
            "definition": "unweighted mean of condition-level paired rates",
            "condition_count": len(paired_metrics),
            "baseline_success_rate": sum(macro_baseline) / len(macro_baseline) if macro_baseline else None,
            "perturbed_success_rate": sum(macro_perturbed) / len(macro_perturbed) if macro_perturbed else None,
            "paired_breakage_rate": sum(macro_breakage) / len(macro_breakage) if macro_breakage else None,
        },
        "failure_onset_seconds": {"n": len(failure_onsets), "median": _quantile(failure_onsets, 0.5), "p90": _quantile(failure_onsets, 0.9)},
        "inference_latency_ms": {"n": len(latency_values), "median": _quantile(latency_values, 0.5), "p95": _quantile(latency_values, 0.95)},
    }
    return {
        "experiment_id": experiment["experiment_id"], "schema_version": "1.0.0",
        "provenance": provenance,
        "results_available": bool(rows), "source_rollout_count": len(rows),
        "valid_policy_outcomes": len(outcomes), "infrastructure_outcomes": dict(infrastructure),
        "baseline_metrics": baseline_stats, "robustness_metrics": robustness,
        "task_metrics": dict(task_metrics), "failure_class_counts": dict(failure_classes),
        "failure_cases": failure_cases,
        "aggregate_metrics": aggregate_metrics,
        "matched_perturbation_pairs": valid_pairs,
        "limitations": ["Unexecuted rollout plans are excluded.", "Infrastructure outcomes are reported separately and are not classified as policy failures.", "Associations with interventions do not establish model-internal causes."],
        "engineering_verdict": make_verdict(experiment, baseline_stats, robustness, len(outcomes), len(rows)),
        "remediation_recommendations": make_recommendations(experiment["experiment_id"], robustness, failure_groups),
        "matched_groups": matched_by_family,
    }


def make_verdict(experiment: dict[str, Any], baseline: dict[str, Any] | None, robustness: list[dict[str, Any]], valid_n: int, observed_n: int) -> dict[str, Any]:
    criteria = (experiment.get("config") or {}).get("verdict_criteria") or {}
    minimum_n = criteria.get("minimum_valid_baseline_rollouts")
    minimum_baseline = criteria.get("minimum_baseline_success_rate")
    max_breakage = criteria.get("maximum_paired_breakage_rate")
    max_infrastructure = criteria.get("maximum_infrastructure_outcome_rate")
    reasons: list[str] = []
    result: dict[str, Any] = {"verdict": "insufficient_evidence", "rule_version": "1", "criteria": criteria, "reasons": reasons, "deployment_certification": False}
    if not baseline:
        result["reasons"].append("No valid nominal policy outcomes are available.")
        return result
    if minimum_n is None or minimum_baseline is None or max_breakage is None:
        result["reasons"].append("The experiment does not declare all required project-specific acceptance criteria.")
        return result
    if baseline["n"] < minimum_n:
        result["reasons"].append(f"Nominal sample count {baseline['n']} is below the configured minimum {minimum_n}.")
        return result
    if baseline["rate"] < minimum_baseline:
        result["reasons"].append("Nominal competence is below the configured threshold; perturbation attribution is inconclusive.")
        return result
    baseline_interval = baseline.get("wilson_95")
    if baseline_interval and baseline_interval[0] < minimum_baseline:
        reasons = result["reasons"]
        reasons.append("The nominal success interval overlaps the configured competence threshold; collect more baseline evidence.")
        return result
    if not robustness or any(m["paired_n"] < minimum_n for m in robustness):
        result["reasons"].append("One or more perturbation conditions lack the configured number of valid paired outcomes.")
        return result
    worst = max((m["paired_breakage_rate"] or 0 for m in robustness), default=0)
    worst_upper = max((m["paired_breakage_wilson_95"][1] for m in robustness if m["paired_breakage_wilson_95"]), default=1.0)
    infrastructure_rate = (observed_n - valid_n) / observed_n if observed_n else 0
    if max_infrastructure is not None and infrastructure_rate > max_infrastructure:
        result["reasons"].append(f"Infrastructure/incomplete outcomes are {infrastructure_rate:.3f}, above the configured maximum {max_infrastructure:.3f}.")
        return result
    if worst > max_breakage:
        result["verdict"] = "policy_adaptation_recommended"
        result["reasons"].append(f"Observed paired breakage rate {worst:.3f} exceeds configured maximum {max_breakage:.3f}.")
    elif worst_upper > max_breakage:
        result["reasons"].append(f"Paired breakage point estimate {worst:.3f} is within the configured maximum, but its 95% upper confidence bound {worst_upper:.3f} does not establish that criterion.")
        return result
    else:
        result["verdict"] = "eligible_for_further_deployment_validation"
        result["reasons"].append(f"Worst paired breakage 95% upper confidence bound {worst_upper:.3f} is within configured maximum {max_breakage:.3f}.")
    if observed_n > valid_n:
        result["reasons"].append(f"{observed_n - valid_n} infrastructure or incomplete outcomes were recorded and kept outside policy metrics.")
    result["reasons"].append("This is a simulation research verdict, not physical-robot deployment certification.")
    return result


def _quantile(sorted_values: list[float], probability: float) -> float | None:
    if not sorted_values:
        return None
    index = probability * (len(sorted_values) - 1)
    lower = int(math.floor(index))
    upper = int(math.ceil(index))
    if lower == upper:
        return sorted_values[lower]
    fraction = index - lower
    return sorted_values[lower] * (1 - fraction) + sorted_values[upper] * fraction


def make_recommendations(experiment_id: str, robustness: list[dict[str, Any]], failures: dict[tuple[str, str], Counter[str]]) -> list[dict[str, Any]]:
    queue = []
    for metric in robustness:
        breakage = metric["paired_breakage_rate"]
        if breakage is None or metric["paired_n"] == 0:
            continue
        queue.append({
            "priority_score": breakage * metric["paired_n"],
            "title": f"Investigate {metric['perturbation']} sensitivity",
            "supporting_experiment": experiment_id,
            "relevant_failure_classes": sorted(failures.get((metric["perturbation"], metric["severity"]), Counter())),
            "affected_rollout_count": metric["baseline_success_to_perturbed_failure"],
            "observed_degradation": metric["absolute_degradation"],
            "confidence_limitations": f"Paired sample n={metric['paired_n']}; bootstrap interval is reported separately.",
            "suggested_remediation": "Inspect matched baseline and perturbed trajectories, then formulate a testable engineering hypothesis.",
            "follow_up_experiment": f"Repeat matched seeds for {metric['perturbation']} at {metric['severity']} severity with telemetry review.",
            "reconsider_if": "Reconsider when additional matched rollouts change the estimated breakage rate or expose an infrastructure issue.",
            "interpretation": "Association with the perturbation does not establish an internal policy cause or prove a remediation will work.",
        })
    return sorted(queue, key=lambda item: (-item["priority_score"], item["title"]))
