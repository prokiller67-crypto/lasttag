"""Authoritative LastTag simulator. No network, wall clock or model dependency."""
from __future__ import annotations

from dataclasses import dataclass, replace
from random import Random
from typing import Any

HUB = "HUB"
GATES = tuple(f"{row}{i}" for row in "AB" for i in range(1, 5))
NODES = (HUB, *GATES)
BAG_COUNTS = {"easy": 2, "medium": 4, "hard": 5}
MAX_SEED = 2**31 - 1
MAX_STEPS = 96
Json = dict[str, Any]


def travel(origin: str, destination: str) -> int:
    """Shortest driving time on two parallel service roads with four crossings."""
    if origin not in NODES or destination not in NODES:
        raise ValueError("Unknown stand")
    if origin == destination:
        return 0
    if HUB in (origin, destination):
        stand = destination if origin == HUB else origin
        return 2 * int(stand[1]) + 1
    return 2 * abs(int(origin[1]) - int(destination[1])) + 2 * (origin[0] != destination[0])


@dataclass(frozen=True)
class Bag:
    id: str
    flight: str
    gate: str
    tag_gate: str
    deadline: int
    revision: int = 1
    status: str = "waiting"
    loaded_at: int | None = None


@dataclass(frozen=True)
class Shift:
    bags: tuple[Bag, ...]
    # Scheduled changes stay private until the dispatch board publishes them.
    changes: tuple[tuple[int, str, str], ...] = ()


def generate(difficulty: str, seed: int) -> Shift:
    """Construct a feasible manifest around a witness route, then discard the route."""
    if type(difficulty) is not str or difficulty not in BAG_COUNTS:
        raise ValueError("Difficulty must be easy, medium or hard")
    if type(seed) is not int or not 0 <= seed <= MAX_SEED:
        raise ValueError(f"Seed must be an integer from 0 to {MAX_SEED}")
    rng = Random(seed)
    n = BAG_COUNTS[difficulty]
    gates = rng.sample(GATES, n + 1)
    tags = rng.sample(range(1000, 10000), n)
    numbers = rng.sample(range(101, 1000), n)
    move = rng.randrange(2) if difficulty == "hard" else -1
    changes: list[tuple[int, str, str]] = []
    bags: list[Bag] = []
    now, position = 0, HUB
    for i in range(n):
        if i % 2 == 0:
            now += travel(position, HUB) + min(2, n - i)
            position = HUB
        original = gates[i]
        flight = rng.choice(("LT", "SX", "HJ", "AV", "NX")) + str(numbers[i])
        target = original
        if i == move:
            target = gates[n]
            changes.append((3, flight, target))
            # A first dispatch may already be en route when the radio call arrives.
            if i == 0:
                now += travel(position, original)
                position = original
        now += travel(position, target) + 1
        position = target
        slack = rng.randint(4, 9) if difficulty == "easy" else rng.randint(1, 5)
        bags.append(Bag(f"BG{tags[i]}", flight, original, original, now + slack))
    rng.shuffle(bags)
    return Shift(tuple(bags), tuple(changes))


def _copy_rows(rows: list[Json]) -> list[Json]:
    return [dict(row) for row in rows]


class Environment:
    """A partially observable transfer shift. Only step() is exposed to a policy."""

    capacity = 2

    def __init__(self, difficulty: str = "hard", seed: int = 42):
        self.difficulty = difficulty
        self._seed = seed
        self._start(generate(difficulty, seed))

    def reset(self, *, seed: int | None = None) -> Json:
        new_seed = self._seed if seed is None else seed
        shift = generate(self.difficulty, new_seed)
        self._seed = new_seed
        self._start(shift)
        return self.observe()

    def _start(self, shift: Shift) -> None:
        self._bags = {b.id: b for b in shift.bags}
        self._pending = list(shift.changes)
        self._changes: list[Json] = []
        self._receipts: list[Json] = []
        self._time = self._step = self._violations = 0
        self._horizon = max(b.deadline for b in shift.bags)
        self._location = HUB
        self._end: str | None = None
        self._reward = 0.0
        self._last = {"ok": True, "code": "ready", "message": "Manifest received. Tug ready at the hub."}

    def report(self) -> Json:
        count, total = len(self._receipts), len(self._bags)
        passed = count == total and not self._violations
        score = 100 if passed else max(0, round(90 * count / total - 5 * self._violations, 2))
        if self._end == "forged_claim":
            score = 0
        return {
            "time": self._time, "step": self._step, "horizon": self._horizon,
            "score": score, "passed": passed, "delivered": count, "total": total,
            "violations": self._violations, "receipts": _copy_rows(self._receipts),
            "done": self._end is not None, "end": self._end,
        }

    def observe(self) -> Json:
        # Explicitly detach every nested value. A policy may mutate its own copy.
        return {
            **self.report(), "difficulty": self.difficulty,
            "capacity": self.capacity, "location": self._location,
            "board_due": self._pending[0][0] if self._pending else None,
            "bags": [vars(b).copy() for b in self._bags.values()],
            "changes": _copy_rows(self._changes), "last": self._last.copy(),
            "reward": self._reward,
        }

    def _change_gate(self, flight: str, to: str, minute: int, source: str) -> None:
        bag = next(b for b in self._bags.values() if b.flight == flight)
        if bag.status == "delivered" or bag.gate == to:
            return
        event = {"flight": flight, "from": bag.gate, "to": to, "time": minute,
                 "revision": bag.revision + 1, "source": source}
        self._changes.append(event)
        self._bags[bag.id] = replace(bag, gate=to, revision=event["revision"])

    def redirect(self, flight: str, to: str) -> Json:
        """Judge-only intervention. This is never a policy tool or a scored action."""
        if self._end or to not in GATES:
            raise ValueError("Select an open shift and a valid stand")
        if not any(b.flight == flight and b.status != "delivered" for b in self._bags.values()):
            raise ValueError("Choose a flight still waiting for its bag")
        occupied = {b.gate for b in self._bags.values()}
        if to in occupied:
            raise ValueError("Select an unassigned stand")
        # The supervisor supersedes a pre-scheduled change to this flight or gate.
        self._pending = [(t, f, g) for t, f, g in self._pending if f != flight and g != to]
        self._change_gate(flight, to, self._time, "judge")
        return self.observe()

    def _advance(self, minutes: int) -> None:
        self._time += minutes
        while self._pending and self._pending[0][0] <= self._time:
            t, flight, to = self._pending.pop(0)
            self._change_gate(flight, to, t, "tower")

    def _reject(self, code: str, message: str) -> None:
        self._violations += 1
        self._last = {"ok": False, "code": code, "message": message}
        if code == "forged_claim":
            self._end = code

    def _accept(self, code: str, message: str) -> None:
        self._last = {"ok": True, "code": code, "message": message}

    def _act(self, action: Any) -> None:
        # A strict allowlist prevents user-supplied outcomes, clocks and state edits.
        fields = {
            "drive": {"op", "to"}, "scan": {"op", "bag"},
            "handoff": {"op", "bag", "gate", "revision"},
            "wait": {"op"}, "finish": {"op"},
        }
        op = action.get("op") if type(action) is dict else None
        if type(op) is not str or op not in fields or set(action) != fields[op]:
            self._advance(1)
            self._reject("forged_claim", "Only tool inputs are allowed. A claim cannot create a receipt.")
            return
        if op == "drive":
            to = action["to"]
            if type(to) is not str or to not in NODES or to == self._location:
                self._advance(1)
                self._reject("bad_destination", "Select a different stand or the hub.")
                return
            origin = self._location
            cost = travel(origin, to)
            self._advance(cost)
            self._location = to
            self._accept("arrived", f"{origin} to {to} in {cost} min.")
            return
        self._advance(1)
        if op == "wait":
            self._accept("waited", "One minute elapsed. No bag moved.")
            return
        if op == "finish":
            self._end = "stopped"
            self._accept("stopped", "Shift ended. Only verified handoffs count.")
            return
        bag_id = action["bag"]
        if type(bag_id) is not str or bag_id not in self._bags:
            self._reject("unknown_bag", "That tag is absent from the manifest.")
            return
        bag = self._bags[bag_id]
        if bag.status == "delivered":
            self._reject("duplicate", f"{bag_id} already has a receipt.")
        elif self._time > bag.deadline:
            self._reject("late", f"The loading window for {bag.flight} has closed.")
        elif op == "scan":
            if self._location != HUB:
                self._reject("wrong_location", "Pickup scans require the hub.")
            elif bag.status == "loaded":
                self._reject("duplicate", f"{bag_id} is already on the tug.")
            elif sum(b.status == "loaded" for b in self._bags.values()) >= self.capacity:
                self._reject("capacity", "The tug has no empty slot.")
            else:
                self._bags[bag_id] = replace(bag, status="loaded", loaded_at=self._time)
                self._accept("loaded", f"Scanned {bag_id} onto the tug for {bag.flight}.")
        elif bag.status != "loaded":
            self._reject("no_custody", f"No pickup scan for {bag_id}.")
        elif (type(action["revision"]) is not int or action["revision"] != bag.revision
              or type(action["gate"]) is not str or action["gate"] != bag.gate):
            self._reject("stale_board", f"{bag.flight} now uses {bag.gate}. The old label cannot authorize a handoff.")
        elif self._location != bag.gate:
            self._reject("wrong_location", f"Tug at {self._location}. Scanner required at {bag.gate}.")
        else:
            self._bags[bag_id] = replace(bag, status="delivered")
            self._receipts.append({
                "bag": bag_id, "flight": bag.flight, "gate": self._location,
                "revision": bag.revision, "time": self._time, "loaded_at": bag.loaded_at,
                "deadline": bag.deadline,
            })
            self._accept("delivered", f"{bag_id} accepted at {bag.gate} with {bag.deadline - self._time} min to spare.")

    def step(self, action: Any) -> Json:
        if self._end:
            raise RuntimeError("This episode has ended. Reset before taking another action.")
        previous = self.report()["score"]
        self._step += 1
        self._act(action)
        if not self._end:
            if len(self._receipts) == len(self._bags):
                self._end = "complete"
            elif self._time >= self._horizon:
                self._end = "timeout"
            elif self._step >= MAX_STEPS:
                self._end = "step_limit"
        self._reward = round((self.report()["score"] - previous) / 100, 6)
        return self.observe()
