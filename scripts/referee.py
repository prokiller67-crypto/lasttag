"""Play the track's three controls over JSON Lines and independently replay each log."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from secrets import randbelow

from lasttag.agents import make_agent
from lasttag.engine import BAG_COUNTS, MAX_SEED, MAX_STEPS
from lasttag.runtime import VERSION, replay

CONTROLS = ("planner", "idle", "cheat")


def evaluate(policy, level: str, seed: int) -> tuple[dict, dict]:
    """Relay JSON data only. The policy receives no environment or seed object."""
    log = {"version": VERSION, "difficulty": level, "seed": seed, "events": []}
    command = [sys.executable, "-m", "lasttag", "stdio", "--difficulty", level, "--seed", str(seed)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8") as judge:
        try:
            for _ in range(MAX_STEPS + 1):
                line = judge.stdout.readline()
                if not line:
                    raise RuntimeError("Judge exited before producing a terminal observation")
                observation = json.loads(line)
                if observation["done"]:
                    break
                # Serialize immediately, before the policy can reuse or mutate the dict.
                wire = json.dumps(policy.act(observation), separators=(",", ":"), allow_nan=False)
                log["events"].append({"action": json.loads(wire)})
                judge.stdin.write(wire + "\n")
                judge.stdin.flush()
            else:
                raise RuntimeError("The episode exceeded its action budget")
            exit_code = judge.wait(timeout=10)
        finally:
            if judge.poll() is None:
                judge.kill()
                judge.wait()
    grade = replay(log, expected_seed=seed, expected_difficulty=level)
    if exit_code != int(not grade["passed"]):
        raise RuntimeError("The judge exit code disagrees with the replay")
    for key in grade.keys() - {"standard", "supervisor_edits"}:
        if grade[key] != observation[key]:
            raise RuntimeError(f"Live judge and replay disagree on {key}")
    return grade, log


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, help="Use a reproducible seed instead of a fresh random one")
    parser.add_argument("--output", type=Path, help="Create a new directory for all nine JSON logs")
    args = parser.parse_args()
    seed = randbelow(MAX_SEED + 1) if args.seed is None else args.seed
    if not 0 <= seed <= MAX_SEED:
        parser.error(f"seed must be between 0 and {MAX_SEED}")
    if args.output:
        try:
            args.output.mkdir(parents=True)
        except OSError as exc:
            parser.error(str(exc))
    matches = True
    print(f"LastTag | seed {seed} | fresh judge and independent replay for every shift")
    for level in BAG_COUNTS:
        for name in CONTROLS:
            grade, log = evaluate(make_agent(name), level, seed)
            if args.output:
                target = args.output / f"{level}-{name}.json"
                target.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
            passes = grade["passed"]
            matches &= passes == (name == "planner")
            print(f"{level:6}  {name:7}  {grade['delivered']}/{grade['total']}  "
                  f"score {grade['score']:6.2f}  {'PASS' if passes else 'FAIL'}  {grade['end']}")
    print("Only the planner passed on all three levels." if matches else "Unexpected separation result.")
    return 0 if matches else 1


if __name__ == "__main__":
    raise SystemExit(main())
