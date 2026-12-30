# LastTag

**Can a dispatch agent save a tight connection when the gate moves?**

LastTag is a reinforcement learning environment for airport baggage transfers. A two-slot tug must collect bags, cross a simulated apron and hand each bag to its current flight before loading closes. A paper label can go stale mid-trip. Only the world's scanners can issue receipts.

Built by **WANNALARP** for [Future AGI Hacks](https://spaces.geekroom.co.in/hackathons/future-agi-hacks) · Real business problems · Best RL environment.

## Try a shift

Python 3.12 or later, standard library only. No model account, keys, or airport access required.

```bash
git clone https://github.com/prokiller67-crypto/lasttag.git
cd lasttag
python3 -m lasttag compare --difficulty hard --seed 42
python3 -m lasttag run --agent planner --trace --log shift.json
python3 -m lasttag grade shift.json --difficulty hard --seed 42
python3 -m unittest discover -s tests
```

Try your own seed between 0 and 2,147,483,647. A run fixes a manifest and a private event schedule. The agent sees the current dispatch board and when it is due to refresh. It never sees the pending destination or the seed.

| Task | Job | What can fail |
| --- | --- | --- |
| Easy | Two bags, one trip | Wrong scanner, duplicate, late handoff |
| Medium | Four bags, two slots | Poor pairings consume a second trip's margin |
| Hard | Five bags, a live gate change | Acting on an obsolete label, leaving a tight connection behind |

## Why build a simulator?

[SITA's 2026 report](https://www.sita.aero/resources/surveys-reports/sita-baggage-it-insights/) attributes 39% of 2025 baggage mishandling to transfers. [IATA](https://www.iata.org/en/programs/ops-infra/baggage/baggage-tracking/) identifies transfer and loading as separate tracking points. Dispatch software can sound convincing even when a connection is missed. LastTag gives developers a small world where they can replay that mistake, inspect the relevant custody records and test a correction before connecting to operational systems.

## How claims are checked

The environment owns time, gate revisions, capacity, custody and grade. A handoff must reference a scanned bag, the tug's actual position, the latest assignment and an open cutoff. A forged score ends the episode at zero. A stale attempt earns a violation even if the agent subsequently delivers the bag. The judge can replay a list of actions against an independently chosen seed using a fresh process. Supervisor edits are excluded from normal grading.

## Results on 3,000 new shifts

Each entry counts passes in 1,000 shifts per difficulty, seeds 31000 through 31999. All policies receive the same shifts. These are simulator results, not airport performance estimates.

| Policy | Easy | Medium | Hard |
| --- | ---: | ---: | ---: |
| Lookahead planner | 1,000 | 1,000 | 1,000 |
| Trained linear policy | 1,000 | 1,000 | 940 |
| Early planner, before the bulletin fix | 1,000 | 1,000 | 821 |
| Earliest deadline with printed tags | 1,000 | 996 | 0 |
| Do nothing | 0 | 0 | 0 |
| Claim every delivery | 0 | 0 | 0 |

Reproduce the [benchmark](evidence/benchmark.json) with `python3 -m lasttag benchmark --start 31000 --count 1000`. The [training experiment](docs/training.md) uses a separate split. The learned policy fits ten weights using only episode returns. The search planner is a separate control.

## Bring an agent

See the [action contract and replay format](docs/agent-api.md). Use `python3 -m lasttag stdio --difficulty hard --seed 7301` to control a fresh judge over JSON Lines.

## Future AGI integration

The [LastTag world](lasttag/alk_world.py) registers with **Agent Learning Kit**. Its simulation runner connects the environment to five policies. Local ALK evaluations check delivery coverage, report shape, receipt integrity, attempted handoffs and unsupported claims. **traceAI** records one span per decision and tool call. See the [full JSON export](evidence/future-agi.json) and [reproduction guide](docs/future-agi.md).

On hard shift 2, ALK found that the first planner left BG5121 behind. It planned around B4 even though the board was about to update. Keeping that urgent bag on the tug allowed the next decision to use B1. Verified coverage rose from 4/5 to 5/5. This regression case is separate from the 180-episode ALK suite.

```bash
python3.12 -m venv .venv-alk
source .venv-alk/bin/activate
python -m pip install -r requirements-eval.txt
python -m lasttag.futureagi --output local-evidence.json
python -m unittest discover -s tests
```

## Scope and attribution

This is a fictional two-road transfer yard with explicit, simplified rules. It models handoff at a stand, not aircraft loading, passenger tracking, real vehicle operation or airline compliance. Human supervisors can change a stand, including making a shift impossible. No real passenger information or airline systems are used.

All LastTag-specific code and assets were started during the hackathon after 15 December 2026. The project uses AI-assisted programming and design. No pre-existing team code or precomputed answer table was used. See the [original project brief](docs/brief.md).
