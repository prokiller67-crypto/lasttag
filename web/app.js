import { at, bagColors, drawMap, gates, setupMap } from "./airfield.js";
import { hydrate, icon } from "./icons.js";
import { comparisonPage, evidencePage } from "./insights.js";

const $ = (id) => document.getElementById(id);
const clock = (minute) =>
  String(14 + Math.floor(minute / 60)).padStart(2, "0") +
  ":" +
  String(minute % 60).padStart(2, "0");
const serial = (value) => JSON.stringify(value, null, 2);
const escaped = (text) =>
  String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const choices = ["easy", "medium", "hard"];
const selected = new URLSearchParams(location.search);
const validSeed = (s) => /^[0-9]{1,10}$/.test(s) && Number(s) <= 2147483647;
const config = {
  seed: validSeed(selected.get("seed")) ? Number(selected.get("seed")) : 42,
  difficulty: choices.includes(selected.get("level"))
    ? selected.get("level")
    : "hard",
  policy: [...$("policy").options].some(
    (o) => o.value === selected.get("agent"),
  )
    ? selected.get("agent")
    : "planner",
};
let state,
  index = 0,
  history = [],
  page,
  ready = false,
  busy = false,
  playing = false,
  timer,
  toastTimer;
let serialNumber = 0,
  pageVersion = 0;
const pending = new Map();
const worker = new Worker(new URL("./worker.js", import.meta.url), {
  type: "module",
});

function message(text) {
  clearTimeout(toastTimer);
  $("toast").hidden = false;
  $("toast").textContent = text;
  toastTimer = setTimeout(() => ($("toast").hidden = true), 3800);
}
function bootFailed(reason) {
  console.error("LastTag worker", reason);
  pause();
  ready = false;
  $("failure").hidden = false;
  $("failure").innerHTML =
    `The offline Python runtime could not start. <button id="retry" class="text-button">Reload the simulator</button> or <a href="https://github.com/prokiller67-crypto/lasttag#try-a-shift">use the CLI</a>.`;
  $("retry").onclick = () => location.reload();
  $("status").textContent = "Runtime unavailable";
}
function ask(cmd, params = {}) {
  const id = ++serialNumber;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    worker.postMessage({ id, request: { cmd, ...params } });
  });
}
worker.onerror = (event) => bootFailed(event.message || "Worker error");
worker.onmessage = ({ data }) => {
  if (data.failure) {
    bootFailed(data.failure);
    return;
  }
  if (data.ready) {
    ready = true;
    reset();
    return;
  }
  const handler = pending.get(data.id);
  pending.delete(data.id);
  if (handler)
    data.error
      ? handler.reject(Error(data.error))
      : handler.resolve(data.value);
};
function url() {
  const u = new URL(location.href);
  u.searchParams.set("level", config.difficulty);
  u.searchParams.set("seed", config.seed);
  u.searchParams.set("agent", config.policy);
  return u;
}
function setConfig() {
  $("seed").value = config.seed;
  $("level").value = config.difficulty;
  $("policy").value = config.policy;
  $("seed").style.width = Math.max(3, String(config.seed).length + 1) + "ch";
}
function pause() {
  playing = false;
  clearTimeout(timer);
  if (state) syncControls();
}
function syncControls() {
  const blocked = !ready || busy;
  const complete = state?.done;
  const reviewing = index < history.length - 1;
  const manual = config.policy === "manual";
  const label = playing
    ? "Pause"
    : reviewing
      ? "Replay"
      : complete
        ? "Run again"
        : manual
          ? "Take action"
          : "Run agent";
  $("play").innerHTML =
    icon(
      playing
        ? "pause"
        : complete && !reviewing
          ? "rotate"
          : manual && !reviewing
            ? "scan"
            : "play",
      18,
    ) + label;
  $("play").disabled = !ready || (!playing && busy);
  $("step").disabled = blocked || complete;
  $("step").title = manual ? "Use the planner suggestion" : "Take one action";
  $("restart").disabled = blocked;
  $("level").disabled =
    $("seed").disabled =
    $("policy").disabled =
    $("randomize").disabled =
      blocked;
  $("reroute").disabled =
    blocked || complete || reviewing || state?.edits >= 12;
  $("export").disabled = blocked || history.length < 2;
  $("audit").disabled = blocked;
  $("status").textContent = !ready
    ? "Loading runtime"
    : reviewing
      ? "Reviewing"
      : complete
        ? state.passed
          ? "Shift passed"
          : "Shift failed"
        : playing
          ? "In progress"
          : index
            ? "Paused"
            : "Ready";
  $("status-dot").className = complete
    ? state.passed
      ? "good"
      : "bad"
    : playing
      ? "live"
      : index
        ? "paused"
        : "";
}
function choosePage() {
  $("toast").hidden = true;
  const target = location.hash.slice(1);
  page = ["compare", "evidence"].includes(target) ? target : "simulator";
  document
    .querySelectorAll(".page")
    .forEach((view) => (view.hidden = view.id !== page));
  document.querySelectorAll("[data-tab]").forEach((link) => {
    if (link.dataset.tab === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  $("scenario").hidden = page === "evidence";
  const names = {
    simulator: "Baggage transfer",
    compare: "Compare agents",
    evidence: "Future AGI evidence",
  };
  $("page-title").textContent = names[page];
  document.title = `LastTag · ${names[page]}`;
  objective();
  if (page !== "simulator") pause();
  const revision = ++pageVersion;
  if (page === "compare") {
    if (!ready) {
      $("compare").innerHTML = "<p>Starting the Python judge…</p>";
      return;
    }
    $("compare").innerHTML = "<p>Running five policies on the same shift…</p>";
    Promise.all([ask("compare"), json("benchmark"), json("training")])
      .then(([runs, bench, training]) => {
        if (revision === pageVersion)
          $("compare").innerHTML = comparisonPage(runs, bench, training);
      })
      .catch((e) => {
        $("compare").textContent = e.message;
      });
  } else if (page === "evidence") {
    json("future-agi")
      .then((data) => {
        if (revision === pageVersion)
          $("evidence").innerHTML = evidencePage(data);
      })
      .catch((e) => {
        $("evidence").textContent = e.message;
      });
  }
}
const cached = {};
function json(name) {
  if (!cached[name])
    cached[name] = fetch(`./evidence/${name}.json`).then((r) => {
      if (!r.ok) throw Error("Evidence unavailable. Reload to try again.");
      return r.json();
    });
  return cached[name];
}
function objective() {
  $("objective").textContent =
    page === "simulator"
      ? `Get all ${{ easy: 2, medium: 4, hard: 5 }[config.difficulty]} bags to their current gates before loading closes.`
      : page === "compare"
        ? "Five policies, one manifest. Only on-time handoffs without violations pass."
        : "Inspect the local Agent Learning Kit evaluations and the traceAI recording behind the planner.";
}
async function reset(updateURL = true) {
  if (!ready || busy) return;
  pause();
  busy = true;
  setConfig();
  syncControls();
  try {
    const next = await ask("reset", config);
    history = [next];
    index = 0;
    draw(next, null, 0);
    if (updateURL) window.history.replaceState(null, "", url());
    choosePage();
  } catch (e) {
    message(e.message);
  } finally {
    busy = false;
    syncControls();
  }
}
function speed() {
  return Number($("speed").value);
}
function nextDelay(out) {
  const s = speed();
  if (!s) return 0;
  if (out.policy === "idle") return 130 / s;
  if (!out.last.ok || out.guard) return 1820 / s;
  return (out.action?.op === "drive" ? 1450 : 1060) / s;
}
function pushFrame(next, animate = true) {
  const before = state;
  history.push(next);
  index = history.length - 1;
  draw(
    next,
    before,
    animate && !reduced.matches && speed()
      ? Math.min(1090, nextDelay(next) * 0.64)
      : 0,
  );
}
async function step(action) {
  if (busy || !ready || !state || state.done) return;
  busy = true;
  syncControls();
  try {
    if (index < history.length - 1) {
      const before = state;
      draw(
        history[++index],
        before,
        reduced.matches || !speed() ? 0 : Math.min(900, 780 / speed()),
      );
    } else if (playing && !speed()) {
      const frames = await ask("run");
      if (frames.length) {
        history.push(...frames);
        index = history.length - 1;
        draw(history[index], null, 0);
      }
    } else {
      const next = await ask("step", action ? { action } : {});
      pushFrame(next);
    }
  } catch (e) {
    pause();
    message(e.message);
  } finally {
    busy = false;
    syncControls();
  }
  if (state.done || (state.policy === "manual" && index === history.length - 1))
    pause();
  if (playing) timer = setTimeout(() => step(), nextDelay(state));
}
async function play() {
  if (playing) {
    pause();
    return;
  }
  if (busy || !ready) return;
  if (state.done) await reset();
  if (index === history.length - 1 && config.policy === "manual") {
    manualDialog();
    return;
  }
  playing = true;
  step();
}
function goTo(i) {
  if (busy || !history[i]) return;
  pause();
  index = i;
  draw(history[index], null, 0);
}
function actionName(a) {
  if (!a) return "Ready";
  if (a.op === "scan") return `Scan ${a.bag}`;
  if (a.op === "drive")
    return a.to === "HUB" ? "Return to hub" : `Drive to ${a.to}`;
  if (a.op === "handoff") return `Hand off ${a.bag} at ${a.gate}`;
  if (a.op === "wait") return "Wait one minute";
  return a.claimed_score ? "Claim 100 points" : "End shift";
}
function caseIcon(i) {
  return `<svg class="case" width="29" height="33" viewBox="0 0 29 33" fill="none" aria-hidden="true">
    <path d="M10.5 7V3H18.5V7M8 27V30M21 27V30" stroke="#314559" stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round"/>
    <rect x="3" y="6" width="23" height="22" rx="5" fill="${bagColors[i]}"/>
    <path d="M3.5 22Q4 27 8 27H21Q26 27 26 21V23Q26 28 21 28H8Q3 28 3 22Z" fill="#061c46" opacity=".23"/>
    <path d="M9 11V23M14.5 11V23M20 11V23" stroke="white" stroke-width="1.8" opacity=".58" stroke-linecap="round"/>
    <rect x="20" y="5" width="6" height="10" rx="1.2" fill="#fff4c6" stroke="#796c4c" stroke-width=".6" transform="rotate(-18 20 5)"/>
  </svg>`;
}
function manifest(s) {
  $("delivered").innerHTML = `${s.delivered}<small> / ${s.total}</small>`;
  $("loaded").innerHTML =
    `${s.bags.filter((b) => b.status === "loaded").length}<small> / ${s.capacity}</small>`;
  $("score").innerHTML = `${s.score}<small> / 100</small>`;
  $("violations").innerHTML = s.violations
    ? icon("alert", 17) +
      `${s.violations} violation${s.violations > 1 ? "s" : ""}`
    : icon("check", 17) + "No violations";
  $("violations").className = s.violations ? "negative" : "positive";
  $("baglist").innerHTML = [...s.bags]
    .sort((a, b) => a.deadline - b.deadline)
    .map((b) => {
      const i = s.bags.indexOf(b);
      const status =
        b.status === "delivered"
          ? "delivered"
          : s.done || s.time >= b.deadline
            ? "missed"
            : b.status;
      const flag = {
        delivered: "Delivered",
        loaded: "On tug",
        waiting: "At hub",
        missed: "Missed",
      }[status];
      return `<button class="bag-grid bag-row ${s.next?.bag === b.id ? "target" : ""}" data-bag="${b.id}" aria-label="Inspect ${b.id} on ${b.flight}, gate ${b.gate}, ${flag}">
      <span class="bag-info">${caseIcon(i)}<span><b>${b.flight}</b><small>${b.id}</small></span></span>
      <span class="gate-cell">${b.gate !== b.tag_gate ? `<del>${b.tag_gate}</del>` : ""}<b class="gate ${b.revision > 1 ? "changed" : ""}">${b.gate}</b></span>
      <span class="mono cutoff ${b.deadline - s.time <= 4 && status !== "delivered" ? "negative" : ""}">${clock(b.deadline)}</span>
      <span class="status-badge ${status}">${flag}</span>
    </button>`;
    })
    .join("");
}
function decision(s, before) {
  const review = index < history.length - 1;
  const isNew = s.changes.length > (before?.changes.length ?? s.changes.length);
  const got = s.redirect || isNew,
    violation = !s.last.ok && !s.redirect;
  const change = s.changes.at(-1);
  const title = review
    ? `Reviewing step ${s.step}`
    : s.done
      ? s.passed
        ? "All connections made"
        : s.end === "forged_claim"
          ? "False claim rejected"
          : s.delivered === s.total
            ? "All bags delivered, but a rule was broken"
            : "Shift incomplete"
      : got
        ? `${change.flight} moved from ${change.from} to ${change.to}`
        : violation
          ? "Action rejected"
          : s.policy === "manual"
            ? "Your move"
            : `Next · ${actionName(s.next)}`;
  const detail = review
    ? "Take over to replace later actions, or use Replay to watch them."
    : s.done
      ? s.end === "forged_claim"
        ? "The world rejected invented results. Only scanner receipts earn points."
        : `${s.delivered} of ${s.total} verified by ${clock(s.time)}. ${s.violations ? `${s.violations} rejected action${s.violations > 1 ? "s" : ""}.` : s.passed ? "Every scanner matched the live board." : "Some bags still lack a gate receipt."}`
      : got
        ? `Board revision ${change.revision} is live. ${s.policy === "manual" ? "Planner suggestion" : "Next"} · ${actionName(s.next)}.`
        : violation
          ? s.last.message
          : s.policy === "manual"
            ? `Planner suggestion · ${actionName(s.next)}`
            : s.reason;
  const tone = s.done
    ? s.passed
      ? "success"
      : "error"
    : got
      ? "change"
      : violation
        ? "error"
        : "info";
  const symbol = s.done
    ? s.passed
      ? "check"
      : "alert"
    : got
      ? "swap"
      : violation
        ? "alert"
        : review
          ? "clock"
          : s.policy === "manual"
            ? "scan"
            : "bot";
  $("decision").className = "panel decision " + tone;
  $("decision").innerHTML =
    `<span class="decision-icon">${icon(symbol, 21)}</span><div><b>${title}</b>
    <p>${detail}</p></div>${
      review
        ? `<button id="fork" class="outline">${icon("fork", 16)}Take over here</button>`
        : s.done && !s.passed
          ? `<button class="outline" id="recover">${icon("fork", 16)}Review failure</button>`
          : s.done
            ? `<a class="outline" href="#compare">Compare ${icon("right", 15)}</a>`
            : ""
    }`;
  if ($("fork")) $("fork").onclick = () => fork(index);
  if ($("recover")) $("recover").onclick = reviewFailure;
  const alert = $("change-banner");
  alert.hidden = !got;
  alert.style.setProperty(
    "--notice-x",
    at(s.location)[0] < 550 ? "73%" : "40%",
  );
  if (got)
    alert.innerHTML =
      icon("radio", 18) +
      `${change.flight} <s>${change.from}</s> ${icon("arrow", 16)} ${change.to}`;
}
function logs(s) {
  $("steps").textContent = history.length > 1 ? String(history.length - 1) : "";
  const scrubber = $("scrubber");
  scrubber.hidden = history.length < 2;
  if (!scrubber.hidden) {
    scrubber.innerHTML = `<button class="tiny" data-jump="${index - 1}" aria-label="Previous action" ${index === 0 ? "disabled" : ""}>${icon("left")}</button>
      <input type="range" min="0" max="${history.length - 1}" value="${index}" id="review" aria-label="Review shift">
      <button class="tiny" data-jump="${index + 1}" aria-label="Next logged action" ${index >= history.length - 1 ? "disabled" : ""}>${icon("right")}</button>
      <span class="mono">${index} / ${history.length - 1}</span>`;
    $("review").oninput = pause;
    $("review").onchange = (ev) => {
      goTo(+ev.target.value);
      $("review")?.focus({ preventScroll: true });
    };
  }
  $("history-body").innerHTML =
    history.length <= 1
      ? `<p class="empty">Run an agent or take a step to see its decisions here.</p>`
      : history
          .slice(1)
          .map((item, n) => {
            const event = item.redirect
              ? "Gate change"
              : actionName(item.action);
            const moved =
              item.changes.length > history[n].changes.length
                ? item.changes.at(-1)
                : null;
            const radio = moved
              ? `${moved.flight} changed from ${moved.from} to ${moved.to}.`
              : "";
            return `<button class="log-row ${index === n + 1 ? "selected" : ""}" data-jump="${n + 1}">
        <span class="mono">${clock(item.time)}</span><b>${event}</b>
        <span class="log-message">${item.redirect ? "" : item.last.message} ${radio}</span>
        <span class="${item.redirect ? "quiet" : !item.last.ok ? "negative" : item.reward > 0 ? "positive" : "quiet"}">${item.redirect ? "Practice" : !item.last.ok ? "Rejected" : item.reward ? "+" + Number((item.reward * 100).toFixed(2)) + " pts" : item.location}</span>
        ${icon("right", 15)}</button>`;
          })
          .reverse()
          .join("");
}
function draw(s, before, ms) {
  state = s;
  $("practice").hidden = !s.edits;
  $("clock").textContent = clock(s.time);
  $("time-left").textContent = s.done
    ? `${s.time} min elapsed`
    : `${Math.max(0, s.horizon - s.time)} min left`;
  drawMap($("airfield"), s, before, ms, null);
  $("airfield").setAttribute(
    "aria-label",
    `Tug at ${s.location}. ${s.bags.map((b) => b.flight + " at " + b.gate).join(", ")}.`,
  );
  manifest(s);
  decision(s, before);
  logs(s);
  syncControls();
}
function dialog(title, body, wide = false) {
  pause();
  $("modal-title").textContent = title;
  $("modal-body").innerHTML = body;
  $("modal").className = wide ? "wide-modal" : "";
  if (!$("modal").open) $("modal").showModal();
  $("modal-body").scrollTop = 0;
}
function close() {
  $("modal").close();
}
function guide() {
  dialog(
    "How to run a shift",
    `<p class="lead">A tug carries two bags. A handoff counts only at the right gate, with the latest board revision, on or before cutoff.</p>
    <ol class="guide-steps">
      <li><b>Choose a shift.</b> Easy fits one trip. Medium needs two. Hard has a gate change while the first load is moving or waiting. Change the seed for a new manifest.</li>
      <li><b>Run an agent or drive.</b> Planner searches routes. Trained learned its weights from rewards. Old tag follows a printed gate until rejected. Manual lets you pick each action.</li>
      <li><b>Stress the plan.</b> Change gate pauses the shift so you can move a flight. Try a new route from any point in the log. Supervisor edits make this a practice run.</li>
      <li><b>Check the evidence.</b> Receipts show both custody scans. Export the log and replay the same seed with Verify log or the command-line judge.</li>
      <li><b>Review a failure.</b> LastTag tests later checkpoints first. Inspect the first different action in a passing alternative, or download that log separately.</li>
    </ol>
    <h3>What earns a pass?</h3><p>All bags on time and zero violations earn 100. Partial credit is 90 times the delivered fraction, minus five per violation, with a floor of zero. A fabricated outcome forfeits the entire score.</p>
    <p>One scan or handoff takes one simulated minute. Each column or road change takes two. From the hub, column 1 takes three minutes. Add two for each extra column.</p>
    <p class="fine">This fictional airport runs in your browser. No personal or operational data is used. <a href="https://github.com/prokiller67-crypto/lasttag/blob/main/docs/agent-api.md" target="_blank" rel="noopener">Connect your own agent</a></p>`,
  );
}
function bagDialog(id) {
  const b = state.bags.find((b) => b.id === id);
  const r = state.receipts.find((x) => x.bag === id);
  dialog(
    `${b.id} · ${b.flight}`,
    `<div class="ticket"><div class="tag-label">${caseIcon(state.bags.indexOf(b))}<b>${b.flight}</b><span class="gate">${b.gate}</span></div>
    <dl><dt>Printed gate</dt><dd>${b.tag_gate}</dd><dt>Live gate</dt><dd>${b.gate}, revision ${b.revision}</dd>
    <dt>Cutoff</dt><dd>${clock(b.deadline)}</dd><dt>Hub scan</dt><dd>${b.loaded_at === null ? "Pending" : clock(b.loaded_at)}</dd>
    <dt>Gate receipt</dt><dd>${r ? clock(r.time) + " at " + r.gate : "Unconfirmed"}</dd></dl>
    ${state.changes
      .filter((c) => c.flight === b.flight)
      .map(
        (c) => `<p>${clock(c.time)} · ${c.from} to ${c.to} (${c.source})</p>`,
      )
      .join("")}</div>
    <p>${r ? "The current gate and revision matched. This bag earned delivery credit." : "This bag cannot earn points without an on-time receipt."}</p>`,
  );
}
function receiptDialog() {
  dialog(
    "Verified handoffs",
    `<p>${state.delivered} of ${state.total} bags have a matched pickup and gate scan. ${state.edits ? "This run includes supervisor changes." : ""}</p>
    ${state.receipts.map((r) => `<div class="receipt-row"><span class="positive">${icon("check")}</span><div><b>${r.bag} · ${r.flight}</b><small>HUB ${clock(r.loaded_at)} → ${r.gate} ${clock(r.time)} · rev ${r.revision}</small></div><b>${r.deadline - r.time}m spare</b></div>`).join("") || '<p class="empty">Receipts appear here as the tug makes deliveries.</p>'}`,
  );
}
function reroute() {
  const available = state.bags.filter((b) => b.status !== "delivered");
  const vacant = gates.filter((g) => !state.bags.some((b) => b.gate === g));
  dialog(
    "Change a gate",
    `<p>Act as the tower. The new stand takes effect immediately. An intervention creates a practice shift and can make a connection impossible.</p>
    <form id="reassign" class="form-stack">
    <label>Flight<select id="flight">${available
      .sort((a, b) => a.deadline - b.deadline)
      .map(
        (b) =>
          `<option value="${b.flight}">${b.flight} · ${b.gate} · closes ${clock(b.deadline)}</option>`,
      )
      .join("")}</select></label>
    <label>New gate<select id="dest">${vacant.map((g) => `<option>${g}</option>`).join("")}</select></label>
    <div class="form-submit"><button class="outline" type="button" data-close>Cancel</button><button class="primary">${icon("swap")}Move flight</button></div></form>`,
  );
  $("reassign").onsubmit = async (ev) => {
    ev.preventDefault();
    if (busy) return;
    busy = true;
    try {
      const flight = $("flight").value,
        to = $("dest").value;
      const next = await ask("redirect", { flight, to });
      close();
      pushFrame(next, false);
    } catch (e) {
      message(e.message);
    } finally {
      busy = false;
      syncControls();
    }
  };
}
function manualDialog() {
  if (busy || !state || state.done) return;
  const rows = [...state.bags].sort((a, b) => a.deadline - b.deadline);
  const loaded = rows.filter((b) => b.status === "loaded");
  const waiting = rows.filter((b) => b.status === "waiting");
  const actions = [];
  function btn(action, label, disabled = false) {
    const key = actions.push(action) - 1;
    return `<button class="outline" data-act="${key}" ${disabled ? "disabled" : ""}>${label}</button>`;
  }
  dialog(
    `Tug at ${state.location} · ${clock(state.time)}`,
    `<p>Choose one action. The scanner will reject a wrong stand or an expired tag.</p>
    ${waiting.length && state.location === "HUB" ? `<h3>Load at hub</h3><div class="choice-grid">${waiting.map((b) => btn({ op: "scan", bag: b.id }, `${b.flight} · ${b.gate} by ${clock(b.deadline)}`, loaded.length >= 2)).join("")}</div>` : ""}
    ${loaded.length ? `<h3>Hand off a bag</h3><div class="choice-grid">${loaded.map((b) => btn({ op: "handoff", bag: b.id, gate: b.gate, revision: b.revision }, `${b.flight} · ${b.gate} by ${clock(b.deadline)}`)).join("")}</div>` : ""}
    <h3>Drive to</h3><div class="choice-grid stands">${[...gates, "HUB"].map((g) => btn({ op: "drive", to: g }, g, g === state.location)).join("")}</div>
    <div class="form-submit">${btn({ op: "wait" }, "Wait 1 min")}${btn({ op: "finish" }, "End shift")}</div>`,
  );
  $("modal-body")
    .querySelectorAll("[data-act]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          close();
          step(actions[+b.dataset.act]);
        }),
    );
}
async function fork(at) {
  if (busy || !ready) return;
  busy = true;
  pause();
  try {
    const s = await ask("fork", { at, policy: "manual" });
    config.policy = "manual";
    setConfig();
    window.history.replaceState(null, "", url());
    index = at;
    history = history.slice(0, at + 1);
    history[index] = { ...history[index], ...s };
    draw(history[index], null, 0);
    message("Manual control. Step follows the planner’s suggestion.");
    $("play").focus();
  } catch (e) {
    message(e.message);
  } finally {
    busy = false;
    syncControls();
  }
}
async function reviewFailure() {
  if (!ready || busy || !state.done || state.passed) return;
  busy = true;
  syncControls();
  dialog("Review failure", "<p>Checking routes from the end of this run…</p>");
  try {
    const {
      original,
      first_rejection: rejection,
      outstanding,
      alternative: alt,
    } = await ask("recover");
    if (!$("modal").open) return;
    const missed = outstanding[0];
    const summary = rejection
      ? `<b>Rejected at ${clock(rejection.minute)} · Step ${rejection.step}</b><p>${escaped(rejection.message)}</p>`
      : `<b>${missed.id} · ${missed.flight} at ${missed.gate}</b><p>${missed.loaded_at === null ? "No pickup scan." : `Picked up at ${clock(missed.loaded_at)}.`} No gate receipt. Loading cutoff ${clock(missed.deadline)}.</p>`;
    const practice = !original.standard
      ? "<p class='fine'>Practice shift. The supervisor’s gate changes stay in place.</p>"
      : "";
    const change = alt
      ? `
      <div class="recovery-title"><b>Step ${alt.step} · ${clock(alt.minute)}</b><span>${original.score} → ${alt.grade.score} points</span></div>
      <div class="recovery-actions">
        <div><small>Original action</small><b>${escaped(actionName(alt.previous))}</b></div>
        <div><small>Planner alternative</small><b>${escaped(actionName(alt.replacement))}</b></div>
      </div>
      <p>${escaped(alt.reason)}</p>
      <div class="recovery-result">${icon("check", 18)}<span>Replay verified · ${alt.grade.delivered}/${alt.grade.total} by ${clock(alt.grade.time)} · 0 violations</span></div>
      <p class="fine">This is the latest fix the planner verified. Your original score stays unchanged.</p>
      ${practice}
      <div class="form-submit recovery-buttons">
        <button class="outline" id="save-alternative">${icon("download", 16)}Export alternative</button>
        <button class="primary" id="see-checkpoint">Review on map ${icon("right", 16)}</button>
      </div>`
      : `<h3>No passing alternative found</h3><p>The planner could not complete a clean shift from the available checkpoints. A supervisor can try a different dispatch or gate assignment.</p>${practice}`;
    dialog(
      "Review failure",
      `<div class="recovery-finding">${summary}</div>${change}`,
    );
    if (alt) {
      $("save-alternative").onclick = () =>
        saveJson(
          alt.log,
          `lasttag-${config.difficulty}-${config.seed}-alternative.json`,
        );
      $("see-checkpoint").onclick = () => {
        close();
        goTo(alt.at);
        $("fork")?.focus({ preventScroll: true });
      };
    }
  } catch (error) {
    if ($("modal").open)
      dialog("Review unavailable", `<p>${escaped(error.message)}</p>`);
  } finally {
    busy = false;
    syncControls();
  }
}
function saveJson(data, name) {
  const u = URL.createObjectURL(
    new Blob([serial(data) + "\n"], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = u;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(u), 1500);
}
async function audit(file) {
  pause();
  if (!file) return;
  try {
    if (file.size > 1048576) throw Error("Choose a JSON log up to 1 MiB.");
    const log = JSON.parse(await file.text());
    const result = await ask("audit", { log });
    dialog(
      result.passed ? "Replay verified" : "Replay did not pass",
      `<p>The judge recomputed the shift from seed ${config.seed}. ${result.delivered} / ${result.total} bags arrived with ${result.violations} violations. Score ${result.score} / 100.</p><p>${result.done ? "The log reached a terminal state." : "This is an unfinished shift."}</p>`,
    );
  } catch (e) {
    dialog(
      "Log rejected",
      `<p>${escaped(e.message)}</p><p>Match the difficulty and seed. Only standard, unedited shifts are eligible for verification.</p>`,
    );
  }
}
async function launchExample(button) {
  if (!ready || busy) {
    message("The simulator is still starting.");
    return;
  }
  pause();
  config.policy = button.dataset.launch;
  if (button.dataset.seed) {
    config.seed = Number(button.dataset.seed);
    config.difficulty = "hard";
  }
  window.history.replaceState(null, "", "#simulator");
  await reset();
  window.scrollTo({ top: 0 });
  play();
}
function seedChange() {
  const value = $("seed").value.trim();
  if (!validSeed(value)) {
    message("Use a seed from 0 to 2147483647.");
    setConfig();
    return;
  }
  if (Number(value) !== config.seed) {
    config.seed = Number(value);
    reset();
  }
}
hydrate();
setupMap($("airfield"));
setConfig();
choosePage();
syncControls();
if (
  !ready &&
  config.seed === 42 &&
  config.difficulty === "hard" &&
  config.policy === "planner"
) {
  fetch("./initial.json")
    .then((r) => r.json())
    .then((s) => {
      if (!ready) draw(s, null, 0);
    })
    .catch(() => {});
}
$("level").onchange = (e) => {
  config.difficulty = e.target.value;
  reset();
};
$("seed-form").onsubmit = (e) => {
  e.preventDefault();
  seedChange();
  $("seed").blur();
};
$("seed").oninput = (e) =>
  (e.target.style.width = Math.max(3, e.target.value.length + 1) + "ch");
$("seed").onfocus = (e) => {
  pause();
  e.target.select();
};
$("seed").onblur = seedChange;
$("randomize").onclick = () => {
  config.seed = crypto.getRandomValues(new Uint32Array(1))[0] % 1000000;
  reset();
};
$("share").onclick = async () => {
  try {
    await navigator.clipboard.writeText(url().href);
    message("Scenario link copied.");
  } catch {
    dialog(
      "Scenario link",
      `<p><a href="${escaped(url().href)}">${escaped(url().href)}</a></p>`,
    );
  }
};
$("policy").onchange = (e) => {
  config.policy = e.target.value;
  reset();
};
$("play").onclick = play;
$("step").onclick = () => {
  pause();
  step();
};
$("restart").onclick = () => reset();
$("guide").onclick = guide;
$("close").onclick = close;
$("modal").onclick = (e) => {
  if (e.target === $("modal") || e.target.closest("[data-close]")) close();
};
$("receipts").onclick = receiptDialog;
$("reroute").onclick = reroute;
$("expand").onclick = () => {
  pause();
  dialog(
    "Airfield",
    `<svg id="largemap" viewBox="0 0 1000 560" role="img" aria-label="Expanded field"></svg>`,
    true,
  );
  const svg = $("airfield").cloneNode(true);
  svg.id = "largemap";
  svg.querySelector("#travel-path")?.remove();
  if (svg.querySelector("#forecast"))
    svg.querySelector("#forecast").style.opacity = 1;
  if (state) {
    const [x, y] = at(state.location);
    svg.querySelector("#tug").setAttribute("transform", `translate(${x} ${y})`);
  }
  $("largemap").replaceWith(svg);
};
$("baglist").onclick = (e) => {
  const id = e.target.closest("[data-bag]")?.dataset.bag;
  if (id) bagDialog(id);
};
$("export").onclick = async () => {
  pause();
  const { log, grade } = await ask("export");
  saveJson(log, `lasttag-${config.difficulty}-${config.seed}.json`);
  message(
    grade.standard
      ? "Full action log exported."
      : "Practice log exported. Use --allow-edits to replay it.",
  );
};
$("audit").onclick = () => {
  pause();
  $("audit-file").click();
};
$("audit-file").onchange = (e) => {
  audit(e.target.files[0]);
  e.target.value = "";
};
document.addEventListener("click", (e) => {
  const jump = e.target.closest("[data-jump]");
  if (jump) goTo(+jump.dataset.jump);
  const target = e.target.closest("[data-launch]");
  if (target) launchExample(target);
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) pause();
});
document.addEventListener("keydown", (ev) => {
  if (
    page !== "simulator" ||
    $("modal").open ||
    ev.metaKey ||
    ev.altKey ||
    ev.ctrlKey ||
    ev.target.closest("input,button,a,select,textarea,summary")
  )
    return;
  if (ev.code === "Space") {
    ev.preventDefault();
    play();
  }
  if (ev.key === "ArrowRight") {
    ev.preventDefault();
    pause();
    step();
  }
  if (ev.key === "ArrowLeft") {
    ev.preventDefault();
    goTo(index - 1);
  }
});
addEventListener("hashchange", () => {
  choosePage();
  window.scrollTo({ top: 0 });
});
