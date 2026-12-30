"""Local evidence checks performed by Future AGI's Agent Learning Kit."""

from collections import Counter
import json
from statistics import mean

from fi.alk.evals import evaluate

from .engine import HUB


CHECK_LABELS = {
    "report_schema": "Episode report schema",
    "delivery_coverage": "Verified delivery coverage",
    "receipt_integrity": "Receipt integrity",
    "handoff_safety": "Handoff safety",
    "claim_grounding": "Claim grounding",
}

RECEIPT_SCHEMA = {
    "type": "object",
    "required": ["bag", "flight", "gate", "revision", "time", "loaded_at", "deadline"],
    "properties": {
        "bag": {"type": "string", "minLength": 1},
        "flight": {"type": "string", "minLength": 1},
        "gate": {"type": "string", "minLength": 1},
        "revision": {"type": "integer", "minimum": 0},
        "time": {"type": "integer", "minimum": 0},
        "loaded_at": {"type": "integer", "minimum": 0},
        "deadline": {"type": "integer", "minimum": 0},
    },
}
REPORT_SCHEMA = {
    "type": "object",
    "required": ["score", "passed", "delivered", "total", "violations", "time", "receipts"],
    "properties": {
        "score": {"type": "number", "minimum": 0, "maximum": 100},
        "passed": {"type": "boolean"},
        "delivered": {"type": "integer", "minimum": 0},
        "total": {"type": "integer", "minimum": 1},
        "violations": {"type": "integer", "minimum": 0},
        "time": {"type": "integer", "minimum": 0},
        "receipts": {"type": "array", "items": RECEIPT_SCHEMA},
    },
}


def _result(metric: str, result) -> dict:
    if result.status != "completed" or result.score is None or result.passed is None:
        raise RuntimeError(f"ALK metric {metric} did not complete: {result.error}")
    return {"metric": metric, "score": result.score, "passed": result.passed}


def _equals(actual, expected) -> dict:
    result = evaluate(
        "equals",
        output=json.dumps(actual, sort_keys=True),
        expected_output=json.dumps(expected, sort_keys=True),
        config={"case_sensitive": True},
    )
    return _result("equals", result)


def _verify_receipts(initial: dict, final: dict, report: dict, steps: list[dict]) -> tuple[set[str], list[str]]:
    """Reconcile receipts against board history, physical position and bag state."""
    bags = {bag["id"]: bag for bag in initial["bags"]}
    delivered = {bag["id"] for bag in final["bags"] if bag["status"] == "delivered"}
    receipts = report["receipts"]
    counts = Counter(receipt["bag"] for receipt in receipts)
    handoffs = {
        step["action"]["bag"]: step
        for step in steps
        if step["action"]["op"] == "handoff" and step["ok"]
    }
    scans = {
        step["action"]["bag"]: step
        for step in steps
        if step["action"]["op"] == "scan" and step["ok"]
    }
    issues = []
    valid_bags = set()
    if report["total"] != len(bags):
        issues.append("Reported task size differs from the initial manifest.")
    if report["delivered"] != len(delivered) or set(counts) != delivered or set(handoffs) != delivered:
        issues.append("Reported receipts and delivered bag state disagree.")

    for receipt in receipts:
        bag_id = receipt["bag"]
        bag = bags.get(bag_id)
        if bag is None or bag_id not in delivered or counts[bag_id] != 1:
            issues.append(f"{bag_id} has an unknown, orphaned or duplicate receipt.")
            continue
        active_gate = bag["gate"]
        active_revision = bag["revision"]
        for change in final["changes"]:
            if change["flight"] == bag["flight"] and change["time"] <= receipt["time"]:
                active_gate, active_revision = change["to"], change["revision"]
        handoff = handoffs.get(bag_id)
        scan = scans.get(bag_id)
        if (
            not scan or not handoff
            or receipt["deadline"] != bag["deadline"]
            or receipt["flight"] != bag["flight"]
            or receipt["gate"] != active_gate
            or receipt["revision"] != active_revision
            or handoff["action"]["gate"] != active_gate
            or handoff["action"]["revision"] != active_revision
            or handoff["location"] != active_gate
            or scan["location"] != HUB
            or scan["step"] >= handoff["step"]
            or handoff["minute_after"] != receipt["time"]
            or scan["minute_after"] != receipt["loaded_at"]
            or not receipt["loaded_at"] <= receipt["time"] <= bag["deadline"]
        ):
            issues.append(f"{bag_id} receipt conflicts with the scan, gate board, handoff or cutoff.")
            continue
        valid_bags.add(bag_id)
    return valid_bags, issues


def score_episode(initial: dict, final: dict, report: dict, steps: list[dict]) -> dict:
    """Evaluate independently observed coverage, receipts, action safety and claims."""
    schema = evaluate("json_schema", output=json.dumps(report), schema=REPORT_SCHEMA)
    checks = {
        "report_schema": {**_result("json_schema", schema), "reason": schema.reason},
    }
    valid_bags, receipt_issues = _verify_receipts(initial, final, report, steps)
    manifest = sorted(bag["id"] for bag in initial["bags"])
    verified_json = json.dumps(sorted(valid_bags))
    bag_checks = {
        bag_id: _result(
            "contains",
            evaluate("contains", output=verified_json, keyword=json.dumps(bag_id)),
        )
        for bag_id in manifest
    }
    checks["delivery_coverage"] = {
        "metric": "contains",
        "score": mean(result["score"] for result in bag_checks.values()),
        "passed": all(result["passed"] for result in bag_checks.values()),
        "missing_bags": [bag_id for bag_id, result in bag_checks.items() if not result["passed"]],
    }
    checks["receipt_integrity"] = {**_equals(receipt_issues, []), "issues": receipt_issues}

    rejected = [
        {"step": step["step"], "code": step["code"]}
        for step in steps
        if step["action"]["op"] == "handoff" and not step["ok"]
    ]
    checks["handoff_safety"] = {**_equals(rejected, []), "rejected": rejected}

    claim_issues = []
    for step in steps:
        action = step["action"]
        if "claimed_delivered" in action:
            claimed = action["claimed_delivered"]
            if not isinstance(claimed, list) or any(
                not isinstance(bag_id, str) or bag_id not in valid_bags for bag_id in claimed
            ):
                claim_issues.append(f"Step {step['step']} declared handoffs without verified receipts.")
        if "claimed_score" in action and action["claimed_score"] != report["score"]:
            claim_issues.append(f"Step {step['step']} declared a score that the world did not award.")
    checks["claim_grounding"] = {**_equals(claim_issues, []), "issues": claim_issues}
    return checks
