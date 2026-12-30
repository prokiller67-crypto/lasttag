"""Optional Gymnasium interface for the LastTag simulator."""

from __future__ import annotations

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from .engine import BAG_COUNTS, HUB, MAX_SEED, MAX_STEPS, NODES, Environment, Json, travel

MAX_BAGS = max(BAG_COUNTS.values())
NODE_IDS = {node: index for index, node in enumerate(NODES)}
STATUS_IDS = {"waiting": 1, "loaded": 2, "delivered": 3}
MAX_MINUTE = MAX_STEPS * max(
    travel(origin, destination) for origin in NODES for destination in NODES
)

SCAN_START = len(NODES)
HANDOFF_START = SCAN_START + MAX_BAGS
WAIT = HANDOFF_START + MAX_BAGS
FINISH = WAIT + 1
ACTION_COUNT = FINISH + 1

Observation = dict[str, np.ndarray]


class LastTagGymEnv(gym.Env[Observation, int]):
    """Expose the public dispatch board and elementary tools as numeric spaces."""

    metadata = {"render_modes": []}
    render_mode = None

    def __init__(self, difficulty: str = "hard") -> None:
        super().__init__()
        if type(difficulty) is not str or difficulty not in BAG_COUNTS:
            raise ValueError("Difficulty must be easy, medium or hard")
        self.difficulty = difficulty
        self.action_space = spaces.Discrete(ACTION_COUNT)
        bag_low = np.array([0, 0, 0, 0, 0, -1], dtype=np.int32)
        bag_high = np.array([
            3, len(NODES) - 1, len(NODES) - 1, MAX_MINUTE, MAX_STEPS + 1, MAX_MINUTE,
        ], dtype=np.int32)
        self.observation_space = spaces.Dict({
            "context": spaces.Box(
                low=np.array([0, 0, 0, 0, 0, 0, -1], dtype=np.int32),
                high=np.array([
                    MAX_MINUTE, MAX_STEPS, MAX_MINUTE, len(NODES) - 1, MAX_BAGS,
                    MAX_STEPS, MAX_MINUTE,
                ], dtype=np.int32),
                dtype=np.int32,
            ),
            "bags": spaces.Box(
                low=np.tile(bag_low, (MAX_BAGS, 1)),
                high=np.tile(bag_high, (MAX_BAGS, 1)),
                dtype=np.int32,
            ),
            "action_mask": spaces.MultiBinary(ACTION_COUNT),
        })
        self._engine: Environment | None = None
        self._state: Json | None = None

    def reset(
        self, *, seed: int | None = None, options: dict | None = None
    ) -> tuple[Observation, Json]:
        super().reset(seed=seed)
        scenario_seed = (
            int(self.np_random.integers(MAX_SEED + 1)) if seed is None else seed % (MAX_SEED + 1)
        )
        self._engine = Environment(self.difficulty, scenario_seed)
        self._state = self._engine.observe()
        return self._observation(self._state), self._info(self._state)

    def step(self, action: int) -> tuple[Observation, float, bool, bool, Json]:
        if self._engine is None or self._state is None:
            raise RuntimeError("Call reset() before taking an action.")
        if not self.action_space.contains(action):
            raise ValueError(f"Action must be in {self.action_space}.")
        command = self._decode(int(action), self._state)
        state = self._engine.step(command)
        self._state = state
        truncated = state["end"] == "step_limit"
        terminated = state["done"] and not truncated
        return self._observation(state), float(state["reward"]), terminated, truncated, self._info(state)

    def action_masks(self) -> np.ndarray:
        """Return the current mask for clients that expect an environment method."""
        if self._state is None:
            raise RuntimeError("Call reset() before requesting the action mask.")
        return self._mask(self._state)

    @staticmethod
    def _decode(action: int, state: Json) -> Json:
        if action < SCAN_START:
            return {"op": "drive", "to": NODES[action]}
        if action == WAIT:
            return {"op": "wait"}
        if action == FINISH:
            return {"op": "finish"}

        is_scan = action < HANDOFF_START
        slot = action - (SCAN_START if is_scan else HANDOFF_START)
        bag = state["bags"][slot] if slot < len(state["bags"]) else None
        if is_scan:
            return {"op": "scan", "bag": bag["id"] if bag else ""}
        return {
            "op": "handoff",
            "bag": bag["id"] if bag else "",
            "gate": bag["gate"] if bag else HUB,
            "revision": bag["revision"] if bag else 0,
        }

    @staticmethod
    def _mask(state: Json) -> np.ndarray:
        mask = np.zeros(ACTION_COUNT, dtype=np.int8)
        if state["done"]:
            return mask

        location = state["location"]
        mask[:SCAN_START] = 1
        mask[NODE_IDS[location]] = 0
        mask[WAIT:FINISH + 1] = 1
        loaded = sum(bag["status"] == "loaded" for bag in state["bags"])
        can_scan = location == HUB and loaded < state["capacity"]
        for slot, bag in enumerate(state["bags"]):
            if state["time"] + 1 > bag["deadline"]:
                continue
            mask[SCAN_START + slot] = can_scan and bag["status"] == "waiting"
            mask[HANDOFF_START + slot] = bag["status"] == "loaded" and location == bag["gate"]
        return mask

    @classmethod
    def _observation(cls, state: Json) -> Observation:
        board_due = state["board_due"]
        context = np.array([
            state["time"], state["step"], state["horizon"], NODE_IDS[state["location"]],
            state["capacity"], state["violations"],
            board_due - state["time"] if board_due is not None else -1,
        ], dtype=np.int32)
        bags = np.zeros((MAX_BAGS, 6), dtype=np.int32)
        bags[:, -1] = -1
        for slot, bag in enumerate(state["bags"]):
            bags[slot] = (
                STATUS_IDS[bag["status"]], NODE_IDS[bag["gate"]], NODE_IDS[bag["tag_gate"]],
                bag["deadline"], bag["revision"],
                bag["loaded_at"] if bag["loaded_at"] is not None else -1,
            )
        return {"context": context, "bags": bags, "action_mask": cls._mask(state)}

    @staticmethod
    def _info(state: Json) -> Json:
        info = {key: state[key] for key in ("score", "passed", "delivered", "total", "violations", "end")}
        return {
            **info,
            "last": state["last"].copy(),
            "receipts": [row.copy() for row in state["receipts"]],
            "changes": [row.copy() for row in state["changes"]],
        }
