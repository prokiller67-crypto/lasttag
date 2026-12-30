"""A linear dispatch policy trained from simulated episode rewards."""

from dataclasses import dataclass
from functools import cache
from itertools import permutations
from typing import Any

from .engine import travel
from .weights import TRAINED_WEIGHTS

FEATURE_NAMES = (
    "handoffs_in_route",
    "route_duration",
    "time_to_first_handoff",
    "first_deadline_urgency",
    "tight_handoff_slack",
    "return_to_hub_duration",
    "omitted_bag_deadline_debt",
    "omitted_bags_at_risk",
    "pairing_travel_savings",
    "scans_in_route",
)

INITIAL_WEIGHTS = (1.2, 0.45, 0.35, 0.5, 0.30, 0.25, 0.8, 0.5, 0.1, 0.1)

Bag = dict[str, Any]
Action = dict[str, Any]


@dataclass(frozen=True)
class Dispatch:
    action: Action
    bag_ids: tuple[str, ...]
    slack: int
    features: tuple[float, ...]


@cache
def distance(origin: str, destination: str) -> int:
    return 0 if origin == destination else travel(origin, destination)


def handoff(bag: Bag) -> Action:
    return {
        "op": "handoff",
        "bag": bag["id"],
        "gate": bag["gate"],
        "revision": bag["revision"],
    }


def describe_route(
    route: tuple[Bag, ...], pending: list[Bag], location: str, minute: int
) -> Dispatch | None:
    pickups = [bag for bag in route if bag["status"] == "waiting"]
    end = minute + len(pickups)
    slacks = []
    position = location
    for bag in route:
        gate = bag["gate"]
        end += distance(position, gate) + 1
        slack = bag["deadline"] - end
        if slack < 0:
            return None
        slacks.append(slack)
        position = gate

    hub_return = end + distance(position, "HUB")
    bag_ids = tuple(bag["id"] for bag in route)
    omitted_slacks = []
    for bag in pending:
        if bag["id"] in bag_ids:
            continue
        if bag["status"] == "loaded":
            earliest = end + distance(position, bag["gate"]) + 1
        else:
            earliest = hub_return + distance("HUB", bag["gate"]) + 2
        omitted_slacks.append(bag["deadline"] - earliest)

    pairing_savings = 0
    if len(route) == 2:
        first_gate, second_gate = (bag["gate"] for bag in route)
        separate = distance(first_gate, "HUB") + distance("HUB", second_gate)
        pairing_savings = separate - distance(first_gate, second_gate)

    features = (
        float(len(route)),
        -(end - minute) / 10,
        -(len(pickups) + distance(location, route[0]["gate"]) + 1) / 10,
        -min(slacks[0], 25) / 10,
        -sum(max(0, 4 - slack) for slack in slacks) / 4,
        -(hub_return - minute) / 10,
        -sum(min(15, max(0, 4 - slack)) for slack in omitted_slacks) / 10,
        -float(sum(slack < 0 for slack in omitted_slacks)),
        pairing_savings / 10,
        -float(len(pickups)),
    )
    action = (
        {"op": "scan", "bag": pickups[0]["id"]}
        if pickups
        else {"op": "drive", "to": route[0]["gate"]}
    )
    return Dispatch(action, bag_ids, min(slacks), features)


class LearnedAgent:
    """Rank visible one- and two-bag routes and execute the first action."""

    def __init__(self, weights: tuple[float, ...] = TRAINED_WEIGHTS) -> None:
        if len(weights) != len(FEATURE_NAMES):
            raise ValueError("Every dispatch feature needs one policy weight.")
        self.weights = weights
        self.reason = ""

    def act(self, obs: dict[str, Any]) -> Action:
        self.reason = "Finish with the current dispatch record."
        if obs["done"]:
            return {"op": "finish"}

        minute, location = obs["time"], obs["location"]
        pending = [bag for bag in obs["bags"] if bag["status"] in {"waiting", "loaded"}]
        loaded = [bag for bag in pending if bag["status"] == "loaded"]
        waiting = [bag for bag in pending if bag["status"] == "waiting"]
        available_slots = obs["capacity"] - len(loaded)

        onsite = [
            bag for bag in loaded if bag["gate"] == location and bag["deadline"] >= minute + 1
        ]
        if onsite:
            bag = min(onsite, key=lambda item: (item["deadline"], item["id"]))
            self.reason = f"Handoff {bag['id']} at observed gate {location}, revision {bag['revision']}."
            return handoff(bag)

        eligible = loaded + waiting if location == "HUB" and available_slots else loaded
        best_plan = None
        best_score = float("-inf")
        for count in range(1, min(len(eligible), obs["capacity"]) + 1):
            for route in permutations(eligible, count):
                pickups = sum(bag["status"] == "waiting" for bag in route)
                if pickups > available_slots:
                    continue
                plan = describe_route(route, pending, location, minute)
                if plan is None:
                    continue
                score = sum(weight * value for weight, value in zip(self.weights, plan.features))
                if score > best_score:
                    best_plan, best_score = plan, score

        if best_plan is not None:
            bags = ", ".join(best_plan.bag_ids)
            self.reason = f"Learned route for {bags} has {best_plan.slack} min of visible deadline slack."
            return best_plan.action

        if location != "HUB" and available_slots > 0:
            pickup_minute = minute + distance(location, "HUB") + 2
            if any(pickup_minute + distance("HUB", bag["gate"]) <= bag["deadline"] for bag in waiting):
                self.reason = "Return to the hub for the next feasible pickup."
                return {"op": "drive", "to": "HUB"}

        return {"op": "finish"}
