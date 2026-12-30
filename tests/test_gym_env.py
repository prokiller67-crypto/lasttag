import unittest
from importlib.util import find_spec
from unittest.mock import patch

from lasttag.engine import MAX_SEED, NODES, Environment
from lasttag.learned import LearnedAgent

HAS_GYM = find_spec("gymnasium") is not None and find_spec("numpy") is not None
if HAS_GYM:
    import numpy as np
    from gymnasium.utils.env_checker import check_env

    from lasttag.gym_env import FINISH, HANDOFF_START, MAX_BAGS, SCAN_START, WAIT, LastTagGymEnv


@unittest.skipUnless(HAS_GYM, "Install requirements-gym.txt to run Gymnasium tests")
class GymEnvTests(unittest.TestCase):
    def test_official_checker(self):
        for difficulty in ("easy", "medium", "hard"):
            with self.subTest(difficulty=difficulty):
                check_env(LastTagGymEnv(difficulty), skip_render_check=True)

    def test_numeric_rollout_matches_the_core_on_held_out_seeds(self):
        for difficulty in ("easy", "medium", "hard"):
            for seed in range(22100, 22110):
                with self.subTest(difficulty=difficulty, seed=seed):
                    core = Environment(difficulty, seed)
                    env = LastTagGymEnv(difficulty)
                    policy = LearnedAgent()
                    state = core.observe()
                    obs, info = env.reset(seed=seed)
                    self.assert_matches_core(env, obs, info, state)

                    while not state["done"]:
                        command = policy.act(state)
                        action = self.encode(command, state)
                        self.assertEqual(obs["action_mask"][action], 1)
                        state = core.step(command)
                        obs, reward, terminated, truncated, info = env.step(action)
                        self.assert_matches_core(env, obs, info, state)
                        self.assertEqual(reward, state["reward"])
                        self.assertEqual(truncated, state["end"] == "step_limit")
                        self.assertEqual(terminated or truncated, state["done"])

    def test_future_board_shows_only_the_public_notice_countdown(self):
        env = LastTagGymEnv("hard")
        obs, info = env.reset(seed=42)
        self.assertEqual(obs["context"][-1], 3)
        self.assertEqual(info["changes"], [])
        self.assertNotIn("seed", info)
        np.testing.assert_array_equal(obs["bags"][:, 1], obs["bags"][:, 2])
        for countdown in (2, 1, -1):
            obs, _, _, _, info = env.step(WAIT)
            self.assertEqual(obs["context"][-1], countdown)
        self.assertEqual(len(info["changes"]), 1)
        self.assertEqual(np.count_nonzero(obs["bags"][:, 4] == 2), 1)

    def test_masked_actions_are_scored_by_the_engine(self):
        env = LastTagGymEnv("easy")
        obs, _ = env.reset(seed=42)
        self.assertEqual(obs["action_mask"][0], 0)
        self.assertEqual(obs["action_mask"][SCAN_START + MAX_BAGS - 1], 0)
        self.assertEqual(obs["action_mask"][SCAN_START], 1)
        self.assertEqual(obs["action_mask"][HANDOFF_START], 0)
        _, _, terminated, truncated, info = env.step(0)
        self.assertFalse(terminated or truncated)
        self.assertEqual(info["violations"], 1)
        self.assertEqual(info["last"]["code"], "bad_destination")
        _, _, _, _, info = env.step(SCAN_START + MAX_BAGS - 1)
        self.assertEqual(info["violations"], 2)
        self.assertEqual(info["last"]["code"], "unknown_bag")

    def test_timeout_terminates_and_step_limit_truncates(self):
        env = LastTagGymEnv("easy")
        obs, _ = env.reset(seed=42)
        for _ in range(obs["context"][2]):
            obs, _, terminated, truncated, info = env.step(WAIT)
        self.assertTrue(terminated)
        self.assertFalse(truncated)
        self.assertEqual(info["end"], "timeout")
        self.assertFalse(obs["action_mask"].any())

        env.reset(seed=42)
        with patch("lasttag.engine.MAX_STEPS", 1):
            obs, _, terminated, truncated, info = env.step(WAIT)
        self.assertFalse(terminated)
        self.assertTrue(truncated)
        self.assertEqual(info["end"], "step_limit")
        self.assertFalse(obs["action_mask"].any())

    def test_explicit_seed_maps_to_the_core_range(self):
        env = LastTagGymEnv("hard")
        first, _ = env.reset(seed=42)
        second, _ = env.reset(seed=MAX_SEED + 43)
        for key in first:
            np.testing.assert_array_equal(first[key], second[key])

    def assert_matches_core(self, env, obs, info, state):
        self.assertTrue(env.observation_space.contains(obs))
        np.testing.assert_array_equal(env.action_masks(), obs["action_mask"])
        self.assertEqual(tuple(obs["context"][:6]), (
            state["time"], state["step"], state["horizon"], NODES.index(state["location"]),
            state["capacity"], state["violations"],
        ))
        for slot, bag in enumerate(state["bags"]):
            self.assertEqual(tuple(obs["bags"][slot, 1:5]), (
                NODES.index(bag["gate"]), NODES.index(bag["tag_gate"]), bag["deadline"], bag["revision"],
            ))
        for key, value in info.items():
            self.assertEqual(value, state[key])

    @staticmethod
    def encode(command, state):
        op = command["op"]
        if op == "drive":
            return NODES.index(command["to"])
        if op == "finish":
            return FINISH
        if op == "wait":
            return WAIT
        slot = next(index for index, bag in enumerate(state["bags"]) if bag["id"] == command["bag"])
        return (SCAN_START if op == "scan" else HANDOFF_START) + slot


if __name__ == "__main__":
    unittest.main()
