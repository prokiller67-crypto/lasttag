"""Run a seeded LastTag world as a native Agent Learning Kit environment."""

from contextlib import nullcontext
from copy import deepcopy
from functools import partial
import json

import fi.alk.simulate as alk
from fi.simulate.environments.base import EnvironmentManifest
from fi.simulate.runtime.spec import ArtifactPolicy, ExecutionPolicy, RuntimeRequirements
from fi.simulate.simulator.builtins import SimulatorManifest, SimulatorPolicyDescriptor
from fi_instrumentation.fi_types import FiSpanKindValues as SpanKind
from opentelemetry.context import Context

from .agents import make_agent
from .alk_evals import score_episode
from .engine import Environment


WORLD_ADAPTER = "lasttag_baggage_shift"
WORLD_KIND = "baggage_transfer"
CLOCK_ADAPTER = "lasttag_seeded_clock"
alk.register_simulator(
    CLOCK_ADAPTER,
    SimulatorPolicyDescriptor(
        SimulatorManifest(CLOCK_ADAPTER, notes="Seeded shifts and gate updates owned by the LastTag world."),
    ),
)


def _span(tracer, name: str, kind: SpanKind, attributes: dict, *, root: bool = False):
    if tracer is None:
        return nullcontext()
    return tracer.start_as_current_span(
        name, fi_span_kind=kind, attributes=attributes,
        context=Context() if root else None,
    )


def _step_evidence(before: dict, after: dict, action: dict) -> dict:
    bag = next((row for row in after["bags"] if row["id"] == action.get("bag")), None)
    step = {
        "step": after["step"], "action": action,
        "minute_before": before["time"], "minute_after": after["time"],
        "location_before": before["location"], "location": after["location"],
        "score": after["score"], "reward": after["reward"],
        "ok": after["last"]["ok"], "code": after["last"]["code"],
        "message": after["last"]["message"],
        "gate_changes": after["changes"][len(before["changes"]):],
        "receipts": after["receipts"][len(before["receipts"]):],
    }
    if bag is not None:
        step["board"] = {key: bag[key] for key in ("flight", "gate", "revision", "tag_gate", "deadline")}
    return step


async def _run_shift(target, difficulty: str, seed: int, agent_name: str, tracer) -> dict:
    env = Environment(difficulty, seed)
    policy = target()
    agent = alk.CallableAgentEndpoint(policy.act, name=agent_name)
    initial = env.observe()
    observation = initial
    steps = []
    episode_attrs = {"lasttag.agent": agent_name, "lasttag.difficulty": difficulty, "lasttag.seed": seed}
    with _span(tracer, "lasttag.episode", SpanKind.CHAIN, episode_attrs, root=True) as episode_span:
        if episode_span is not None:
            episode_span.set_input({"bags": initial["bags"], "horizon": initial["horizon"], "capacity": initial["capacity"]})
        while not observation["done"]:
            attrs = {
                "lasttag.step": observation["step"] + 1,
                "lasttag.minute_before": observation["time"],
                "lasttag.location_before": observation["location"],
            }
            with _span(tracer, "agent.decide", SpanKind.AGENT, attrs) as decision_span:
                action = await agent.invoke(deepcopy(observation))
                decision = {"action": action, "reason": getattr(policy, "reason", "")}
                if decision_span is not None:
                    decision_span.set_input({"minute": observation["time"], "location": observation["location"]})
                    decision_span.set_output(decision)
            with _span(tracer, f"world.{action['op']}", SpanKind.TOOL, attrs) as tool_span:
                updated = env.step(action)
                step = _step_evidence(observation, updated, action)
                step["reason"] = decision["reason"]
                if tool_span is not None:
                    tool_span.set_input(action)
                    tool_span.set_output(step)
                    tool_span.set_attributes({
                        "lasttag.op": action["op"], "lasttag.code": step["code"],
                        "lasttag.ok": step["ok"], "lasttag.location": step["location"],
                        "lasttag.minute_after": step["minute_after"],
                    })
                    for change in step["gate_changes"]:
                        tool_span.add_event("dispatch.gate_change", attributes=change)
            steps.append(step)
            observation = updated
        report = env.report()
        with _span(tracer, "alk.evaluate_episode", SpanKind.EVALUATOR, {}) as eval_span:
            checks = score_episode(initial, observation, report, steps)
            if eval_span is not None:
                eval_span.set_output(checks)
                for key, check in checks.items():
                    eval_span.set_attribute(f"lasttag.eval.{key}.score", check["score"])
                    eval_span.set_attribute(f"lasttag.eval.{key}.passed", check["passed"])
        if episode_span is not None:
            episode_span.set_attributes({
                "lasttag.environment_score": report["score"],
                "lasttag.passed": report["passed"],
                "lasttag.delivered": report["delivered"],
                "lasttag.minute_after": report["time"],
            })
            episode_span.set_output(report)
    return {"report": report, "checks": checks, "steps": steps}


@alk.register_environment(WORLD_ADAPTER)
class BaggageShiftPlugin:
    manifest = EnvironmentManifest(name=WORLD_ADAPTER, world_kinds=[WORLD_KIND])

    async def run(self, spec, *, target, agent_wrapper_kwargs, on_case_start, on_case_complete, **_):
        difficulty = spec.environment.config["difficulty"]
        name = spec.target.config["policy"]
        trace_config = agent_wrapper_kwargs or {}
        results = []
        for index, case in enumerate(spec.scenario.dataset):
            if on_case_start is not None:
                await on_case_start(index)
            seed = case.persona["seed"]
            tracer = trace_config.get("tracer") if seed == trace_config.get("seed") else None
            episode = await _run_shift(target, difficulty, seed, name, tracer)
            steps = episode["steps"]
            result = alk.TestCaseResult(
                persona=case,
                transcript="\n".join(f"{step['step']}. {step['action']['op']}: {step['message']}" for step in steps),
                messages=[
                    {"role": role, "content": json.dumps(payload)}
                    for step in steps
                    for role, payload in (("assistant", step["action"]), ("tool", step))
                ],
                tool_calls=[step["action"] for step in steps],
                events=[
                    alk.SimulationEvent(type="tool.completed", name=step["action"]["op"], payload=step)
                    for step in steps
                ],
                metadata={"world_report": episode["report"]},
                evaluation=episode["checks"],
            )
            if on_case_complete is not None:
                await on_case_complete(index, result)
            results.append(result)
        return alk.TestReport(results=results)


async def run_batch(difficulty: str, name: str, seeds: list[int], *, tracer=None, trace_seed=None) -> dict:
    """Create a typed ALK scenario and return its completed cases and run IDs."""
    spec = alk.SimulationSpec(
        run_id=f"lasttag-{difficulty}-{name}-{seeds[0]}-{seeds[-1]}",
        environment=alk.EnvironmentSpec(adapter=WORLD_ADAPTER, world_kind=WORLD_KIND, config={"difficulty": difficulty}),
        target=alk.AgentEndpointSpec(adapter="callable", config={"policy": name}),
        simulator=alk.SimulatorPolicySpec(adapter=CLOCK_ADAPTER),
        execution=ExecutionPolicy(runtime=RuntimeRequirements(network_policy="offline")),
        artifacts=ArtifactPolicy(enabled=False),
        scenario=alk.Scenario(
            name=f"{difficulty}-baggage-shift",
            kind="task",
            dataset=[
                alk.Persona(
                    persona={"seed": seed},
                    situation=f"Run a {difficulty} baggage transfer shift for seed {seed}.",
                    outcome="Verify every handoff before its flight cutoff with zero violations.",
                )
                for seed in seeds
            ],
        ),
    )
    report = await alk.SimulationRunner().run(
        spec, target=partial(make_agent, name),
        agent_wrapper_kwargs={"tracer": tracer, "seed": trace_seed},
    )
    if report.status != alk.RunStatus.COMPLETED or len(report.test_cases) != len(seeds):
        raise RuntimeError(f"ALK simulation {spec.run_id} failed: {report.failure}")
    cases = []
    for case in report.test_cases:
        result = case.result
        if result is None or result.evaluation is None:
            raise RuntimeError(f"ALK case {case.test_case_id} has no episode evidence")
        cases.append({
            "case_id": case.test_case_id,
            "seed": case.persona.persona["seed"], "difficulty": difficulty, "agent": name,
            **result.metadata["world_report"], "evals": result.evaluation,
            "steps": [event.payload for event in result.events],
        })
    return {
        "run_id": report.run_id, "status": report.status.value,
        "schema": report.schema_version, "spec_hash": report.spec_hash,
        "cases": cases,
    }
