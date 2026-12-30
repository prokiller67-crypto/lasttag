# LastTag

[Run the simulator](https://prokiller67-crypto.github.io/lasttag/) · [Watch the 2:08 demo](https://drive.google.com/file/d/15zv4Dm6qVX51fdroAf4-QOg4oxidMlDV/view) · [View seven slides](https://docs.google.com/presentation/d/1bF8YSzeqk3JESLkQrr57-DvuA2uuHF2ATlnaJi1V8Rc/edit) · [Inspect Future AGI evidence](https://prokiller67-crypto.github.io/lasttag/#evidence)

[Download the single-file simulator](https://github.com/prokiller67-crypto/lasttag/releases/download/v1.2.1/LastTag.html) and open it in a modern desktop browser to run the full demo offline.

**The bag says A2. The flight just moved to B3. Can an agent save the connection?**

LastTag is a reinforcement learning environment for airport baggage transfers. A two-slot tug must collect bags, cross a simulated apron and hand each bag to its current flight before loading closes. A paper label can go stale mid-trip. Only the world's scanners can issue receipts.

Built by **WANNALARP** for [Future AGI Hacks](https://spaces.geekroom.co.in/hackathons/future-agi-hacks) · Real business problems · Best RL environment.

[![The LastTag simulator shows NX133 moving from gate A2 to B3 while the tug carries two bags](docs/images/lasttag.png)](https://prokiller67-crypto.github.io/lasttag/?level=hard&seed=42&agent=planner)

## One minute at the dispatch desk

1. Open [Hard shift 42](https://prokiller67-crypto.github.io/lasttag/?level=hard&seed=42&agent=planner). Click **Step** three times. The tug arrives at A2 after a gate change. Check the dashed route to B3.
2. Press **Run agent**, then **Receipts**. Flight NX133 has a revision 2 handoff at 14:12, two minutes before cutoff.
3. Open [Compare agents](https://prokiller67-crypto.github.io/lasttag/#compare). Old tag gets all five bags there but earns 85 and fails for one unsafe attempt. Idle and False claim both score zero.
4. Click **Watch** for Old tag and then **Review failure**. Compare its step 4 with a passing continuation. Download the alternative or inspect the checkpoint on the map. The original score stays at 85.
5. Change the seed and try **Change gate** or **Take over here**. Use **Export** and **Verify log** to inspect the judge's work.

## Try a shift

Python 3.12 or later, standard library only. No model account, keys, or airport access required.

```bash
git clone https://github.com/prokiller67-crypto/lasttag.git
cd lasttag
python3 -m scripts.referee
```

**Track 05 test.** The [referee](scripts/referee.py) picks a fresh seed and runs three controls on each difficulty. Each policy talks to a separate Python judge over JSON Lines. A second run replays the actions and checks every outcome. The planner should pass, Idle should time out, and False claim should forfeit. Use `--seed 7301 --output my-shifts` to save all nine logs in a new directory. [Connect your own agent](docs/agent-api.md).

To inspect a particular episode and reproduce its grade, run these commands from the same folder.

```bash
python3 -m lasttag compare --difficulty hard --seed 42
python3 -m lasttag run --agent planner --trace --log shift.json
python3 -m lasttag grade shift.json --difficulty hard --seed 42
python3 -m lasttag run --agent greedy --log failed.json
python3 -m lasttag recover failed.json --difficulty hard --seed 42
python3 -m unittest discover -s tests
```

Try your own seed between 0 and 2,147,483,647. A run fixes a manifest and a private event schedule. The agent sees the current dispatch board and when it is due to refresh. It never sees the pending destination or the seed.

| Task | Job | What can fail |
| --- | --- | --- |
| Easy | Two bags, one trip | Wrong scanner, duplicate, late handoff |
| Medium | Four bags, two slots | Poor pairings consume a second trip's margin |
| Hard | Five bags, a live gate change | Acting on an obsolete label, leaving a tight connection behind |

## Why build a simulator?

[SITA's 2026 report](https://www.sita.aero/resources/surveys-reports/sita-baggage-it-insights/) attributes 39% of 2025 baggage mishandling to transfers and estimates a global average cost of $260 per mishandled bag. [IATA](https://www.iata.org/en/programs/ops-infra/baggage/baggage-tracking/) identifies transfer and loading as separate tracking points.

Consider a regional ground handler testing a dispatch update before an airport trial. Did it save a connection by rerouting a tug, or did it count a bag at the wrong gate? LastTag lets a dispatcher test that question on repeatable shifts. The agent chooses pickups and routes. A person controls gate overrides, reviews exceptions and decides whether to change the policy. All actions stay in the simulator. We have no measured savings from live airport operations.

### Find the last decision the planner can fix

Open [a missed connection](https://prokiller67-crypto.github.io/lasttag/?level=hard&agent=learned&seed=31019) and select **Run agent** followed by **Review failure**. LastTag searches the original checkpoints from newest to oldest, tests replacement actions and replays the full proposed log. On this shift the trained policy leaves BG1657 at the hub. The planner picks it up on step 2 and verifies all five handoffs. Supervisor instructions stay in place. When the planner finds no passing continuation, the app says so.

<details>
<summary>See the scanner rejection and verified alternative on shift 42</summary>

![The A2 handoff failed at 14:08. Driving to B3 from 14:07 produced five verified receipts and no violations.](docs/images/recovery.png)

</details>

## How claims are checked

The environment owns time, gate revisions, capacity, custody and grade. A handoff must reference a scanned bag, the tug's actual position, the latest assignment and an open cutoff. A forged score ends the episode at zero. A stale attempt earns a violation even if the agent subsequently delivers the bag. The judge can replay a list of actions against an independently chosen seed using a fresh process. Supervisor edits are excluded from normal grading.

We ran a separate [custody audit](scripts/audit.py) on 10,000 new seeds per level. It recomputed travel time, cargo and handoffs from public observations using a second map calculation. All 110,000 planner receipts matched. After the first valid delivery in each hard shift we tried two changes to its log. **No false report or duplicate handoff passed in 20,000 attempts.** See the [counts and sampling seed](evidence/audit.json) or run `python3 -m scripts.audit --count 10000`. The audit checks these failure modes inside the simulator. Its trust boundary is the judge's own Python process.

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

The optional [Gymnasium adapter](docs/gymnasium.md) exposes 21 discrete actions, a numeric observation and an action mask. It preserves the core score and reward, including penalties for invalid moves. The raw JSON interface also lets the judge test fabricated claims and stale revisions.

## Run the web app locally

Install Python 3.12+ and Node.js 20+. The site runs the same Python engine and policies in a Pyodide worker. The static build includes the runtime, fonts and evaluation evidence, so it works without external API calls. The first visit downloads the Python runtime.

```bash
npm ci --ignore-scripts
npm run build
npm run serve
```

Open [localhost:8321](http://127.0.0.1:8321). For an independent browser check, run `npx playwright install --only-shell chromium` and `npm run test:web`. The test starts its own local server or accepts `LASTTAG_URL` pointing at a deployed build. Set `SNAPSHOTS` to a directory to save images.

The [Pages workflow](.github/workflows/pages.yml) tests pull requests. To publish, dispatch the workflow manually from main. It runs both the Python and browser checks before deploying the static artifact.

## Present offline

- **Just the browser.** [LastTag.html](https://github.com/prokiller67-crypto/lasttag/releases/download/v1.2.1/LastTag.html) includes Python, the policies, map, fonts and evidence. Save the file and open it in a desktop browser with WebAssembly enabled. No installation, server or network connection is required. Sharing a scenario copies a link to the hosted simulator.
- **Browser and command line.** [LastTag-offline.zip](https://github.com/prokiller67-crypto/lasttag/releases/download/v1.2.1/LastTag-offline.zip) includes the prebuilt site, judge and three-control test. Extract the archive and follow `START-HERE.txt`. This option requires Python 3.12+.

To recreate both downloads after installing the web dependencies and Chromium, run

```bash
python3 -m scripts.package_portable .runs/LastTag.html
LASTTAG_URL="file://$PWD/.runs/LastTag.html" npm run test:web
python3 -m scripts.package_demo .runs/LastTag-offline.zip
```

For local HTML, the test turns networking off and fails on any HTTP request. Both formats were checked in Chromium, WebKit and Firefox. To repeat the other browser checks, run `npx playwright install webkit firefox`. Set `LASTTAG_BROWSER=webkit` or `LASTTAG_BROWSER=firefox` before either web test command. Chromium is the default.

## Future AGI integration

The [LastTag world](lasttag/alk_world.py) registers with **Agent Learning Kit**. Its simulation runner connects the environment to five policies. Local ALK evaluations check delivery coverage, report shape, receipt integrity, attempted handoffs and unsupported claims. **traceAI** records one span per decision and tool call. See the [full JSON export](evidence/future-agi.json) and [reproduction guide](docs/future-agi.md).

On hard shift 2, ALK found that the first planner left BG5121 behind. It planned around B4 even though the board was about to update. Keeping that urgent bag on the tug allowed the next decision to use B1. Verified coverage rose from 4/5 to 5/5. This regression case is separate from the 180-episode ALK suite.

<details>
<summary>View the local ALK results and traceAI spans</summary>

![Five ALK checks for 12 hard shifts per policy](docs/images/evals.png)
![A traceAI record of the two scans, gate change and recovery](docs/images/trace.png)

</details>

```bash
python3.12 -m venv .venv-alk
source .venv-alk/bin/activate
python -m pip install -r requirements-eval.txt
python -m lasttag.futureagi --output local-evidence.json
python -m unittest discover -s tests
```

## Scope and attribution

This is a fictional two-road transfer yard with explicit, simplified rules. It models handoff at a stand, not aircraft loading, passenger tracking, real vehicle operation or airline compliance. Human supervisors can change a stand, including making a shift impossible. No real passenger information or airline systems are used.

The core, planner, training loop and replay judge use Python. The browser uses native JavaScript, SVG and Pyodide in a worker. Agent Learning Kit and traceAI run in a separate local Python environment. [Sources and dependency credits](web/credits.html) are also available in the app.

All LastTag-specific code and assets were started during the hackathon after 15 December 2026. We used AI assistance for development, design and narration. The demo shows the actual simulator, with playback speed changes and close-ups. No pre-existing team code or precomputed answer table was used. See the [original project brief](docs/brief.md).
