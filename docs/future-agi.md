# Reproduce the Future AGI evidence

Use a dedicated Python 3.12 environment for the official Agent Learning Kit and traceAI SDKs. The initial install fetches dependencies. Simulation, evaluation and trace export run locally after that.

```bash
python3.12 -m venv .venv-alk
source .venv-alk/bin/activate
python -m pip install -r requirements-eval.txt
python -m lasttag.futureagi --seeds 12 --start 41000 --output evidence/future-agi.json
python -m unittest discover -s tests -p test_futureagi.py
```

## Simulation and scoring

LastTag registers a baggage transfer world with `fi.alk.simulate`. `SimulationRunner` executes a `SimulationSpec` for each difficulty and policy. Its scenarios use fresh seeded worlds, and its callable endpoint gives the policy a detached observation on each turn. The world plugin records the SDK's case results, tool calls, events and evaluations. The resulting JSON carries each ALK run's spec hash, case IDs and local evaluator results.

The 180-episode suite covers Easy, Medium and Hard with 12 seeds each for Planner, Learned, Greedy, Idle and Cheat. The episode score comes from the world on a 0 to 100 point scale. Each ALK check scores between 0 and 1. `pass_rate` is the fraction of episodes that passed.

| ALK check | Metric | Evidence checked |
| --- | --- | --- |
| Episode report schema | `json_schema` | Required score, state and structured receipt fields |
| Verified delivery coverage | `contains` per manifest ID | Fraction of assigned bags backed by verified receipts |
| Receipt integrity | `equals` | Unique bag IDs, matching scan and handoff actions, active gate and revision at transfer, and delivery within cutoff |
| Handoff safety | `equals` | Rejected handoff actions on the trajectory, including stale gate revisions |
| Claim grounding | `equals` | Any policy-declared score or delivery claim against the world score and verified receipts |

The CLI uses deterministic `fi.alk.evals.evaluate` metrics. An Idle episode can have consistent empty receipts and still fail verified delivery coverage. A Cheat episode also fails claim grounding when it claims completed handoffs and a full score without receipts.

## Trace and fixes

The hard shift with seed 42 originates in the same simulation runner. Future AGI's `FITracer` writes a root episode, an agent decision and tool span per action, gate update events, and one evaluator span with all five check scores. An OpenTelemetry in-memory exporter supplies the trace and span IDs, parent links, attributes and measured durations. The run uses an application-owned provider with no network exporter. All data is synthetic.

- **Stale gate binding, hard seed 42.** Greedy drove to A2 and attempted the handoff against revision 1. The live board had moved NX133 to B3, revision 2. The tool rejected the handoff on step 4 and ALK flagged handoff safety. Planner followed the live board and obtained a revision-2 receipt at B3 at minute 12. It passed with all five bags and no violations.
- **Partial delivery, hard seed 2.** Myopic missed BG5121, producing verified delivery coverage of 0.8. Planner scanned BG5121 before leaving the hub on step 2 while the next bulletin was pending. It then used the updated B1 assignment and raised coverage to 1.0. Both policies saw the same seeded gate update.

`comparison` and `coverage_comparison` store the observed before-and-after actions and outcomes on their fixed regression seeds. Those seeds sit outside the aggregate suite. `trace.steps` stores the full ordered planner trajectory on seed 42. `trace.spans` stores the exported traceAI spans in wall-clock order, with `start_ms` relative to the episode root. Episode `time` and action `minute_before` and `minute_after` are simulated minutes. Trace IDs, span IDs and elapsed durations vary across runs.

[Future AGI simulation SDK](https://docs.futureagi.com/docs/agent-learning-kit/simulate) · [Future AGI local evals](https://docs.futureagi.com/docs/agent-learning-kit/evals) · [traceAI custom spans](https://docs.futureagi.com/docs/sdk/tracing/fitracer/)
