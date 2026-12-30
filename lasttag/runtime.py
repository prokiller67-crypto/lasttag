"""Shared runner for the CLI, WebAssembly worker and judge's replay checks."""
from __future__ import annotations

import json
from copy import deepcopy

from .agents import POLICIES, make_agent
from .engine import BAG_COUNTS, GATES, MAX_SEED, MAX_STEPS, Environment, Json

COMPARISON = ("planner", "learned", "greedy", "idle", "cheat")
VERSION = 1
MAX_EDITS = 12


def run_episode(policy: str, difficulty: str, seed: int) -> Json:
    env = Environment(difficulty, seed)
    agent = make_agent(policy)
    obs = env.observe()
    actions = []
    while not obs["done"]:
        action = agent.act(obs)
        obs = env.step(action)
        actions.append(action)
    return {"policy": policy, "difficulty": difficulty, "seed": seed, **env.report(), "actions": actions}


def tournament(difficulty: str, seed: int, policies=COMPARISON) -> list[Json]:
    return [run_episode(p, difficulty, seed) for p in policies]


def benchmark(start: int, count: int, policies=COMPARISON) -> Json:
    if not 1 <= count <= 100_000 or not 0 <= start <= MAX_SEED + 1 - count:
        raise ValueError("Use 1 to 100,000 valid consecutive seeds")
    cells = []
    for difficulty in BAG_COUNTS:
        for policy in policies:
            # A long sweep only needs counters and up to five reproducible failures.
            # Scores are specified in hundredths, so sum fixed-point values exactly.
            passes = violations = delivered = bags = score_cents = 0
            missed = []
            for seed in range(start, start + count):
                result = run_episode(policy, difficulty, seed)
                if result["passed"]:
                    passes += 1
                elif len(missed) < 5:
                    missed.append(seed)
                score_cents += round(result["score"] * 100)
                violations += result["violations"]
                delivered += result["delivered"]
                bags += result["total"]
            average = round(score_cents / (100 * count), 4)
            cells.append({
                "difficulty": difficulty, "agent": policy, "episodes": count,
                "passes": passes, "mean_score": int(average) if average.is_integer() else average,
                "violations": violations, "delivered": delivered, "bags": bags,
                "failure_examples": missed,
            })
    return {"first_seed": start, "last_seed": start + count - 1, "cells": cells}


def replay(log: Json, *, allow_edits: bool = False, expected_seed: int | None = None,
           expected_difficulty: str | None = None) -> Json:
    """Rebuild the result. Never trust an uploaded grade, receipt, state or time."""
    if type(log) is not dict or set(log) != {"version", "difficulty", "seed", "events"}:
        raise ValueError("Supply only version, difficulty, seed and events")
    if type(log["version"]) is not int or log["version"] != VERSION:
        raise ValueError("Unsupported replay version")
    if expected_seed is not None and log["seed"] != expected_seed:
        raise ValueError("Replay belongs to another seed")
    if expected_difficulty is not None and log["difficulty"] != expected_difficulty:
        raise ValueError("Replay belongs to another difficulty")
    env = Environment(log["difficulty"], log["seed"])
    events = log["events"]
    if type(events) is not list or len(events) > MAX_STEPS + MAX_EDITS:
        raise ValueError("Invalid event count")
    edits = 0
    for event in events:
        if env.report()["done"]:
            raise ValueError("Extra event after termination")
        if type(event) is not dict:
            raise ValueError("Malformed replay event")
        if set(event) == {"action"}:
            env.step(event["action"])
        elif set(event) == {"redirect"} and allow_edits:
            edits += 1
            r = event["redirect"]
            if edits > MAX_EDITS or type(r) is not dict or set(r) != {"flight", "to"}:
                raise ValueError("Invalid supervisor intervention")
            env.redirect(r["flight"], r["to"])
        else:
            raise ValueError("Only policy actions are accepted in a standard replay")
    return {**env.report(), "supervisor_edits": edits, "standard": not edits}


def recovery(log: Json, *, allow_edits: bool = False, expected_seed: int | None = None,
             expected_difficulty: str | None = None) -> Json:
    """Find the latest checkpoint from which this planner can demonstrate a pass.

    The historical grade never changes. A passing continuation must preserve
    every supervisor instruction and survive a fresh replay of the whole log.
    """
    original = replay(log, allow_edits=allow_edits, expected_seed=expected_seed,
                      expected_difficulty=expected_difficulty)
    if not original["done"] or original["passed"]:
        raise ValueError("Choose a completed shift that did not pass")
    events = log["events"]
    env = Environment(log["difficulty"], log["seed"])
    snapshots = []
    rejection = None
    for index, event in enumerate(events):
        if "redirect" in event:
            env.redirect(**event["redirect"])
            snapshots.clear()  # Never discard an intervention to manufacture a success.
            continue
        if rejection is None:
            snapshots.append((index, deepcopy(env)))
        after = env.step(event["action"])
        if rejection is None and not after["last"]["ok"]:
            rejection = {"at": index, "step": after["step"], "minute": after["time"], **after["last"]}
    outstanding = sorted((b for b in env.observe()["bags"] if b["status"] != "delivered"),
                         key=lambda b: b["deadline"])
    review = {"original": original, "outstanding": outstanding, "first_rejection": rejection,
              "alternative": None}
    for index, branch in reversed(snapshots):
        state = branch.observe()
        if any(b["deadline"] <= state["time"] and b["status"] != "delivered" for b in state["bags"]):
            continue
        policy = make_agent("planner")
        first = policy.act(state)
        # The planner is deterministic and has no hidden decision state. If the
        # next move is identical, the later checkpoint already tested its suffix.
        rejected_here = rejection is not None and rejection["at"] == index
        if not rejected_here and first == events[index]["action"]:
            continue
        reason = policy.reason
        suffix = [{"action": first}]
        result = branch.step(first)
        while not result["done"] and not result["violations"]:
            action = policy.act(result)
            suffix.append({"action": action})
            result = branch.step(action)
        if not result["passed"]:
            continue
        candidate = {**log, "events": deepcopy(events[:index]) + suffix}
        grade = replay(candidate, allow_edits=allow_edits, expected_seed=log["seed"],
                       expected_difficulty=log["difficulty"])
        if not grade["passed"] or grade["supervisor_edits"] != original["supervisor_edits"]:
            raise RuntimeError("The recovery could not be verified")
        review["alternative"] = {
            "at": index, "step": state["step"] + 1, "minute": state["time"],
            "previous": deepcopy(events[index]["action"]), "replacement": first,
            "reason": reason, "grade": grade, "log": candidate,
        }
        break
    return review


class Session:
    """In-process controller. UI commands and policy actions are separate interfaces."""

    def __init__(self, difficulty="hard", seed=42, policy="planner"):
        self.env = Environment(difficulty, seed)
        self.log = {"version": VERSION, "seed": seed, "difficulty": difficulty, "events": []}
        self.edits = 0
        self.switch(policy)

    def switch(self, policy: str) -> None:
        if policy not in (*POLICIES, "manual"):
            raise ValueError("Unknown policy")
        self.policy = policy
        self.agent = make_agent(policy if policy != "manual" else "planner")

    def view(self) -> Json:
        obs = self.env.observe()
        proposed = None if obs["done"] else self.agent.act(deepcopy(obs))
        return {
            **obs, "seed": self.log["seed"], "policy": self.policy, "edits": self.edits,
            "next": proposed, "reason": self.agent.reason if proposed else "",
            "route": getattr(self.agent, "route", []) if proposed else [],
            "guard": getattr(self.agent, "guard", None) if proposed else None,
        }

    def take(self, action: Json | None = None) -> Json:
        if action is None:
            action = self.agent.act(self.env.observe())
        self.env.step(action)
        self.log["events"].append({"action": deepcopy(action)})
        return {**self.view(), "action": action}

    def redirect(self, flight: str, to: str) -> Json:
        if self.edits >= MAX_EDITS:
            raise ValueError("This shift has reached the intervention limit")
        self.env.redirect(flight, to)
        self.edits += 1
        record = {"flight": flight, "to": to}
        self.log["events"].append({"redirect": record})
        return {**self.view(), "redirect": record}


class Bridge:
    """Tiny JSON RPC surface shared by local development and the browser."""

    def __init__(self):
        self.session = Session()

    def handle(self, data: Json):
        cmd = data.get("cmd")
        if cmd == "reset":
            self.session = Session(data["difficulty"], data["seed"], data["policy"])
        s = self.session
        if cmd in ("reset", "view"):
            return s.view()
        if cmd == "switch":
            s.switch(data["policy"])
            return s.view()
        if cmd == "step":
            return s.take(data.get("action"))
        if cmd == "run":
            frames = []
            while not s.env.report()["done"]:
                frames.append(s.take())
            return frames
        if cmd == "redirect":
            return s.redirect(data["flight"], data["to"])
        if cmd == "compare":
            return tournament(s.log["difficulty"], s.log["seed"])
        if cmd == "recover":
            return recovery(s.log, allow_edits=True)
        if cmd == "export":
            return {"log": deepcopy(s.log), "grade": replay(s.log, allow_edits=True)}
        if cmd == "audit":
            return replay(data["log"], allow_edits=False,
                          expected_seed=s.log["seed"], expected_difficulty=s.log["difficulty"])
        if cmd == "fork":
            if type(data["at"]) is not int or not 0 <= data["at"] <= len(s.log["events"]):
                raise ValueError("Choose an existing step")
            branch = Session(s.log["difficulty"], s.log["seed"], data["policy"])
            for event in s.log["events"][:data["at"]]:
                if "redirect" in event:
                    branch.redirect(**event["redirect"])
                else:
                    branch.take(event["action"])
            self.session = branch
            return branch.view()
        raise ValueError("Unknown command")

    def call(self, request: str) -> str:
        return json.dumps(self.handle(json.loads(request)), separators=(",", ":"))
