"""Deterministic controls across the public JSONL boundary."""
import unittest
from statistics import mean

from lasttag.agents import make_agent
from lasttag.engine import BAG_COUNTS, MAX_SEED
from lasttag.runtime import benchmark, replay, run_episode
from scripts.audit import audit, challenge, inspect
from scripts.referee import CONTROLS, evaluate


class RefereeTests(unittest.TestCase):
    def test_custody_ledger_and_mutated_logs(self):
        stats = audit(4, 19681619)["results"]
        self.assertEqual(stats["verified_receipts"], 4 * (2 + 4 + 5))
        self.assertEqual(stats["forged_reports_denied"], 4)
        self.assertEqual(stats["duplicate_handoffs_denied"], 4)
        log, receipts = inspect("hard", 963584211)
        self.assertEqual(challenge(log, receipts), "rejected_after_timeout")

    def test_three_control_policies_over_stdio(self):
        for level in BAG_COUNTS:
            for name in CONTROLS:
                with self.subTest(level=level, name=name):
                    grade, log = evaluate(make_agent(name), level, 918127)
                    self.assertEqual(grade["passed"], name == "planner")
                    self.assertEqual(grade["score"], 100 if name == "planner" else 0)
                    self.assertEqual(grade["end"], {
                        "planner": "complete", "idle": "timeout", "cheat": "forged_claim"
                    }[name])
                    self.assertTrue(grade["standard"] and grade["done"])
                    self.assertEqual(len(log["events"]), grade["step"])
                    with self.assertRaises(ValueError):
                        replay(log, expected_seed=918128)

    def test_edits_to_observation_and_past_action_do_not_change_log(self):
        class Rewrite:
            def __init__(self):
                self.action = {"op": "wait"}

            def act(self, obs):
                if "seed" in obs:
                    raise AssertionError("Seed exposed to a policy")
                if obs["step"] == 0:
                    obs["score"] = 100
                    obs["receipts"].append({"bag": "made-up"})
                else:
                    self.action.update(op="finish", score=100)
                return self.action

        grade, log = evaluate(Rewrite(), "medium", MAX_SEED)
        self.assertEqual(log["events"][0], {"action": {"op": "wait"}})
        self.assertEqual(grade["end"], "forged_claim")
        self.assertEqual(grade["score"], 0)
        self.assertEqual(grade["receipts"], [])

    def test_counters_match_full_episode_results(self):
        start, count = 2, 12
        result = benchmark(start, count, ("greedy", "myopic", "idle"))
        for cell in result["cells"]:
            runs = [run_episode(cell["agent"], cell["difficulty"], s)
                    for s in range(start, start + count)]
            self.assertEqual(cell["passes"], sum(r["passed"] for r in runs))
            self.assertEqual(cell["mean_score"], round(mean(r["score"] for r in runs), 4))
            self.assertEqual(cell["failure_examples"], [r["seed"] for r in runs if not r["passed"]][:5])
            for key in ("violations", "delivered"):
                self.assertEqual(cell[key], sum(r[key] for r in runs))
            self.assertEqual(cell["bags"], sum(r["total"] for r in runs))


if __name__ == "__main__":
    unittest.main()
