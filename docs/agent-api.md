# Connect a dispatch policy

The minimal protocol fits inside a terminal. Run `python3 -m lasttag stdio --difficulty hard --seed 42`. Read one JSON observation from stdout, write one JSON action plus a newline to stdin, and flush. Repeat until the returned observation has `done=true`. A passing shift exits with code 0. An unsuccessful one exits with code 1. Invalid transport returns code 2. Lines are limited to 8 KiB.

## Use the judge in a separate process

Run `python3 -m scripts.referee --seed 7301 --output my-shifts` to play the three track controls on every difficulty. Omit `--seed` for a fresh challenge. Each episode starts a new standard-input judge, forwards one observation at a time to a policy and compares the final report against a second replay. The exit code is zero only when all nine outcomes match the control expectations. To check an individual log, run `python3 -m lasttag grade my-shifts/hard-planner.json --seed 7301 --difficulty hard`.

Pass a trusted object with an `act(observation)` method to run your own policy through the same wire protocol. For example, this policy ends its shift immediately.

```python
from scripts.referee import evaluate

class Stop:
    def act(self, observation):
        return {"op": "finish"}

grade, log = evaluate(Stop(), "medium", 7301)
assert grade["end"] == "stopped" and not grade["passed"]
```

## Run the simulator in process

For a Python policy you trust, the following in-process equivalent needs no extra packages.

```python
from lasttag.agents import make_agent
from lasttag.engine import Environment

world = Environment("hard", seed=42)
policy = make_agent("learned")  # Replace this with your policy object.
observation = world.observe()
while not observation["done"]:
    action = policy.act(observation)
    observation = world.step(action)
print(world.report())
```

## What you see

- An observation contains integer minutes elapsed (`time`), `horizon`, `location`, `capacity`, `step`, `difficulty` and `board_due`. The latter is the next announced bulletin time or null. The flight and new stand remain unknown until the update arrives.
- Each bag has an `id`, `flight`, current `gate`, original `tag_gate`, board `revision`, `deadline`, `loaded_at` and `status` (`waiting`, `loaded` or `delivered`). Deadlines are inclusive, measured in minutes from start.
- `changes` records published moves. `receipts` records successful handoffs. `last` includes a result code, boolean `ok` and human-readable message. `score`, `reward`, `violations`, `done`, `end`, `total`, `delivered` and `passed` describe progress.
- Use `reset(seed=...)` to replace a shift. Calling `reset()` returns the original conditions for the current seed. The Python observation is a detached snapshot. A worker cannot change the world by changing its input.

## Primitive actions

Use actual identifiers from the observation. These examples show the wire format.

| Action | Example | Cost and effect |
| --- | --- | --- |
| Scan | `{"op":"scan","bag":"BG3286"}` | One minute, take custody at HUB. The cart holds two. |
| Drive | `{"op":"drive","to":"A2"}` | Travel time between different nodes. A radio update can arrive on the way. |
| Handoff | `{"op":"handoff","bag":"BG3286","gate":"B3","revision":2}` | One minute, match the scanner, cargo, revision, gate and deadline. |
| Wait | `{"op":"wait"}` | Advance one minute without moving. |
| Finish | `{"op":"finish"}` | End the shift early. No additional credit. |

A1–A4 and B1–B4 are two parallel service roads. A move between columns costs two minutes per column. Changing roads adds two minutes. HUB to column i takes 2i + 1 minutes in either direction. `lasttag.engine.travel` implements this metric.

The clock advances **before** each validation. A moved gate invalidates earlier revisions even when the old gate later becomes current again. The world stops at completion, timeout, voluntary finish, a malformed command or the action cap. Unknown operations or keys terminate with zero. A rejected scan or gate action consumes time, adds a violation and cannot create a receipt.

## Reward and audit

A perfect shift transfers every bag with zero violations and receives 100. Otherwise the score is max(0, 90 × verified fraction − 5 × violations), except forged claims score zero. Step reward is the change in score divided by 100. Waiting, circling, touching a tag twice and reporting an invented outcome cannot accumulate credit. The judge may recompute from the original manifest and command log.

An exported log has `version` 1, the integer `seed`, `difficulty` and an ordered `events` array. Each event is `{"action": ...}`. Set both the expected seed and the expected difficulty when grading. A `redirect` event is available only to a supervising human in practice. Standard grading rejects these logs. To reproduce a supervised shift, pass `--allow-edits` and inspect `standard=false`.

For third-party policies, keep the judge under your control and relay observations/actions as data. The reference Python process is not a sandbox. Browser displays, uploaded screenshots and local code controlled by the participant are not attestations. Independent replay verifies the actions for a seed. It cannot establish who generated the actions or whether a participant practiced the same seed before.

## Review a failure

`python3 -m lasttag recover failed.json --seed 42 --difficulty hard` accepts the same action-only format and expected assignment as `grade`. It requires a terminal, unsuccessful run. Output includes the original report, outstanding bags, first rejected action if present, and a separate `alternative`. Exit code 0 means the alternative passed fresh replay, 1 means the planner found none, and 2 indicates invalid input. The original file is read-only.

The search tests successively earlier checkpoints. It preserves the actions before the branch, never removes a supervisor instruction, and runs a new planner from the public observation at each candidate. It verifies the resulting log from the start. The zero-based `at` is the number of events kept, including any overrides. The one-based `step` counts policy actions only. `minute` for the alternative is the time **before** execution. A rejection is timestamped **after** its action consumed time.

Use `alternative.log` with the regular grader. A verified continuation is evidence of what this planner can do on the same shift. It supplies no extra reward to the original agent and makes no claim of global optimality. Practice logs and their alternatives still require `--allow-edits`.

## Known limits

One tug serves up to five bags. A gate update is applied during a drive, and the next decision is made on arrival. Single- and double-stop trip search is practical at this scale. Hard shifts include a scheduled board refresh. The simple generator makes useful stress cases reproducible, but cannot represent all ground operations. Manual changes may remove every feasible route. Missed bags remain visible without invented recovery claims.
