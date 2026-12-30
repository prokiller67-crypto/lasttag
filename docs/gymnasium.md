# Train with Gymnasium

`LastTagGymEnv` exposes the LastTag simulator through the Gymnasium `reset` and `step` API. Install the optional dependencies in a virtual environment and run from the repository root.

```bash
python -m pip install -r requirements-gym.txt
```

This example samples available actions to show the interface. A trained policy can replace the call to `sample`.

```python
from lasttag.gym_env import LastTagGymEnv

env = LastTagGymEnv(difficulty="hard")
observation, info = env.reset(seed=42)
env.action_space.seed(42)
terminated = truncated = False

while not (terminated or truncated):
    action = env.action_space.sample(mask=observation["action_mask"])
    observation, reward, terminated, truncated, info = env.step(action)

print(info["score"], info["passed"], info["end"])
env.close()
```

`reset(seed=n)` reproduces core scenario `n` for `0 <= n <= 2**31 - 1`. Larger Gymnasium seeds map into that range modulo `2**31`. A reset without an explicit seed draws a new scenario from the environment's seeded random generator. Set difficulty to `easy`, `medium`, or `hard` when constructing the environment.

## Observation

The observation is a `spaces.Dict` with two integer arrays and a binary mask. Node IDs in order are `HUB`, `A1`, `A2`, `A3`, `A4`, `B1`, `B2`, `B3`, `B4`.

| Key | Shape | Fields |
| --- | --- | --- |
| `context` | `(7,)` | Current minute, step, deadline horizon, node ID, tug capacity, violations, minutes until the next public board update (`-1` if absent) |
| `bags` | `(5, 6)` | One stable slot per bag. Columns are custody status, current gate ID, printed tag gate ID, deadline, board revision, and pickup minute (`-1` before pickup). |
| `action_mask` | `(21,)` | A `1` marks an action available on the current board. The mask is all zeros at episode end. |

Custody codes are `0` for padding, `1` for waiting, `2` for loaded, and `3` for delivered. Easy and medium manifests use the first two or four bag slots. Future events expose only the public bulletin countdown. Published changes, verified receipts, and the last tool result are available in `info` alongside the running score, pass status, and end reason.

## Actions and reward

| IDs | Action |
| --- | --- |
| `0–8` | Drive to the node with that ID. |
| `9–13` | Scan bag slot `action - 9` onto the tug. |
| `14–18` | Handoff bag slot `action - 14` using its current gate and revision. |
| `19` | Wait one minute. |
| `20` | Finish the shift with the current dispatch record. |

Policies can read `observation["action_mask"]` or call `env.action_masks()`. An in-range masked action still goes to the core simulator and receives its normal outcome. An out-of-range integer raises `ValueError`. Choose the raw simulator interface to test handoffs that explicitly supply a stale gate or revision.

Each step returns the core reward, which is the score change divided by 100. `info["score"]` is the current score out of 100. Completing the shift, choosing to finish, or reaching the shift's deadline horizon terminates the episode. The simulator's independent step limit truncates it.

## Verification

```bash
python -m unittest discover -s tests -p test_gym_env.py -v
```

The tests run Gymnasium's environment checker on all three difficulties and compare every rollout step with the core simulator on seeds `22100–22109` per difficulty. They cover public bulletin timing, masking, and both end conditions. The adapter was verified with Gymnasium 1.4.0 and NumPy 2.6.0. Gymnasium rendering is outside the adapter's API.
