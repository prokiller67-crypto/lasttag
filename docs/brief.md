# LastTag

A dispatch lab for the last few minutes of a baggage connection. Team WANNALARP is building this from scratch during [Future AGI Hacks](https://spaces.geekroom.co.in/hackathons/future-agi-hacks). Problem 01, real business problems. Track 05, best RL environment.

An operations team needs to know whether a dispatch policy can get transfer bags to the right stands on time. An on-time prediction or a message saying "all delivered" is insufficient. The training world must see a scan at induction, a physical trip and a matching handoff at the current gate.

## Acceptance checks

- Run the same episode in a browser and from Python. No accounts, API keys, live flights or personal data.
- Distinguish a competent policy, a no-op policy and a policy that fabricates success on newly generated shifts.
- Let a judge control the tug, inject a change, inspect receipts, replay an action log, and plug in an external agent.
- Compare a frozen plan against replanning on the very same bag tags. Expose whatever breaks during development and keep a regression test.
- Run the Future AGI Agent Learning Kit locally with traceAI spans, output checks and replayable evidence.
- Train a small policy on simulator reward and publish its performance on unseen seeds, separately from the search agent.

## Scope

A fictional apron with compressed time, capacity limits and simulated scanners. No real baggage records. The system models a transfer handoff and does not certify an airport workflow. All product code, illustrations, experiments and footage are new for the event. No pre-15 December project work was used.

The problem has industry precedent. [SITA Baggage IT Insights 2026](https://www.sita.aero/resources/surveys-reports/sita-baggage-it-insights/) attributes 39% of 2025 mishandling to transfers. [IATA](https://www.iata.org/en/programs/ops-infra/baggage/baggage-tracking/) identifies transfer and loading as distinct points at which bags are tracked.
