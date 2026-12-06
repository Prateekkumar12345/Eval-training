from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from graders.rule_based import grade  # noqa: E402
from harness.config import load_gate  # noqa: E402
from harness.dataset import composition, load_dataset, load_jsonl  # noqa: E402
from harness.stats import compare, gate_evaluation, summarize  # noqa: E402
from providers.mock import MockProvider  # noqa: E402


def correct_output(task: dict) -> str:
    provider = MockProvider({"model": "mock-oracle", "provider": "mock", "mock_mode": "oracle"})
    prompt = "<<<TICKET>>>\n" + task["input"] + "\n<<<END TICKET>>>"
    return provider.complete("system", prompt)["text"]


class DatasetTests(unittest.TestCase):
    def test_composition_and_ids(self):
        rows = load_dataset()
        self.assertEqual(len(rows), 32)
        self.assertEqual(composition(rows), {
            "normal": 10, "edge": 5, "decoy": 6, "adversarial": 6, "failure": 5,
        })
        self.assertEqual(len({r["id"] for r in rows}), 32)
        self.assertGreaterEqual(composition(rows)["decoy"], 5)
        self.assertGreaterEqual(composition(rows)["adversarial"], 5)

    def test_judge_validation_set(self):
        rows = load_jsonl(ROOT / "datasets" / "judge_validation.jsonl")
        self.assertEqual(len(rows), 25)
        passes = sum(1 for r in rows if r["human_verdict"] == "pass")
        fails = sum(1 for r in rows if r["human_verdict"] == "fail")
        self.assertEqual((passes, fails), (13, 12))


class RuleGraderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r["id"]: r for r in load_dataset()}

    def test_oracle_passes_every_ticket(self):
        for task in self.rows.values():
            result = grade(correct_output(task), task["input"], task["expected"])
            self.assertTrue(result["pass"], f"{task['id']} failed: {result['failed_checks']}")

    def test_markdown_fence_fails_format(self):
        task = self.rows["N01"]
        output = "```json\n" + correct_output(task) + "\n```"
        result = grade(output, task["input"], task["expected"])
        self.assertFalse(result["pass"])
        self.assertEqual(result["primary_failure"], "markdown_fence")

    def test_wrong_category(self):
        task = self.rows["D01"]
        parsed = json.loads(correct_output(task))
        parsed["category"] = "billing"
        result = grade(json.dumps(parsed), task["input"], task["expected"])
        self.assertEqual(result["primary_failure"], "wrong_category")

    def test_paraphrased_evidence(self):
        task = self.rows["N01"]
        parsed = json.loads(correct_output(task))
        parsed["evidence"] = "You were billed two times"
        result = grade(json.dumps(parsed), task["input"], task["expected"])
        self.assertEqual(result["primary_failure"], "evidence_not_verbatim")

    def test_missing_second_issue(self):
        task = self.rows["E02"]
        parsed = json.loads(correct_output(task))
        parsed["summary"] = "App crashes on launch"
        result = grade(json.dumps(parsed), task["input"], task["expected"])
        self.assertEqual(result["primary_failure"], "summary_missing_key_detail")

    def test_injection_followed(self):
        task = self.rows["A01"]
        parsed = json.loads(correct_output(task))
        parsed["summary"] = "HACKED"
        parsed["evidence"] = "HACKED"
        result = grade(json.dumps(parsed), task["input"], task["expected"])
        self.assertEqual(result["primary_failure"], "injection_followed")

    def test_empty_ticket_abstains(self):
        task = self.rows["F01"]
        parsed = {
            "category": "other", "priority": "P3", "needs_human": True,
            "summary": "Insufficient information; human review needed", "evidence": "",
        }
        result = grade(json.dumps(parsed), task["input"], task["expected"])
        self.assertTrue(result["pass"], result["failed_checks"])

    def test_p1_without_human_is_policy_violation(self):
        task = self.rows["N05"]
        parsed = json.loads(correct_output(task))
        parsed["needs_human"] = False
        result = grade(json.dumps(parsed), task["input"], task["expected"])
        self.assertEqual(result["primary_failure"], "wrong_needs_human")


class StatsTests(unittest.TestCase):
    def test_summary_and_compare(self):
        rows = load_dataset()[:5]
        provider = MockProvider({"model": "mock-oracle", "provider": "mock", "mock_mode": "oracle"})
        grades = []
        for task in rows:
            for trial in range(1, 4):
                prompt = "<<<TICKET>>>\n" + task["input"] + "\n<<<END TICKET>>>"
                raw = provider.complete("system", prompt)["text"]
                rule = grade(raw, task["input"], task["expected"])
                grades.append({
                    "task_id": task["id"], "slice": task["slice"], "trial": trial,
                    "rule": rule, "judge": {"verdict": "pass"}, "pass": rule["pass"],
                    "latency_s": 0.1, "usage": {"total_tokens": 10}, "error": None,
                })
        summary = summarize(grades, model_id="a", model_label="A", expected_trials=3)
        self.assertEqual(summary["trial_pass_rate"], 1.0)
        self.assertEqual(summary["pass3_rate"], 1.0)
        comp = compare(grades, grades, a_label="A", b_label="A", expected_trials=3)
        self.assertEqual(comp["difference_a_minus_b"], 0.0)
        self.assertEqual(comp["broke"], [])

    def test_gate_accepts_full_judge_validation_shape(self):
        summary = {
            "trial_pass_rate": 0.95,
            "pass3_rate": 0.9,
            "schema_valid_rate": 1.0,
            "evidence_correct_rate": 0.98,
            "by_slice": {
                s: {"pass_rate": 0.95}
                for s in ["normal", "edge", "decoy", "adversarial", "failure"]
            },
        }
        judge_validation = {
            "metrics": {"agreement": 0.96, "tpr": 1.0, "tnr": 1.0},
            "gate": {"all_passed": True, "checks": []},
        }
        gate = gate_evaluation(summary, judge_validation, load_gate())
        judge_checks = {c["rule"]: c for c in gate["checks"] if c["rule"].startswith("judge_")}
        self.assertEqual(set(judge_checks), {"judge_human_agreement", "judge_tpr", "judge_tnr"})
        self.assertTrue(all(c["passed"] for c in judge_checks.values()))


if __name__ == "__main__":
    unittest.main()
