from __future__ import annotations

import argparse
import importlib.metadata
import importlib
import json
import os
import platform
import subprocess
import shutil
import sys
from pathlib import Path

from .analysis import analyze_rollouts, validate_observations
from .core import make_plan
from .reports import write_html
from .server import serve
from .store import connect, get_experiment, get_observations, list_experiments, save_observations, save_plan


def main(argv=None):
    parser = argparse.ArgumentParser(prog="vla-autopsy", description="Evidence-led VLA robustness evaluation")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    srv = sub.add_parser("serve")
    srv.add_argument("--host", default="127.0.0.1")
    srv.add_argument("--port", type=int, default=3000)
    exp = sub.add_parser("experiment")
    exp_sub = exp.add_subparsers(dest="action", required=True)
    plan = exp_sub.add_parser("plan")
    plan.add_argument("config")
    plan.add_argument("--output")
    validate = exp_sub.add_parser("validate")
    validate.add_argument("config")
    ingest = sub.add_parser("ingest", help="Ingest an observed rollout export validated against its experiment plan")
    ingest.add_argument("result_file")
    ingest.add_argument("--allow-synthetic-fixture", action="store_true", help="Explicitly allow test fixtures; fixture data never qualifies as evaluation evidence")
    analyze = sub.add_parser("analyze")
    analyze.add_argument("experiment_id", nargs="?")
    report = sub.add_parser("report")
    report.add_argument("experiment_id", nargs="?")
    report.add_argument("--output")
    cf = sub.add_parser("cloudflare", help="Run the locked Wrangler CLI with project-local logs")
    cf.add_argument("action", choices=("dev", "deploy", "validate"))
    args = parser.parse_args(argv)
    if args.command == "doctor":
        torch_state = _torch_diagnostics()
        cache_root = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface"))
        disk = shutil.disk_usage(Path.cwd())
        try:
            database = connect()
            database_state = database.execute("PRAGMA quick_check").fetchone()[0]
            database.close()
        except Exception as exc:
            database_state = f"unavailable: {exc}"
        result = {
            "python": {"version": sys.version.split()[0], "platform": platform.platform()},
            "tools": {name: shutil.which(name) for name in ("uv", "node", "pnpm", "wrangler", "ffmpeg", "docker")},
            "packages": {name: _package_version(name) for name in ("torch", "lerobot", "mujoco", "robocasa", "robosuite", "duckdb", "pyarrow")},
            "torch_runtime": torch_state,
            "rendering_backend": os.environ.get("MUJOCO_GL", "unset"),
            "huggingface_cache": {"path": str(cache_root), "exists": cache_root.exists()},
            "disk_free_bytes": disk.free,
            "local_database": {"path": str(Path(os.environ.get("AUTOPSY_DB", "artifacts/autopsy.sqlite3"))), "integrity_check": database_state},
            "status": "simulator_dependencies_unavailable" if not _module_available("robocasa") or not _module_available("lerobot") else "simulator_imports_present_but_compatibility_unverified",
        }
        print(json.dumps(result, indent=2))
        return
    if args.command == "serve":
        serve(args.host, args.port)
    elif args.command == "experiment" and args.action == "plan":
        config = json.loads(Path(args.config).read_text())
        result = make_plan(config)
        if result["planned_rollouts"] > 20_000:
            parser.error("Experiment exceeds the local 20,000-rollout planning limit.")
        save_plan(result)
        text = json.dumps(result, indent=2)
        if args.output:
            Path(args.output).parent.mkdir(parents=True, exist_ok=True)
            Path(args.output).write_text(text + "\n")
        print(text)
    elif args.command == "experiment" and args.action == "validate":
        config = json.loads(Path(args.config).read_text())
        plan = make_plan(config)
        print(json.dumps({"valid": True, "experiment_id": plan["experiment_id"], "manifest_hash": plan["manifest_hash"], "planned_rollouts": plan["planned_rollouts"]}, indent=2))
    elif args.command == "ingest":
        result = json.loads(Path(args.result_file).read_text())
        experiment = get_experiment(result.get("experiment_id")) if isinstance(result, dict) else None
        if not experiment:
            parser.error("Result export references an unknown experiment plan.")
        rows = validate_observations(experiment, result, allow_fixture=args.allow_synthetic_fixture)
        save_observations(experiment["experiment_id"], rows)
        print(json.dumps({"experiment_id": experiment["experiment_id"], "received": len(rows), "stored": len(get_observations(experiment["experiment_id"]))}, indent=2))
    elif args.command == "analyze":
        experiments = list_experiments()
        experiment_id = args.experiment_id or (experiments[0]["id"] if experiments else None)
        experiment = get_experiment(experiment_id) if experiment_id else None
        if not experiment:
            parser.error("No matching experiment exists. Create a plan and ingest observed rollout data first.")
        print(json.dumps(analyze_rollouts(experiment, get_observations(experiment_id)), indent=2))
    elif args.command == "report":
        experiments = list_experiments()
        experiment_id = args.experiment_id or (experiments[0]["id"] if experiments else None)
        experiment = get_experiment(experiment_id) if experiment_id else None
        if not experiment:
            parser.error("No matching experiment exists. Create a plan and ingest observed rollout data first.")
        analysis = analyze_rollouts(experiment, get_observations(experiment_id))
        if not analysis["results_available"]:
            parser.error("No observed rollout records are available; a plan is not reportable evidence.")
        output = args.output or f"reports/{experiment_id}.html"
        print(write_html(output, analysis, experiment))
    elif args.command == "cloudflare":
        action = {"dev": "dev", "deploy": "deploy", "validate": "deploy --dry-run"}[args.action]
        root = Path(__file__).resolve().parents[2]
        env = os.environ.copy()
        env["WRANGLER_LOG_PATH"] = str(root / ".wrangler" / "logs")
        command = ["pnpm", "exec", "wrangler", *action.split(), "--config", str(root / "wrangler.jsonc")]
        raise SystemExit(subprocess.call(command, cwd=root, env=env, shell=(os.name == "nt")))


def _module_available(name):
    try:
        __import__(name)
        return True
    except ImportError:
        return False


def _package_version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def _torch_diagnostics():
    try:
        torch = importlib.import_module("torch")
    except ImportError:
        return {"available": False, "device": "cpu-only-runtime-not-installed"}
    mps = bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())
    cuda = bool(torch.cuda.is_available())
    return {"available": True, "version": torch.__version__, "cuda": cuda, "cuda_version": torch.version.cuda, "mps": mps, "default_device": "cuda" if cuda else "mps" if mps else "cpu"}


if __name__ == "__main__":
    main()
