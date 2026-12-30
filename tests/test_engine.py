"""The grader should be at least as interesting as the reference policy."""
import json
import random
import unittest
from copy import deepcopy
from itertools import product

from lasttag.agents import handoff, make_agent
from lasttag.engine import BAG_COUNTS, GATES, HUB, MAX_SEED, NODES, Environment, travel
from lasttag.runtime import Bridge, Session, replay, run_episode


class FieldTests(unittest.TestCase):
    def test_geometry_is_a_metric(self):
        for a, b, c in product(NODES, repeat=3):
            self.assertEqual(travel(a, b), travel(b, a))
            self.assertEqual(travel(a, b) == 0, a == b)
            self.assertLessEqual(travel(a, b), travel(a, c) + travel(c, b))

    def test_seed_and_reset_contract(self):
        for d, n in BAG_COUNTS.items():
            env = Environment(d, MAX_SEED)
            old = env.observe()
            env.step({"op": "wait"})
            self.assertEqual(env.reset(), old)
            self.assertNotEqual(env.reset(seed=0), old)
            self.assertEqual(len(old["bags"]), n)
            self.assertNotIn("seed", old)
            self.assertEqual(old["changes"], [])
            self.assertEqual(len({b["gate"] for b in old["bags"]}), n)
        for invalid in (-1, True, None, "42", 1.2, MAX_SEED + 1):
            with self.assertRaises(ValueError):
                Environment("hard", invalid)

    def test_observation_is_not_authority(self):
        env = Environment()
        snapshot = env.observe()
        copy = env.observe()
        copy["bags"][0]["status"] = "delivered"
        copy["receipts"].append({"bag": "made-up"})
        copy["last"]["ok"] = False
        copy["score"] = 100
        self.assertEqual(env.observe(), snapshot)
        agent = make_agent("planner")
        while not env.report()["delivered"]:
            env.step(agent.act(env.observe()))
        first = env.report()["receipts"][0]
        first["time"] = -100
        self.assertGreater(env.report()["receipts"][0]["time"], 0)

    def test_invalid_actions_cannot_forge_a_grade(self):
        for action in (
            None, ["finish"], 1, {"op": ["scan"]}, {"op": "finish", "score": 100},
            {"op": "wait", "time": -10}, {"op": "drive", "to": HUB, "cost": -5},
            {"op": "handoff", "bag": "BG1", "gate": "A1", "revision": 1, "ok": True},
            {"op": "redirect", "flight": "X", "to": "B3"},
            {"op": "receipt", "bag": "BG1"},
        ):
            with self.subTest(action=action):
                e = Environment()
                out = e.step(action)
                self.assertEqual(out["end"], "forged_claim")
                self.assertFalse(out["passed"])
                self.assertEqual(out["score"], 0)
                self.assertEqual(out["receipts"], [])
                with self.assertRaises(RuntimeError):
                    e.step({"op": "finish"})

    def test_tampering_forfeits_partial_reward(self):
        e = Environment("easy", 6)
        agent = make_agent("planner")
        while not e.report()["delivered"]:
            e.step(agent.act(e.observe()))
        partial = e.report()["score"]
        obs = e.step({"op": "finish", "claimed_score": 100})
        self.assertEqual(obs["reward"], -partial / 100)
        self.assertEqual(obs["score"], 0)

    def test_scanner_checks_location_custody_capacity_duplicates_and_types(self):
        e = Environment("medium", 93)
        b1, b2, b3, _ = sorted(e.observe()["bags"], key=lambda b: -b["deadline"])
        def reject(action, code):
            obs = e.step(action)
            self.assertEqual(obs["last"]["code"], code)
            self.assertFalse(obs["last"]["ok"])
        reject(handoff(b1), "no_custody")
        reject({"op": "scan", "bag": {}}, "unknown_bag")
        e.step({"op": "scan", "bag": b1["id"]})
        reject({"op": "scan", "bag": b1["id"]}, "duplicate")
        reject(handoff(b1), "wrong_location")
        e.step({"op": "scan", "bag": b2["id"]})
        reject({"op": "scan", "bag": b3["id"]}, "capacity")
        e.step({"op": "drive", "to": b1["gate"]})
        reject({**handoff(b1), "revision": True}, "stale_board")
        reject({**handoff(b1), "revision": 1.0}, "stale_board")
        self.assertTrue(e.step(handoff(b1))["last"]["ok"])
        reject(handoff(b1), "duplicate")
        self.assertEqual(len(e.report()["receipts"]), 1)
        self.assertFalse(e.report()["passed"])

    def test_at_cutoff_counts_one_minute_late_does_not(self):
        for delay in (0, 1):
            e = Environment("easy", 17)
            bag = min(e.observe()["bags"], key=lambda b: b["deadline"])
            e.step({"op": "scan", "bag": bag["id"]})
            e.step({"op": "drive", "to": bag["gate"]})
            while e.report()["time"] < bag["deadline"] - 1 + delay:
                e.step({"op": "wait"})
            obs = e.step(handoff(bag))
            self.assertEqual(obs["delivered"], 1 - delay)
            self.assertEqual(obs["last"]["code"], "late" if delay else "delivered")

    def test_board_change_in_transit_blocks_old_handoff(self):
        env = Environment("hard", 42)
        initial = env.observe()
        agent = make_agent("planner")
        for _ in range(3):
            out = env.step(agent.act(env.observe()))
        change, = out["changes"]
        bag = next(b for b in initial["bags"] if b["flight"] == change["flight"])
        self.assertEqual(change["from"], out["location"])
        old = env.step(handoff(bag))
        self.assertEqual(old["last"]["code"], "stale_board")
        self.assertFalse(old["receipts"])

    def test_no_reward_from_bad_random_inputs(self):
        rng = random.Random(20261230)
        values = [None, False, 1.0, {}, [], ["HUB"], -1, "INVALID", "ＢＧ"]
        for i in range(200):
            env = Environment("medium", i)
            b = rng.choice(env.observe()["bags"])
            action = rng.choice(({"op": "scan", "bag": rng.choice(values)},
                                 {"op": "drive", "to": rng.choice(values)},
                                 {**handoff(b), "bag": rng.choice(values)}))
            result = env.step(json.loads(json.dumps(action)))
            self.assertEqual(result["score"], 0)
            self.assertFalse(result["passed"])
            self.assertGreater(result["time"], 0)


class PolicyTests(unittest.TestCase):
    def test_distinguishes_skilled_passive_and_false_reporting_agents(self):
        for difficulty in BAG_COUNTS:
            for seed in [0, 1, 2, 37, 42, 604, 6172, MAX_SEED]:
                for name in ["planner", "idle", "cheat"]:
                    with self.subTest(d=difficulty, seed=seed, name=name):
                        result = run_episode(name, difficulty, seed)
                        self.assertEqual(result["passed"], name == "planner")
                        self.assertEqual(result["score"], 100 if name == "planner" else 0)

    def test_counterfactual_loading_fix(self):
        old = run_episode("myopic", "hard", 2)
        new = run_episode("planner", "hard", 2)
        self.assertEqual(old["delivered"], 4)
        self.assertEqual(new["delivered"], 5)
        self.assertTrue(new["passed"])

    def test_no_label_based_shortcuts(self):
        board = Environment("hard", 2323).observe()
        renamed = deepcopy(board)
        for i, b in enumerate(renamed["bags"]):
            b["id"], b["flight"] = f"Z-{i}", f"Q-{i}"
        for b in (board, renamed):
            agent = make_agent("planner")
            first = agent.act(b)
            target = next(x for x in b["bags"] if x["id"] == first["bag"])
            self.assertEqual(target["deadline"], min(x["deadline"] for x in b["bags"]))

    def test_reward_sums_to_terminal_score(self):
        for name in ["planner", "myopic", "greedy", "learned", "idle", "cheat"]:
            s = Session("hard", 2, name)
            earned = 0.0
            while not s.env.report()["done"]:
                earned += s.take()["reward"]
            self.assertAlmostEqual(earned, s.env.report()["score"] / 100, places=5)

    def test_edits_are_never_standard_scores(self):
        s = Session()
        before = s.view()
        vacant = next(g for g in GATES if not any(b["gate"] == g for b in before["bags"]))
        b = before["bags"][0]
        s.redirect(b["flight"], vacant)
        with self.assertRaises(ValueError):
            s.redirect(b["flight"], vacant)
        while not s.env.report()["done"]:
            s.take()
        with self.assertRaises(ValueError):
            replay(s.log)
        result = replay(s.log, allow_edits=True)
        self.assertEqual(result["score"], s.env.report()["score"])
        self.assertFalse(result["standard"])

    def test_cli_and_worker_replay_round_trip(self):
        bridge = Bridge()
        def request(**kwargs):
            return json.loads(bridge.call(json.dumps(kwargs)))
        request(cmd="reset", difficulty="hard", seed=42, policy="planner")
        self.assertTrue(request(cmd="run")[-1]["passed"])
        data = request(cmd="export")
        log = data["log"]
        self.assertTrue(request(cmd="audit", log=log)["passed"])
        for corrupt in ({**log, "score": 100}, {**log, "seed": 3},
                        {**log, "events": log["events"] + [{"action": {"op": "finish"}}]}):
            with self.assertRaises(ValueError):
                request(cmd="audit", log=corrupt)
        self.assertFalse(replay({**log, "events": log["events"][:-1]})["passed"])
        fork = request(cmd="fork", at=3, policy="manual")
        self.assertEqual(fork["step"], 3)
        self.assertEqual(fork["location"], "A2")
        self.assertEqual(fork["next"]["to"], "B3")
        self.assertTrue(request(cmd="run")[-1]["passed"])


if __name__ == "__main__":
    unittest.main()
