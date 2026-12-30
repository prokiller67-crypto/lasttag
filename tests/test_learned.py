import unittest
from copy import deepcopy

from lasttag.engine import Environment
from lasttag.learned import LearnedAgent


def bag(bag_id, gate, *, status="waiting", deadline=30, revision=1):
    return {
        "id": bag_id,
        "gate": gate,
        "tag_gate": "B4",
        "status": status,
        "deadline": deadline,
        "revision": revision,
    }


def observation(*bags, location="HUB", minute=0):
    return {
        "done": False,
        "capacity": 2,
        "time": minute,
        "location": location,
        "bags": list(bags),
    }


class LearnedPolicyTests(unittest.TestCase):
    def test_picks_up_one_bag_without_modifying_the_observation(self):
        board = observation(bag("parcel", "A2"))
        original = deepcopy(board)
        self.assertEqual(LearnedAgent().act(board), {"op": "scan", "bag": "parcel"})
        self.assertEqual(board, original)

    def test_routes_and_hands_off_using_the_latest_observed_revision(self):
        agent = LearnedAgent()
        redirected = bag("parcel", "A2", status="loaded", revision=3)
        old_gate = observation(redirected, location="B4", minute=10)
        self.assertEqual(agent.act(old_gate), {"op": "drive", "to": "A2"})

        new_gate = observation(redirected, location="A2", minute=16)
        self.assertEqual(
            agent.act(new_gate),
            {"op": "handoff", "bag": "parcel", "gate": "A2", "revision": 3},
        )

    def test_respects_capacity_and_avoids_expired_handoffs(self):
        board = observation(
            bag("expired", "A1", status="loaded", deadline=4),
            bag("viable", "A3", status="loaded"),
            bag("waiting", "A2"),
            minute=5,
        )
        self.assertEqual(LearnedAgent().act(board), {"op": "drive", "to": "A3"})

    def test_uses_the_engine_without_dispatch_violations(self):
        for difficulty in ("easy", "medium", "hard"):
            with self.subTest(difficulty=difficulty):
                env = Environment(difficulty, seed=42)
                agent = LearnedAgent()
                obs = env.observe()
                while not obs["done"]:
                    obs = env.step(agent.act(obs))
                self.assertEqual(obs["violations"], 0)
                self.assertGreater(obs["score"], 0)
                for receipt in obs["receipts"]:
                    self.assertLess(receipt["loaded_at"], receipt["time"])
                    self.assertLessEqual(receipt["time"], receipt["deadline"])


if __name__ == "__main__":
    unittest.main()
