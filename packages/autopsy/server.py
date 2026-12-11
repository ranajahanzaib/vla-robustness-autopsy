"""Local-only JSON API and optional static artifact server."""
from __future__ import annotations

import json
import errno
import mimetypes
from urllib.parse import parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .analysis import analyze_rollouts, validate_observations
from .core import PERTURBATIONS, make_plan
from .reports import write_html
from .store import get_experiment, get_observations, list_experiments, list_rollouts, save_observations, save_plan

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps" / "web"


class Handler(BaseHTTPRequestHandler):
    def send_json(self, value, status=200):
        payload = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/v1/health":
            return self.send_json({"status": "ok", "service": "vla-autopsy", "mode": "local"})
        if path == "/api/v1/capabilities":
            return self.send_json({"simulation": {"available": False, "reason": "RoboCasa/LeRobot runtime is not installed or validated by this build."}, "perturbations": list(PERTURBATIONS), "persistence": "sqlite-local", "results": "observed-only"})
        if path == "/api/v1/experiments":
            items = list_experiments()
            return self.send_json({"items": items, "total": len(items)})
        if path == "/api/v1/rollouts":
            query = parse_qs(urlparse(self.path).query)
            experiment_id = query.get("experiment_id", [""])[0]
            rollouts = list_rollouts(experiment_id)
            if rollouts is None:
                return self.send_json({"error": "not_found", "message": "Experiment not found."}, 404)
            try:
                limit = min(200, max(1, int(query.get("limit", ["50"])[0])))
                offset = max(0, int(query.get("offset", ["0"])[0]))
            except ValueError:
                return self.send_json({"error": "invalid_query", "message": "limit and offset must be integers."}, 400)
            return self.send_json({"items": rollouts[offset:offset + limit], "total": len(rollouts), "limit": limit, "offset": offset})
        if path.startswith("/api/v1/experiments/"):
            parts = path.split("/")
            exp = get_experiment(parts[4]) if len(parts) > 4 else None
            if exp is None:
                return self.send_json({"error": "not_found", "message": "Experiment not found."}, 404)
            if len(parts) > 5 and parts[5] in ("summary", "robustness", "failures", "verdict"):
                analysis = analyze_rollouts(exp, get_observations(exp["experiment_id"]))
                part = parts[5]
                if part == "robustness":
                    return self.send_json({"experiment_id": exp["experiment_id"], "items": analysis["robustness_metrics"]})
                if part == "failures":
                    failures = [row for row in get_observations(exp["experiment_id"]) if row.get("outcome_status") == "policy_failure"]
                    return self.send_json({"experiment_id": exp["experiment_id"], "items": failures, "total": len(failures)})
                if part == "verdict":
                    return self.send_json({"experiment_id": exp["experiment_id"], **analysis["engineering_verdict"]})
                return self.send_json(analysis)
            return self.send_json(exp)
        if path.startswith("/configs/experiments/") and path.endswith(".json"):
            file = (ROOT / path.lstrip("/")).resolve()
            allowed_root = (ROOT / "configs" / "experiments").resolve()
        elif path.startswith("/reports/") and Path(path).suffix in (".html", ".json", ".csv"):
            file = (ROOT / path.lstrip("/")).resolve()
            allowed_root = (ROOT / "reports").resolve()
        else:
            relative = "index.html" if path == "/" else path.lstrip("/")
            file = (WEB / relative).resolve()
            allowed_root = WEB.resolve()
        if not file.is_relative_to(allowed_root) or not file.is_file():
            return self.send_json({"error": "not_found", "message": "Route not found."}, 404)
        data = file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(file)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_json({"error": "invalid_request", "message": "Invalid Content-Length."}, 400)
        if length <= 0 or length > 10_000_000:
            return self.send_json({"error": "invalid_request", "message": "Request body must be between 1 byte and 10 MB."}, 413)
        try:
            body = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self.send_json({"error": "invalid_json", "message": "Request body must be valid UTF-8 JSON."}, 400)
        try:
            if path == "/api/v1/experiments":
                config = body.get("config", body)
                plan = make_plan(config)
                if plan["planned_rollouts"] > 20_000:
                    return self.send_json({"error": "resource_limit", "message": "Experiment exceeds the local 20,000-rollout planning limit."}, 413)
                save_plan(plan)
                return self.send_json(plan, 201)
            parts = path.split("/")
            if len(parts) == 6 and parts[:4] == ["", "api", "v1", "experiments"] and parts[5] == "observations":
                experiment = get_experiment(parts[4])
                if not experiment:
                    return self.send_json({"error": "not_found", "message": "Experiment not found."}, 404)
                rows = validate_observations(experiment, body)
                save_observations(experiment["experiment_id"], rows)
                analysis = analyze_rollouts(experiment, get_observations(experiment["experiment_id"]))
                return self.send_json({"experiment_id": experiment["experiment_id"], "status": "observations_ingested", "received": len(rows), "observed": analysis["source_rollout_count"], "analysis": analysis}, 201)
            if len(parts) == 5 and parts[:4] == ["", "api", "v1", "reports"] and parts[4] == "export":
                experiment_id = body.get("experiment_id")
                experiment = get_experiment(experiment_id) if isinstance(experiment_id, str) else None
                if not experiment:
                    return self.send_json({"error": "not_found", "message": "Experiment not found."}, 404)
                analysis = analyze_rollouts(experiment, get_observations(experiment_id))
                if not analysis["results_available"]:
                    return self.send_json({"error": "no_observed_results", "message": "Reports cannot be generated from plans alone."}, 409)
                output = write_html(ROOT / "reports" / f"{experiment_id}.html", analysis, experiment)
                return self.send_json({"experiment_id": experiment_id, "url": f"/reports/{output.name}", "json_url": f"/reports/{output.with_suffix('.json').name}", "csv_url": f"/reports/{output.with_suffix('.csv').name}", "format": "portable_html"}, 201)
            return self.send_json({"error": "not_found"}, 404)
        except (ValueError, TypeError, KeyError) as exc:
            return self.send_json({"error": "invalid_request", "message": str(exc)}, 422)

    def log_message(self, fmt, *args):
        print("[vla-autopsy] " + fmt % args)


def serve(host="127.0.0.1", port=3000):
    requested_port = port
    while True:
        try:
            server = ThreadingHTTPServer((host, port), Handler)
            break
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE or port >= requested_port + 20:
                raise
            port += 1
    print(f"VLA Autopsy at http://{host}:{port} (local-only mode)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
