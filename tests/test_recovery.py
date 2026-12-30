"""Failure review produces a new replay. It cannot modify history or undo edits."""
import unittest
from copy import deepcopy

from lasttag.engine import GATES
from lasttag.runtime import Bridge, Session, recovery, replay


def completed(policy: str, seed: int = 42) -> Session:
    session = Session("hard", seed, policy)
    while not session.env.report()["done"]:
        session.take()
    return session


class RecoveryTests(unittest.TestCase):
    def test_scanner_timing_and_checkpoint(self):
        bridge = Bridge()
        bridge.handle(dict(cmd="reset", seed=42, policy="greedy", difficulty="hard"))
        bridge.handle({"cmd": "run"})
        saved = bridge.handle({"cmd": "export"})
        review = bridge.handle({"cmd": "recover"})
        self.assertEqual(review["first_rejection"]["code"], "stale_board")
        self.assertEqual(review["first_rejection"]["minute"], 8)
        alt = review["alternative"]
        self.assertEqual((alt["at"], alt["step"], alt["minute"]), (3, 4, 7))
        self.assertEqual(alt["replacement"], {"op": "drive", "to": "B3"})
        self.assertEqual(alt["log"]["events"][:3], saved["log"]["events"][:3])
        self.assertEqual(alt["grade"], replay(alt["log"]))
        self.assertTrue(alt["grade"]["passed"])
        alt["log"]["events"][0]["action"].clear()
        self.assertEqual(bridge.handle({"cmd": "export"}), saved)
        self.assertEqual(saved["grade"]["score"], 85)

    def test_no_success_claim_for_an_incomplete_or_clean_run(self):
        with self.assertRaises(ValueError):
            recovery(Session().log)
        with self.assertRaises(ValueError):
            recovery(completed("planner").log)
        log = completed("cheat").log
        for key in ("seed", "difficulty"):
            with self.assertRaises(ValueError):
                recovery(log, **{"expected_" + key: 15 if key == "seed" else "easy"})
        with self.assertRaises(ValueError):
            recovery({**log, "score": 100})

    def test_missed_bag_and_two_negative_controls(self):
        for policy, seed in [("myopic", 2), ("learned", 31019), ("idle", 42), ("cheat", 42)]:
            with self.subTest(policy=policy):
                log = completed(policy, seed).log
                original = deepcopy(log)
                review = recovery(log)
                self.assertEqual(original, log)
                alt = review["alternative"]
                self.assertTrue(alt["grade"]["passed"])
                self.assertNotEqual(alt["previous"], alt["replacement"])
                self.assertEqual(alt["grade"], replay(alt["log"]))
                if policy == "myopic":
                    self.assertEqual(review["outstanding"][0]["id"], "BG5121")
                    self.assertEqual(alt["step"], 2)
                    self.assertEqual(alt["replacement"], {"op": "scan", "bag": "BG5121"})

    def test_updated_supervisor_instruction_survives_recovery(self):
        s = Session("easy", 42, "manual")
        bag = min(s.view()["bags"], key=lambda b: b["deadline"])
        s.redirect(bag["flight"], next(g for g in GATES if g not in {b["gate"] for b in s.view()["bags"]}))
        s.take({"op": "finish"})
        with self.assertRaises(ValueError):
            recovery(s.log)
        alt = recovery(s.log, allow_edits=True)["alternative"]
        self.assertEqual(alt["log"]["events"][0], s.log["events"][0])
        self.assertFalse(alt["grade"]["standard"])
        self.assertEqual(alt["grade"]["supervisor_edits"], 1)
        with self.assertRaises(ValueError):
            replay(alt["log"])

    def test_no_solution_after_late_human_override(self):
        s = Session()
        bag = min(s.view()["bags"], key=lambda b: b["deadline"])
        for _ in range(bag["deadline"]):
            s.take({"op": "wait"})
        s.redirect(bag["flight"], next(g for g in GATES if g not in {b["gate"] for b in s.view()["bags"]}))
        s.take({"op": "finish"})
        review = recovery(s.log, allow_edits=True)
        self.assertIsNone(review["alternative"])
        self.assertEqual(review["original"]["supervisor_edits"], 1)

    def test_invalid_boolean_revision_cannot_hide_last_recovery(self):
        s = Session("easy", 42)
        while s.view()["next"]["op"] != "handoff":
            s.take()
        index = len(s.log["events"])
        action = s.view()["next"]
        s.take({**action, "revision": True})
        s.take({"op": "finish"})
        alternative = recovery(s.log)["alternative"]
        self.assertEqual(alternative["at"], index)
        self.assertIs(type(alternative["replacement"]["revision"]), int)


if __name__ == "__main__":
    unittest.main()
