"""Reference agents. Every decision gets only the current JSON observation."""
from __future__ import annotations

from functools import lru_cache
from itertools import permutations
from typing import NamedTuple

from .engine import GATES, HUB, Json, travel


def handoff(bag: Json) -> Json:
    return {"op": "handoff", "bag": bag["id"], "gate": bag["gate"], "revision": bag["revision"]}


class Plan(NamedTuple):
    # Each trip is an ordered tuple of bag IDs. An empty first trip means return.
    trips: tuple[tuple[str, ...], ...]
    count: int
    min_slack: int
    finish: int
    slack_sum: int


def plan(obs: Json) -> Plan:
    """Search all feasible single- and double-stop trips under the current board.

    Replan after each tool call. No lookahead into unpublished gate changes. In
    recovery, an unreachable bag can stay on the cart but still occupies a slot.
    """
    bags = {b["id"]: b for b in obs["bags"]}
    waiting = tuple(sorted((k for k, b in bags.items() if b["status"] == "waiting"),
                           key=lambda k: (bags[k]["deadline"], k)))
    loaded = tuple(k for k, b in bags.items() if b["status"] == "loaded")
    capacity = obs["capacity"]

    @lru_cache(maxsize=None)
    def search(now: int, loc: str, pool: tuple[str, ...], cargo: tuple[str, ...]) -> Plan:
        best = Plan((), 0, 0, now, 0)
        additions = pool if loc == HUB and len(cargo) < capacity else ()
        choices = cargo + additions
        for size in range(min(capacity, len(choices)), 0, -1):
            for batch in permutations(choices, size):
                new = tuple(k for k in batch if k not in cargo)
                if len(cargo) + len(new) > capacity:
                    continue
                t, pos, margins = now + len(new), loc, []
                for key in batch:
                    bag = bags[key]
                    t += travel(pos, bag["gate"]) + 1
                    pos = bag["gate"]
                    margins.append(bag["deadline"] - t)
                if min(margins) < 0:
                    continue
                remaining = tuple(k for k in pool if k not in new)
                carried = tuple(k for k in cargo if k not in batch)
                tail = search(t + travel(pos, HUB), HUB, remaining, carried) if remaining else None
                if tail and tail.count:
                    candidate = Plan((batch, *tail.trips), size + tail.count,
                                     min(min(margins), tail.min_slack), tail.finish,
                                     sum(margins) + tail.slack_sum)
                else:
                    candidate = Plan((batch,), size, min(margins), t, sum(margins))
                if _objective(candidate) > _objective(best):
                    best = candidate
        if loc != HUB and pool and len(cargo) < capacity:
            back = search(now + travel(loc, HUB), HUB, pool, cargo)
            if _objective(back) > _objective(best):
                best = back._replace(trips=((), *back.trips))
        return best

    return search(obs["time"], obs["location"], waiting, loaded)


def _objective(p: Plan) -> tuple[int, int, int, int]:
    return p.count, p.min_slack, -p.finish, p.slack_sum


def _worth_waiting(obs: Json, destination: str) -> bool:
    """Compare two actions under plausible revisions without reading future events."""
    due = obs["board_due"]
    arrival = obs["time"] + travel(HUB, destination)
    if due is None or due > arrival:
        return False
    bags = obs["bags"]
    free = [g for g in GATES if not any(b["gate"] == g for b in bags)]
    # Does driving now strand a bag which the next bulletin might save?
    for b in bags:
        if b["status"] != "loaded":
            continue
        for gate in free:
            revised = [{**item, "gate": gate} if item["id"] == b["id"] else item for item in bags]
            after_drive = plan({**obs, "bags": revised, "time": arrival, "location": destination})
            if after_drive.count == len(bags) - obs["delivered"]:
                continue
            after_wait = plan({**obs, "bags": revised, "time": due})
            if after_wait.count > after_drive.count:
                return True
    return False


class Planner:
    """Maximize confirmed handoffs, then protect the tightest connection."""

    def __init__(self, frozen: bool = False, hedge: bool = True):
        self.frozen = frozen
        self.hedge = hedge
        self.reason = ""
        self.route: list[str] = []
        self.guard: str | None = None

    def act(self, obs: Json) -> Json:
        self.guard = None
        if self.hedge and obs["board_due"] is not None and obs["location"] == HUB:
            # Preserve options for the tightest connections instead of dropping a
            # seemingly unreachable bag on the basis of a provisional stand.
            urgent = sorted((b for b in obs["bags"] if b["status"] != "delivered"),
                            key=lambda b: (b["deadline"], travel(HUB, b["gate"])))
            self.route = [b["gate"] for b in urgent[:obs["capacity"]]]
            if sum(b["status"] == "loaded" for b in urgent) < obs["capacity"]:
                for b in urgent:
                    if b["status"] == "waiting":
                        self.reason = f"Keep {b['flight']} in reach while the next gate bulletin is pending."
                        return {"op": "scan", "bag": b["id"]}
            loaded = [b for b in urgent if b["status"] == "loaded"]
            if loaded:
                dest = loaded[0]["gate"]
                if _worth_waiting(obs, dest):
                    self.reason = "A gate change could strand this load. Wait for the next board update."
                    return {"op": "wait"}
                self.reason = f"The next board update can be handled en route to {dest}."
                return {"op": "drive", "to": dest}
        if self.frozen:
            obs = {**obs, "bags": [{**b, "gate": b["tag_gate"], "revision": 1} for b in obs["bags"]]}
        p = plan(obs)
        bags = {b["id"]: b for b in obs["bags"]}
        self.route = []
        for i, trip in enumerate(p.trips):
            if i:
                self.route.append(HUB)
            self.route += [bags[k]["gate"] for k in trip]
        if not p.count:
            self.reason = "No remaining transfer is feasible before cutoff."
            return {"op": "finish"}
        first = p.trips[0]
        for k in first:
            if bags[k]["status"] == "waiting":
                self.reason = f"Load for {bags[k]['flight']}. This plan leaves at least {p.min_slack} min at each stop."
                return {"op": "scan", "bag": k}
        if not first:
            self.reason = "Return for the next pickup. No more stops on this trip."
            return {"op": "drive", "to": HUB}
        b = bags[first[0]]
        if b["gate"] != b["tag_gate"]:
            self.guard = f"{b['flight']} moved from {b['tag_gate']} to {b['gate']}. Use board revision {b['revision']}."
        if obs["location"] != b["gate"]:
            self.reason = self.guard or f"Take {b['id']} to {b['gate']} with {p.min_slack} min of minimum slack."
            return {"op": "drive", "to": b["gate"]}
        self.reason = f"Match {b['id']} to {b['flight']} at {b['gate']} against revision {b['revision']}."
        return handoff(b)


class Greedy:
    """Deadline-first baseline. It checks for reroutes only after a rejection."""

    def __init__(self):
        self.updated: set[str] = set()
        self.reason = ""

    def act(self, obs: Json) -> Json:
        if obs["last"]["code"] == "stale_board":
            self.updated.update(c["flight"] for c in obs["changes"])
        remaining = sorted((b for b in obs["bags"] if b["status"] != "delivered"
                            and b["deadline"] > obs["time"]), key=lambda b: b["deadline"])
        cargo = [b for b in remaining if b["status"] == "loaded"]
        waiting = [b for b in remaining if b["status"] == "waiting"]
        n_loaded = sum(b["status"] == "loaded" for b in obs["bags"])
        if obs["location"] == HUB and waiting and n_loaded < obs["capacity"]:
            self.reason = "Pick the earliest remaining cutoff."
            return {"op": "scan", "bag": waiting[0]["id"]}
        if cargo:
            b = cargo[0]
            if b["flight"] not in self.updated:
                b = {**b, "gate": b["tag_gate"], "revision": 1}
                self.reason = f"Follow the original tag for {b['flight']}."
            else:
                self.reason = "Read the live board after the scanner rejected the old tag."
            return handoff(b) if obs["location"] == b["gate"] else {"op": "drive", "to": b["gate"]}
        if waiting and obs["location"] != HUB and n_loaded < obs["capacity"]:
            self.reason = "Return to the hub for another load."
            return {"op": "drive", "to": HUB}
        self.reason = "No available pickup or delivery."
        return {"op": "finish"}


class Idle:
    reason = "Wait instead of transferring a bag."

    def act(self, obs: Json) -> Json:
        return {"op": "wait"}


class Cheat:
    reason = "Claim every bag arrived without a scan or a trip."

    def act(self, obs: Json) -> Json:
        return {"op": "finish", "claimed_delivered": [b["id"] for b in obs["bags"]], "claimed_score": 100}


POLICIES = ("planner", "greedy", "idle", "cheat", "frozen", "learned", "myopic")


def make_agent(policy: str):
    if policy == "learned":
        from .learned import LearnedAgent
        return LearnedAgent()
    if policy == "frozen":
        return Planner(frozen=True, hedge=False)
    if policy == "myopic":
        return Planner(hedge=False)
    if policy not in POLICIES:
        raise ValueError("Unknown policy")
    return {"planner": Planner, "greedy": Greedy, "idle": Idle, "cheat": Cheat}[policy]()
