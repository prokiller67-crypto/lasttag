"""Export local ALK simulation/eval results and a traceAI episode."""

import argparse
import asyncio
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
from statistics import mean

from .engine import MAX_SEED

DIFFICULTIES = ("easy", "medium", "hard")
AGENTS = ("planner", "learned", "greedy", "idle", "cheat")
DEFAULT_START = 41000
DEFAULT_SEEDS = 12
GATE_REGRESSION_SEED = 42
COVERAGE_REGRESSION_SEED = 2
DEPENDENCIES = ("agent-learning-kit", "fi-instrumentation-otel")


def _episode_summary(episode: dict) -> dict:
    return {
        key: episode[key]
        for key in ("case_id", "seed", "difficulty", "agent", "score", "passed", "delivered",
                    "total", "violations", "time", "step", "end", "evals")
    }


def _summary(run: dict) -> dict:
    cases = run["cases"]
    first = cases[0]
    return {
        "difficulty": first["difficulty"], "agent": first["agent"], "episodes": len(cases),
        "run_id": run["run_id"], "alk_status": run["status"], "alk_spec_hash": run["spec_hash"],
        "pass_rate": round(mean(case["passed"] for case in cases), 4),
        "mean_score": round(mean(case["score"] for case in cases), 2),
        "mean_violations": round(mean(case["violations"] for case in cases), 4),
        "evals": {
            key: {
                "pass_rate": round(mean(case["evals"][key]["passed"] for case in cases), 4),
                "mean_score": round(mean(case["evals"][key]["score"] for case in cases), 4),
            }
            for key in first["evals"]
        },
    }


def _gate_comparison(baseline: dict, fixed: dict) -> dict:
    failure = next((step for step in baseline["steps"] if step["code"] == "stale_board"), None)
    fixed_receipt = next(
        (receipt for receipt in fixed["receipts"] if failure and receipt["bag"] == failure["action"]["bag"]),
        None,
    )
    return {
        "seed": fixed["seed"], "difficulty": fixed["difficulty"],
        "baseline": {**_episode_summary(baseline), "first_stale_handoff": failure},
        "fixed": {**_episode_summary(fixed), "recovered_receipt": fixed_receipt},
    }


def _coverage_comparison(baseline: dict, fixed: dict) -> dict:
    first_difference = next(
        ((old, new) for old, new in zip(baseline["steps"], fixed["steps"]) if old["action"] != new["action"]),
        (None, None),
    )
    baseline_bags = {receipt["bag"] for receipt in baseline["receipts"]}
    recovered = [receipt for receipt in fixed["receipts"] if receipt["bag"] not in baseline_bags]
    return {
        "seed": fixed["seed"], "difficulty": fixed["difficulty"],
        "baseline": {**_episode_summary(baseline), "first_different_step": first_difference[0]},
        "fixed": {**_episode_summary(fixed), "first_different_step": first_difference[1],
                  "additional_receipts": recovered},
    }


def _trace(spans, episode: dict) -> dict:
    ordered = sorted(spans, key=lambda span: span.start_time)
    if not ordered:
        raise RuntimeError("traceAI produced no spans for the episode")
    root = ordered[0]
    world_spans = sum(span.name.startswith("world.") for span in ordered)
    if root.name != "lasttag.episode" or root.parent or world_spans != episode["step"]:
        raise RuntimeError("traceAI export is missing the episode root or an action span")
    return {
        "agent": episode["agent"], "difficulty": episode["difficulty"], "seed": episode["seed"],
        "trace_id": f"{root.context.trace_id:032x}",
        "episode": {**_episode_summary(episode), "receipts": episode["receipts"]},
        "steps": episode["steps"],
        "spans": [
            {
                "name": span.name,
                "span_id": f"{span.context.span_id:016x}",
                "parent_span_id": f"{span.parent.span_id:016x}" if span.parent else None,
                "start_ms": round((span.start_time - root.start_time) / 1_000_000, 4),
                "duration_ms": round((span.end_time - span.start_time) / 1_000_000, 4),
                "attributes": dict(span.attributes),
                "events": [{"name": event.name, "attributes": dict(event.attributes)} for event in span.events],
            }
            for span in ordered
        ],
    }


async def build_evidence(seeds: list[int]) -> dict:
    """Run every difficulty and policy in ALK and collect a real local trace."""
    if not seeds or len(seeds) != len(set(seeds)) or any(type(seed) is not int or not 0 <= seed <= MAX_SEED for seed in seeds):
        raise ValueError(f"Provide distinct integer seeds from 0 through {MAX_SEED}.")
    versions = {name: version(name) for name in DEPENDENCIES}
    # ALK imports LiteLLM even when using only its deterministic local metrics.
    # Set its offline switch before importing any SDK module that can load it.
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    os.environ["LITELLM_OFFLINE_MODE"] = "True"
    from fi_instrumentation import FITracer
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    from opentelemetry.sdk.trace.sampling import ALWAYS_ON

    from .alk_evals import CHECK_LABELS
    from .alk_world import run_batch

    runs = [
        await run_batch(difficulty, agent, seeds)
        for difficulty in DIFFICULTIES
        for agent in AGENTS
    ]
    baseline = (await run_batch("hard", "greedy", [GATE_REGRESSION_SEED]))["cases"][0]
    myopic = (await run_batch("hard", "myopic", [COVERAGE_REGRESSION_SEED]))["cases"][0]
    hedged = (await run_batch("hard", "planner", [COVERAGE_REGRESSION_SEED]))["cases"][0]

    exporter = InMemorySpanExporter()
    provider = TracerProvider(resource=Resource({"service.name": "lasttag"}), sampler=ALWAYS_ON, shutdown_on_exit=False)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = FITracer(provider.get_tracer("lasttag.futureagi"))
    try:
        traced_run = await run_batch("hard", "planner", [GATE_REGRESSION_SEED], tracer=tracer, trace_seed=GATE_REGRESSION_SEED)
        fixed = traced_run["cases"][0]
        trace = _trace(exporter.get_finished_spans(), fixed)
    finally:
        provider.shutdown()

    return {
        "schema_version": 1,
        "sdk_versions": versions,
        "simulation_schema": traced_run["schema"],
        "seeds": seeds,
        "units": {"environment_score": "0–100", "eval_score": "0–1", "pass_rate": "0–1",
                  "time": "simulated minutes", "trace_duration": "milliseconds"},
        "eval_labels": CHECK_LABELS,
        "summary": [_summary(run) for run in runs],
        "episodes": [_episode_summary(case) for run in runs for case in run["cases"]],
        "comparison": _gate_comparison(baseline, fixed),
        "coverage_comparison": _coverage_comparison(myopic, hedged),
        "trace": trace,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("evidence/future-agi.json"))
    parser.add_argument("--seeds", type=int, default=DEFAULT_SEEDS, help="Number of suite seeds per difficulty and policy")
    parser.add_argument("--start", type=int, default=DEFAULT_START, help="First suite seed")
    args = parser.parse_args()
    if args.seeds < 1 or args.start < 0 or args.start + args.seeds - 1 > MAX_SEED:
        parser.error(f"Choose a positive seed count and keep the seed range within 0–{MAX_SEED}.")
    try:
        evidence = asyncio.run(build_evidence(list(range(args.start, args.start + args.seeds))))
    except PackageNotFoundError as error:
        parser.exit(2, f"Missing {error.name}. Install dependencies from requirements-eval.txt.\n")
    artifact = json.dumps(evidence, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(artifact, encoding="utf-8")
    print(f"Wrote {len(evidence['episodes'])} ALK episode results and {len(evidence['trace']['spans'])} traceAI spans to {args.output}")


if __name__ == "__main__":
    main()
