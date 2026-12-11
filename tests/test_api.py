import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
from unittest.mock import patch

from autopsy import store
from autopsy.server import Handler


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tempdir = tempfile.TemporaryDirectory()
        cls.db_patch = patch.object(store, "DB_PATH", Path(cls.tempdir.name) / "api.sqlite3")
        cls.db_patch.start()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.db_patch.stop()
        cls.tempdir.cleanup()

    def request(self, method, path, body=None):
        payload = json.dumps(body).encode() if body is not None else None
        request = Request(self.base + path, data=payload, method=method, headers={"Content-Type": "application/json"})
        opener = build_opener(ProxyHandler({}))
        try:
            with opener.open(request) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_plan_create_list_and_rollout_pagination(self):
        status, plan = self.request("POST", "/api/v1/experiments", {"tasks": ["task-a"], "seeds": [1, 2], "perturbations": ["camera"], "severity": "mild"})
        self.assertEqual(status, 201)
        experiment_id = plan["experiment_id"]
        status, registry = self.request("GET", "/api/v1/experiments")
        self.assertEqual(status, 200)
        self.assertEqual(registry["items"][0]["id"], experiment_id)
        self.assertEqual(registry["items"][0]["observed_rollouts"], 0)
        status, rollouts = self.request("GET", f"/api/v1/rollouts?experiment_id={experiment_id}&limit=2")
        self.assertEqual(status, 200)
        self.assertEqual(rollouts["total"], 4)
        self.assertEqual(len(rollouts["items"]), 2)

    def test_plans_alone_have_no_reportable_outcome(self):
        status, plan = self.request("POST", "/api/v1/experiments", {"tasks": ["task-b"], "seeds": [9], "perturbations": [], "severity": "moderate"})
        self.assertEqual(status, 201)
        experiment_id = plan["experiment_id"]
        status, summary = self.request("GET", f"/api/v1/experiments/{experiment_id}/summary")
        self.assertEqual(status, 200)
        self.assertFalse(summary["results_available"])
        status, response = self.request("POST", "/api/v1/reports/export", {"experiment_id": experiment_id})
        self.assertEqual(status, 409)
        self.assertEqual(response["error"], "no_observed_results")

    def test_request_validation_returns_actionable_error(self):
        status, response = self.request("POST", "/api/v1/experiments", {"tasks": [], "seeds": [1], "perturbations": []})
        self.assertEqual(status, 422)
        self.assertIn("at least one task", response["message"])


if __name__ == "__main__":
    unittest.main()
