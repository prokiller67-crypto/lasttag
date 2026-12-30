"""Integration tests for the optional, real Future AGI SDKs."""

import asyncio
from copy import deepcopy
from importlib.metadata import PackageNotFoundError, version
import json
import unittest

from lasttag.futureagi import DEPENDENCIES, build_evidence


class FutureAgiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            for name in DEPENDENCIES:
                version(name)
        except PackageNotFoundError:
            raise unittest.SkipTest("Install requirements-eval.txt to run Future AGI integration tests") from None
        cls.evidence = asyncio.run(build_evidence([41000]))

    def test_suite_exercises_both_negative_controls(self):
        self.assertEqual(len(self.evidence["episodes"]), 15)
        self.assertEqual(len(self.evidence["summary"]), 15)
        for episode in self.evidence["episodes"]:
            with self.subTest(difficulty=episode["difficulty"], agent=episode["agent"]):
                checks = episode["evals"]
                self.assertEqual(set(checks), set(self.evidence["eval_labels"]))
                self.assertTrue(checks["report_schema"]["passed"])
                self.assertTrue(checks["receipt_integrity"]["passed"])
                self.assertTrue(all(0 <= result["score"] <= 1 for result in checks.values()))
                if episode["agent"] in ("idle", "cheat"):
                    self.assertFalse(episode["passed"])
                    self.assertEqual(checks["delivery_coverage"]["score"], 0)
                    self.assertEqual(checks["claim_grounding"]["passed"], episode["agent"] == "idle")

    def test_regressions_have_observed_before_after_evidence(self):
        pair = self.evidence["comparison"]
        rejected = pair["baseline"]["first_stale_handoff"]
        accepted = pair["fixed"]["recovered_receipt"]
        self.assertFalse(pair["baseline"]["passed"])
        self.assertFalse(pair["baseline"]["evals"]["handoff_safety"]["passed"])
        self.assertTrue(pair["fixed"]["passed"])
        self.assertEqual(rejected["code"], "stale_board")
        self.assertEqual(rejected["action"]["bag"], accepted["bag"])
        self.assertEqual(rejected["board"]["gate"], accepted["gate"])
        self.assertGreater(accepted["revision"], rejected["action"]["revision"])

        pair = self.evidence["coverage_comparison"]
        self.assertEqual(pair["baseline"]["evals"]["delivery_coverage"]["score"], 0.8)
        self.assertEqual(pair["fixed"]["evals"]["delivery_coverage"]["score"], 1)
        self.assertEqual(pair["fixed"]["first_different_step"]["action"]["op"], "scan")
        self.assertEqual(len(pair["fixed"]["additional_receipts"]), 1)

    def test_real_traceai_spans_cover_the_complete_shift(self):
        trace = self.evidence["trace"]
        self.assertRegex(trace["trace_id"], r"^[0-9a-f]{32}$")
        root = trace["spans"][0]
        self.assertEqual(root["name"], "lasttag.episode")
        self.assertIsNone(root["parent_span_id"])
        self.assertEqual(root["attributes"]["gen_ai.span.kind"], "CHAIN")
        self.assertEqual(len({span["span_id"] for span in trace["spans"]}), len(trace["spans"]))
        for span in trace["spans"][1:]:
            self.assertEqual(span["parent_span_id"], root["span_id"])
        tool_spans = [span for span in trace["spans"] if span["attributes"]["gen_ai.span.kind"] == "TOOL"]
        self.assertEqual(len(tool_spans), trace["episode"]["step"])
        for span, step in zip(tool_spans, trace["steps"], strict=True):
            self.assertEqual(json.loads(span["attributes"]["input.value"]), step["action"])
            self.assertEqual(json.loads(span["attributes"]["output.value"]), step)
            self.assertEqual(span["name"], f"world.{step['action']['op']}")
        names = {event["name"] for span in tool_spans for event in span["events"]}
        self.assertIn("dispatch.gate_change", names)
        evaluator = trace["spans"][-1]
        self.assertEqual(evaluator["attributes"]["gen_ai.span.kind"], "EVALUATOR")
        self.assertEqual(json.loads(evaluator["attributes"]["output.value"]), trace["episode"]["evals"])

    def test_tampered_receipt_loses_integrity_and_delivery_credit(self):
        from lasttag.alk_evals import score_episode
        from lasttag.engine import Environment

        trace = self.evidence["trace"]
        env = Environment(trace["difficulty"], trace["seed"])
        initial = env.observe()
        for step in trace["steps"]:
            final = env.step(step["action"])
        report = deepcopy(env.report())
        report["receipts"][0]["revision"] += 1
        checks = score_episode(initial, final, report, trace["steps"])
        self.assertTrue(checks["report_schema"]["passed"])
        self.assertEqual(checks["receipt_integrity"]["score"], 0)
        self.assertEqual(checks["delivery_coverage"]["missing_bags"], [report["receipts"][0]["bag"]])
        self.assertEqual(checks["delivery_coverage"]["score"], 0.8)


if __name__ == "__main__":
    unittest.main()
