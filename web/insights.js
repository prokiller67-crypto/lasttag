import { icon } from "./icons.js";
export const labels = {
  planner: "Planner",
  learned: "Trained",
  myopic: "Early planner",
  greedy: "Old tag",
  idle: "Idle",
  cheat: "False claim",
};
const notes = {
  planner: "Replans when the board changes",
  learned: "Ranks routes using 10 learned weights",
  greedy: "Trusts the printed gate until rejected",
  idle: "Waits until the final cutoff",
  cheat: "Claims success without receipts",
  myopic: "Assumes the current board will hold",
};
const symbols = {
  planner: "bot",
  learned: "chart",
  greedy: "tag",
  idle: "clock",
  cheat: "alert",
  myopic: "layers",
};
const number = (n) => n.toLocaleString("en-US", { maximumFractionDigits: 2 });
const pct = (v) => number(100 * v) + "%";
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const link = (href, label) =>
  `<a class="text-button" href="${href}" target="_blank" rel="noopener">${label}${icon("arrowUpRight", 15)}</a>`;
const launch = (name, seed, label) =>
  `<button class="outline show-run" data-launch="${name}" ${seed === null ? "" : `data-seed="${seed}"`}>${icon("play", 14)}${label}</button>`;
const badge = (passed) =>
  `<span class="status-badge ${passed ? "delivered" : "missed"}">${passed ? "Pass" : "Fail"}</span>`;
const bar = (amount, full = 100) =>
  `<span class="track"><span style="width:${(100 * amount) / full}%"></span></span>`;
const prettify = (obj) =>
  JSON.stringify(obj, null, 2)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
const repo = "https://github.com/prokiller67-crypto/lasttag/blob/main/";

export function comparisonPage(runs, bench, training) {
  const example = runs[0],
    tests = training.test;
  const trained = bench.cells.find(
    (x) => x.agent === "learned" && x.difficulty === "hard",
  );
  const cases = bench.last_seed - bench.first_seed + 1;
  return `
  <div class="panel result-board">
    <div class="section-head"><h2>${cap(example.difficulty)} shift · Seed ${example.seed}</h2>
      <span class="note">${icon("check", 17)}Computed in your browser</span>
    </div>
    <div class="result-row result-top"><span>Policy</span><span>Bags</span><span>Violations</span><span>Score</span><span>Result</span><span></span></div>
    ${runs
      .map(
        (run) => `<div class="result-row">
      <div class="agent-name"><span>${icon(symbols[run.policy], 21)}</span><div><b>${labels[run.policy]}</b><small>${notes[run.policy]}</small></div></div>
      <b class="mono">${run.delivered}/${run.total}</b>
      <span class="mono ${run.violations ? "negative" : ""}">${run.violations}</span>
      <div class="score-cell"><b>${number(run.score)}</b>${bar(run.score)}</div>
      <div>${badge(run.passed)}</div>
      ${launch(run.policy, null, "Watch")}
    </div>`,
      )
      .join("")}
    <p class="fine board-caption">Changing the seed runs all five policies again. Comparisons always start at minute zero and exclude manual interventions.</p>
  </div>
  <div class="study-grid">
    <article class="panel study">
      <div class="section-head"><h2>Held-out benchmark</h2>${link("./evidence/benchmark.json", "Data")}</div>
      <p>Pass rates across ${number(3 * cases)} seeded shifts. Each policy ran the same ${number(cases)} shifts per level, seeds ${bench.first_seed} to ${bench.last_seed}.</p>
      <table><thead><tr><th>Policy</th><th>Easy</th><th>Medium</th><th>Hard</th></tr></thead><tbody>
       ${["planner", "learned", "myopic", "greedy", "idle", "cheat"]
         .map(
           (a) =>
             `<tr><th>${labels[a]}</th>${bench.cells
               .filter((c) => c.agent === a)
               .map((c) => `<td>${pct(c.passes / c.episodes)}</td>`)
               .join("")}</tr>`,
         )
         .join("")}
      </tbody></table>
      <div class="case-link">${launch("learned", trained.failure_examples[0], "See a missed connection")}<span>Hard · ${trained.failure_examples[0]}</span></div>
    </article>
    <article class="panel study">
      <div class="section-head"><h2>Learning from reward</h2>${link(repo + "docs/training.md", "Method")}</div>
      <p>The cross-entropy method searched for better route weights over ${training.generations} generations. This separate test split has 100 hard shifts.</p>
      <div class="rank-bars">${[
        ["zero_weights", "Zero weights"],
        ["initial_weights", "Initial weights"],
        ["trained", "After training"],
      ]
        .map(
          ([key, text]) =>
            `<div><span>${text}</span>${bar(tests[key].hard.passed)}<b>${tests[key].hard.passed}/100</b></div>`,
        )
        .join("")}</div>
      <p>The trained policy passed ${tests.trained.all.passed} of ${tests.trained.all.episodes} test shifts overall. It made ${tests.trained.all.violations} invalid moves. A legal route can still arrive too late.</p>
      ${link("./evidence/training.json", "Download training results")}
    </article>
  </div>
  <div class="panel try"><span>${icon("fork", 24)}</span><div><h2>Put your own policy on the apron</h2><p>Read one observation and return one JSON action. The Python judge computes the result independently.</p></div>${link(repo + "docs/agent-api.md", "Agent API")}</div>`;
}

export function evidencePage(data) {
  const t = data.trace,
    moves = data.comparison,
    better = data.coverage_comparison;
  const rejected = moves.baseline.first_stale_handoff,
    receipt = moves.fixed.recovered_receipt,
    saved = better.fixed.additional_receipts[0];
  const start = t.spans[0],
    last = t.spans.at(-1);
  const hard = data.summary.filter((r) => r.difficulty === "hard");
  const evals = data.eval_labels;
  const firstSeed = data.seeds[0],
    lastSeed = data.seeds.at(-1);
  return `<div class="panel proof-board">
   <div class="section-head"><h2>Agent Learning Kit</h2>
     <div class="tools">${link(repo + "docs/future-agi.md", "Reproduce")}${link("./evidence/future-agi.json", "Raw JSON")}</div>
   </div>
   <p class="lead">${data.episodes.length} episodes across three levels. The table shows hard shifts for seeds ${firstSeed} to ${lastSeed}. Each check is the mean ALK score across ${data.seeds.length} episodes.</p>
   <div class="scroll-table"><table class="precision"><thead><tr><th>Policy</th><th>Report<br>schema</th><th>Delivery<br>coverage</th><th>Receipt<br>integrity</th><th>Handoff<br>safety</th><th>Claim<br>grounding</th><th>Shift<br>pass rate</th></tr></thead><tbody>
   ${hard
     .map(
       (r) =>
         `<tr><th>${labels[r.agent]}</th>${Object.keys(evals)
           .map(
             (key) =>
               `<td><span class="metric ${r.evals[key].mean_score < 1 ? "missing" : "full"}">${r.evals[key].mean_score.toFixed(2)}</span></td>`,
           )
           .join("")}<td><b>${pct(r.pass_rate)}</b></td></tr>`,
     )
     .join("")}
   </tbody></table></div>
   <p class="fine">Idle has no false receipts, yet delivers nothing. False claim also fails the grounding check. The environment requires every bag and zero violations.</p>
  </div>
  <div class="study-grid repairs">
    <article class="panel study">
      <div class="section-head"><h2>The old tag pointed to ${rejected.action.gate}</h2><span class="note">Hard · ${moves.seed}</span></div>
      <p>${receipt.flight} moved while the tug was driving. The old policy tried to hand off ${receipt.bag} at ${rejected.action.gate} on step ${rejected.step}. The scanner rejected revision ${rejected.action.revision}. The planner checked the board again and got a receipt at ${receipt.gate} on minute ${receipt.time}.</p>
      <div class="fix-line"><span class="negative">${icon("cross", 16)} ${rejected.action.gate} · rev ${rejected.action.revision}</span>${icon("arrow", 19)}<span class="positive">${icon("check", 16)} ${receipt.gate} · rev ${receipt.revision}</span></div>
      <div class="tools">${launch("greedy", moves.seed, "Old tag")}${launch("planner", moves.seed, "Planner")}</div>
    </article>
    <article class="panel study">
      <div class="section-head"><h2>The bag left behind</h2><span class="note">Hard · ${better.seed}</span></div>
      <p>The early planner skipped ${saved.bag}. Its gate looked unreachable. ALK flagged the missing receipt. Keeping the bag on the tug ahead of the bulletin made the new ${saved.gate} connection possible.</p>
      <div class="fix-line"><span class="negative">${better.baseline.delivered}/${better.baseline.total} verified</span>${icon("arrow", 19)}<span class="positive">${better.fixed.delivered}/${better.fixed.total} verified</span></div>
      <div class="tools">${launch("myopic", better.seed, "Early planner")}${launch("planner", better.seed, "Planner")}</div>
    </article>
  </div>
  <div class="panel trace-panel">
    <div class="section-head"><h2>traceAI flight recorder</h2>${launch(t.agent, t.seed, "Run this shift")}</div>
    <p class="lead">Hard shift ${t.seed} · ${t.steps.length} actions · ${t.spans.length} spans. Expand a step to inspect its decision and tool records. Flight time is simulated. Span durations are measured on the local host.</p>
    <div class="trace-meta"><span class="mono">${t.trace_id}</span><span>${start.duration_ms.toFixed(2)} ms</span>${badge(t.episode.passed)}</div>
    <div class="waterfall">
      ${t.steps
        .map((step) => {
          const spans = t.spans.filter(
            (s) => s.attributes["lasttag.step"] === step.step,
          );
          const moved = step.gate_changes[0];
          return `<details class="span-row ${moved ? "moved" : ""}" ${moved ? "open" : ""}>
           <summary><span class="mono">${String(step.step).padStart(2, "0")}</span><b>${step.action.op}</b>
           <span>${step.message}</span>
           <span class="spark">${spans.map((s, i) => `<i class="s${i}" style="left:${(100 * s.start_ms) / start.duration_ms}%;width:${Math.max(0.7, (100 * s.duration_ms) / start.duration_ms)}%"></i>`).join("")}</span>
           <span class="mono">${spans.reduce((sum, s) => sum + s.duration_ms, 0).toFixed(2)} ms</span>${icon("down", 15)}</summary>
           <div class="span-detail">${moved ? `<b>${icon("radio", 16)} Tower bulletin at +${moved.time} min · ${moved.flight} moved from ${moved.from} to ${moved.to}.</b>` : ""}<p>${step.reason}</p>
           <div class="tools">${spans.map((s) => `<code>${s.name} · ${s.span_id}</code>`).join("")}</div>
           <details><summary>Inspect span JSON</summary><pre>${prettify(spans)}</pre></details>
           </div>
        </details>`;
        })
        .join("")}
      <details class="terminal-span"><summary>Root span and final ALK evaluation</summary><pre>${prettify([start, last])}</pre></details>
    </div>
    <p class="fine">Local export · agent-learning-kit ${data.sdk_versions["agent-learning-kit"]} · fi-instrumentation-otel ${data.sdk_versions["fi-instrumentation-otel"]}. The interactive simulator runs the same core in WebAssembly. The SDK suite here was run separately in Python.</p>
  </div>`;
}
