import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from autopsy.analysis import analyze_rollouts, validate_observations
from autopsy.core import make_plan
from autopsy.reports import render_html, write_html
from autopsy import store


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "name": "analysis-test", "tasks": ["CloseFridge"], "seeds": [1, 2],
            "perturbations": ["camera"], "severity": "mild",
            "verdict_criteria": {"minimum_valid_baseline_rollouts": 10, "minimum_baseline_success_rate": 0.8, "maximum_paired_breakage_rate": 0.1},
        }
        self.plan = make_plan(self.config)
        self.by_case = {(r["condition"], r["seed"]): r for r in self.plan["rollouts"]}
        self.export = {"schema_version": "1.0.0", "experiment_id": self.plan["experiment_id"], "provenance": {"kind": "synthetic_test_fixture"}, "rollouts": [
            self.observation("nominal", 1, "success", True),
            self.observation("nominal", 2, "success", True),
            self.observation("perturbed", 1, "policy_failure", False, events=[{"type": "collision", "timestamp_s": 1.5, "evidence": ["contact_pair: robot/cabinet"]}]),
            self.observation("perturbed", 2, "simulator_error", None),
        ]}

    def observation(self, condition, seed, status, success, events=None):
        plan = self.by_case[(condition, seed)]
        return {key: plan[key] for key in ("rollout_id", "task_id", "seed", "condition", "perturbation", "severity")} | {"outcome_status": status, "success": success, "events": events or []}

    def test_ingestion_matches_plan_and_classifies_only_with_evidence(self):
        rows = validate_observations(self.plan, self.export, allow_fixture=True)
        failed = next(row for row in rows if row["outcome_status"] == "policy_failure")
        self.assertEqual(failed["classification"]["primary_class"], "execution")
        self.assertTrue(failed["classification"]["evidence_complete"])

    def test_analyzer_pairs_outcomes_and_keeps_infrastructure_separate(self):
        rows = validate_observations(self.plan, self.export, allow_fixture=True)
        result = analyze_rollouts(self.plan, rows)
        self.assertEqual(result["baseline_metrics"]["n"], 2)
        self.assertEqual(result["baseline_metrics"]["rate"], 1.0)
        metric = result["robustness_metrics"][0]
        self.assertEqual(metric["paired_n"], 1)
        self.assertEqual(metric["paired_breakage_denominator"], 1)
        self.assertEqual(metric["paired_breakage_rate"], 1.0)
        self.assertEqual(result["infrastructure_outcomes"], {"simulator_error": 1})
        self.assertEqual(result["engineering_verdict"]["verdict"], "insufficient_evidence")

    def test_invalid_identity_and_unlabeled_demonstrations_are_rejected(self):
        malformed = json.loads(json.dumps(self.export))
        malformed["rollouts"][0]["seed"] = True
        with self.assertRaisesRegex(ValueError, "seed must be an integer"):
            validate_observations(self.plan, malformed, allow_fixture=True)
        demonstration = json.loads(json.dumps(self.export))
        demonstration["provenance"]["kind"] = "recorded_demonstration"
        with self.assertRaisesRegex(ValueError, "provenance.kind"):
            validate_observations(self.plan, demonstration, allow_fixture=True)

    def test_synthetic_fixture_needs_explicit_opt_in(self):
        fixture = json.loads(json.dumps(self.export))
        fixture["provenance"] = {"kind": "synthetic_test_fixture"}
        with self.assertRaisesRegex(ValueError, "explicit fixture option"):
            validate_observations(self.plan, fixture)
        self.assertEqual(len(validate_observations(self.plan, fixture, allow_fixture=True)), 4)

    def test_ingestion_is_idempotent_and_conflicts_are_rejected(self):
        rows = validate_observations(self.plan, self.export, allow_fixture=True)
        with tempfile.TemporaryDirectory() as directory, patch.object(store, "DB_PATH", Path(directory) / "test.sqlite3"):
            store.save_plan(self.plan)
            store.save_observations(self.plan["experiment_id"], rows)
            store.save_observations(self.plan["experiment_id"], rows)
            self.assertEqual(len(store.get_observations(self.plan["experiment_id"])), 4)
            changed = dict(rows[0]); changed["success"] = False
            with self.assertRaisesRegex(ValueError, "Conflicting observation"):
                store.save_observations(self.plan["experiment_id"], [changed])

    def test_report_has_provenance_and_data_derived_summary(self):
        result = analyze_rollouts(self.plan, validate_observations(self.plan, self.export, allow_fixture=True))
        html = render_html(result, self.plan)
        self.assertIn("SYNTHETIC TEST FIXTURE", html)
        self.assertIn("Paired robustness comparison", html)
        self.assertIn("1.5", html)
        self.assertNotIn("cdn.", html)

    def test_portable_report_writes_html_json_and_csv(self):
        result = analyze_rollouts(self.plan, validate_observations(self.plan, self.export, allow_fixture=True))
        with tempfile.TemporaryDirectory() as directory:
            report = write_html(Path(directory) / "report.html", result, self.plan)
            self.assertTrue(report.exists())
            self.assertTrue(report.with_suffix(".json").exists())
            csv_text = report.with_suffix(".csv").read_text()
            self.assertIn("paired_breakage_rate", csv_text)
            self.assertIn("SYNTHETIC TEST FIXTURE", report.read_text())


if __name__ == "__main__":
    unittest.main()
