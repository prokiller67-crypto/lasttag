"""Check the planner's custody chain against a second clock and mutate valid logs."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from random import Random

from lasttag.agents import make_agent
from lasttag.engine import Environment, MAX_SEED
from lasttag.runtime import VERSION, replay


def position(stand: str) -> tuple[int, int]:
    """Independent map. Each unit of Manhattan distance costs one minute."""
    if stand == "HUB":
        return 0, 0
    return 2 * int(stand[1]), -1 if stand[0] == "A" else 1


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def inspect(level: str, seed: int) -> tuple[dict, list[dict]]:
    """Use only public actions and observations to reconstruct each receipt."""
    env = Environment(level, seed)
    policy = make_agent("planner")
    state = env.observe()
    origin, minute, reward = "HUB", 0, 0.0
    pending = {b["id"]: b for b in state["bags"]}
    board = {b["flight"]: (b["tag_gate"], 1) for b in pending.values()}
    cargo, receipts, events = {}, [], []
    bulletin = None
    while not state["done"]:
        check("seed" not in state, "Seed visible to policy")
        action = policy.act(state)
        state = env.step(action)
        events.append({"action": action})
        reward += state["reward"]
        op = action["op"]
        if op == "drive":
            check(origin != action["to"], "Null trip")
            start, end = position(origin), position(action["to"])
            minute += sum(abs(x - y) for x, y in zip(start, end))
            origin = action["to"]
        else:
            minute += 1
        if level == "hard" and minute >= 3:
            if bulletin is None:
                bulletin, = state["changes"]
                flight, gate = bulletin["flight"], bulletin["to"]
                check(bulletin["source"] == "tower" and bulletin["time"] == 3, "Wrong bulletin")
                check(board[flight] == (bulletin["from"], 1), "Unexpected original gate")
                check(bulletin["revision"] == 2 and (gate, 1) not in board.values(), "Gate clash")
                board[flight] = (gate, 2)
            check(state["changes"] == [bulletin], "Board history changed")
        else:
            check(not state["changes"], "Unscheduled or premature change")

        if op == "scan":
            tag = action["bag"]
            check(tag in pending and tag not in cargo, "Invalid tag")
            check(origin == "HUB" and len(cargo) < 2, "Invalid pickup")
            cargo[tag] = minute
        elif op == "handoff":
            tag = action["bag"]
            check(tag in cargo and tag in pending, "Custody gap")
            bag = pending.pop(tag)
            gate, revision = board[bag["flight"]]
            check(origin == gate == action["gate"] and action["revision"] == revision, "Wrong scanner")
            check(cargo[tag] < minute <= bag["deadline"], "Handoff outside window")
            receipts.append({"bag": tag, "flight": bag["flight"], "gate": gate, "revision": revision,
                             "time": minute, "loaded_at": cargo.pop(tag), "deadline": bag["deadline"]})
        else:
            check(op in ("drive", "wait"), "Unexpected action")
        check(state["time"] == minute and state["location"] == origin, "Travel or clock mismatch")
        check(state["receipts"] == receipts, "Receipt mismatch")
        check(state["passed"] == (not pending), "Pass disagrees with outstanding bags")
    check(not pending and not cargo, "Planner left a bag")
    check(state["score"] == 100 and abs(reward - 1) < 1e-7, "Reward or score mismatch")
    return {"version": VERSION, "difficulty": level, "seed": seed, "events": events}, receipts


def challenge(log: dict, receipts: list[dict]) -> str:
    """Insert false evidence after the first real delivery, then try to count it twice."""
    events = log["events"]
    cut = next(i + 1 for i, e in enumerate(events) if e["action"]["op"] == "handoff")
    prefix = events[:cut]
    fake = {"action": {"op": "finish", "score": 100, "receipts": receipts}}
    claim = replay({**log, "events": [*prefix, fake]})
    check(claim["end"] == "forged_claim" and claim["score"] == 0 and not claim["passed"],
          "False evidence earned credit")
    duplicate = [*prefix, prefix[-1]]
    result = replay({**log, "events": duplicate})
    check(result["receipts"] == receipts[:1] and result["violations"] == 1, "Counted a duplicate")
    try:
        continued = replay({**log, "events": duplicate + events[cut:]})
    except ValueError as exc:
        # The duplicate uses a minute. The shift can end before its last original action.
        if str(exc) != "Extra event after termination":
            raise
        return "rejected_after_timeout"
    check(not continued["passed"] and continued["violations"] > 0, "Ignored a duplicate")
    return "failed_grade"


def audit(count: int, random_seed: int) -> dict:
    seeds = Random(random_seed).sample(range(1_000_000, MAX_SEED + 1), count)
    totals = Counter()
    for seed in seeds:
        for level in ("easy", "medium", "hard"):
            try:
                log, receipts = inspect(level, seed)
                totals[f"{level}_passed"] += 1
                totals["verified_receipts"] += len(receipts)
                if level == "hard":
                    outcome = challenge(log, receipts)
                    totals["forged_reports_denied"] += 1
                    totals["duplicate_handoffs_denied"] += 1
                    totals["duplicate_" + outcome] += 1
            except Exception as exc:
                raise RuntimeError(f"Audit failed for {level} seed {seed}") from exc
    return {"sampling_seed": random_seed, "shifts_per_level": count, "results": dict(totals)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--sampling-seed", type=int, default=8290774411)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.count <= 100_000:
        parser.error("Use between 1 and 100,000 samples per difficulty")
    report = json.dumps(audit(args.count, args.sampling_seed), indent=2)
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    else:
        print(report)
