import unittest

from autopsy.core import classify_failure, make_plan, paired_summary, stable_hash, wilson_interval


class CoreTests(unittest.TestCase):
    def config(self):
        return {"tasks": ["task-a"], "seeds": [2, 3], "perturbations": ["camera", "lighting"], "severity": "mild"}

    def test_plan_is_deterministic_and_paired(self):
        first = make_plan(self.config())
        second = make_plan(self.config())
        self.assertEqual(first["manifest_hash"], second["manifest_hash"])
        self.assertEqual([r["rollout_id"] for r in first["rollouts"]], [r["rollout_id"] for r in second["rollouts"]])
        self.assertEqual(first["planned_rollouts"], 6)
        for seed in (2, 3):
            rows = [r for r in first["rollouts"] if r["seed"] == seed]
            self.assertEqual(sum(r["condition"] == "nominal" for r in rows), 1)
            self.assertEqual(sum(r["condition"] == "perturbed" for r in rows), 2)

    def test_plan_rejects_unknown_perturbation(self):
        config = self.config(); config["perturbations"] = ["magic"]
        with self.assertRaisesRegex(ValueError, "Unknown perturbation"):
            make_plan(config)

    def test_failure_needs_rule_and_evidence(self):
        unknown = classify_failure([{"type": "collision", "evidence": []}])
        self.assertEqual(unknown["primary_class"], "unknown_or_ambiguous")
        collision = classify_failure([{"type": "collision", "timestamp_s": 2.5, "evidence": ["contact_pair: robot/object"]}])
        self.assertEqual(collision["primary_class"], "execution")
        self.assertEqual(collision["onset_s"], 2.5)

    def test_statistics_include_sample_count_and_interval(self):
        result = paired_summary([{"condition": "nominal", "success": True}, {"condition": "nominal", "success": False}])
        self.assertEqual(result["conditions"]["nominal"]["n"], 2)
        self.assertEqual(result["conditions"]["nominal"]["successes"], 1)
        self.assertEqual(len(result["conditions"]["nominal"]["wilson_95"]), 2)
        self.assertIsNone(wilson_interval(0, 0))

    def test_stable_hash_ignores_mapping_order(self):
        self.assertEqual(stable_hash({"a": 1, "b": 2}), stable_hash({"b": 2, "a": 1}))


if __name__ == "__main__":
    unittest.main()
