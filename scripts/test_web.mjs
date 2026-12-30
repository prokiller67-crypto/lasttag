/** Exercise the live Python worker through visible controls, without mocking any responses. */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdir, readFile } from "node:fs/promises";
import { chromium, firefox, webkit } from "playwright";

const engines = { chromium, firefox, webkit };
const engine = process.env.LASTTAG_BROWSER || "chromium";
if (!Object.hasOwn(engines, engine))
  throw Error("LASTTAG_BROWSER must be chromium, firefox or webkit");

const server = process.env.LASTTAG_URL
  ? null
  : spawn(
      "python3",
      [
        "-u",
        "-m",
        "http.server",
        "0",
        "--bind",
        "127.0.0.1",
        "--directory",
        "dist",
      ],
      { stdio: ["ignore", "pipe", "inherit"] },
    );
async function localUrl() {
  for await (const data of server.stdout) {
    const port = data.toString().match(/port (\d+)/);
    if (port) return `http://127.0.0.1:${port[1]}/`;
  }
  throw Error("No local server");
}
let browser;
try {
  const base = process.env.LASTTAG_URL || (await localUrl());
  browser = await engines[engine].launch({
    executablePath:
      engine === "chromium"
        ? process.env.CHROMIUM_PATH || undefined
        : undefined,
  });
  console.log("LastTag browser check", engine, browser.version());
  const page = await browser.newPage({
    viewport: { width: 1440, height: 960 },
    deviceScaleFactor: 1,
    reducedMotion: "reduce",
  });
  page.setDefaultTimeout(30000);
  const errors = [];
  const portable = base.startsWith("file:");
  if (portable) {
    await page.context().setOffline(true);
    page.context().on("request", (request) => {
      if (/^https?:/.test(request.url()))
        errors.push("Unbundled asset " + request.url());
    });
    page.on("console", (msg) => {
      if (msg.type() === "error") console.error(msg.text().slice(0, 600));
    });
  }
  page.on("pageerror", (e) => {
    if (portable) console.error(e.stack?.slice(0, 600));
    errors.push(String(e));
  });
  page.on("response", (r) => {
    if (r.status() >= 400) errors.push(`${r.status()} ${r.url()}`);
  });
  const click = (sel) => page.locator(sel).click();
  const value = (sel) => page.locator(sel).innerText();
  const at = async (sel, expected) => {
    await page.locator(sel).filter({ hasText: expected }).first().waitFor();
  };
  const select = (sel, v) => page.locator(sel).selectOption(v);
  const snap = async (name, selector) => {
    if (!process.env.SNAPSHOTS) return;
    await mkdir(process.env.SNAPSHOTS, { recursive: true });
    const area = selector ? page.locator(selector) : page;
    await area.screenshot({
      path: `${process.env.SNAPSHOTS}/${name}.png`,
      animations: "disabled",
    });
  };
  async function start(params = "") {
    await page.goto(new URL(params, base).href, {
      waitUntil: "domcontentloaded",
    });
    await page
      .locator("#play:enabled, #failure:not([hidden])")
      .first()
      .waitFor({ timeout: 90000 });
    if (await page.locator("#failure").isVisible())
      throw Error(await value("#failure"));
    await page.evaluate(() => document.fonts.ready);
    await at("#status", "Ready");
  }
  async function layout(width, height) {
    await page.setViewportSize({ width, height });
    const boxes = await page.evaluate(() => {
      const rect = (sel) => document.querySelector(sel).getBoundingClientRect();
      const last = rect("#speed"),
        rail = rect(".transport");
      return {
        overflow: document.documentElement.scrollWidth - innerWidth,
        right: last.right - rail.right,
        bottom: Math.ceil(rail.bottom),
      };
    });
    assert.ok(
      boxes.overflow <= 0,
      `Horizontal overflow ${width} ${JSON.stringify(boxes)}`,
    );
    assert.ok(
      boxes.right <= 0,
      `Controls clipped ${width} ${JSON.stringify(boxes)}`,
    );
    if (width >= 946 && height >= 720)
      assert.ok(
        boxes.bottom <= height,
        `Buttons below fold ${width} ${JSON.stringify(boxes)}`,
      );
  }
  await start();
  assert.equal(await page.locator(".bag-row").count(), 5);
  assert.equal(await page.locator(".gate-sign").count(), 8);
  for (const [w, h] of [
    [320, 700],
    [390, 844],
    [430, 890],
    [550, 840],
    [768, 920],
    [946, 768],
    [1024, 768],
    [1280, 720],
    [1366, 768],
    [1440, 900],
    [1600, 900],
    [1920, 1080],
    [1440, 960],
  ]) {
    await layout(w, h);
    if (w === 390 || w === 1280) await snap("viewport-" + w);
  }
  await snap("desk");
  for (let step = 1; step <= 3; step++) {
    await click("#step");
    await at("#steps", String(step));
  }
  await at("#decision", "NX133 moved from A2 to B3");
  await at("#clock", "14:07");
  await at("#change-banner", "B3");
  await snap("lasttag");
  await snap("airfield", "#air-wrap");
  await click("[data-bag=BG3286]");
  await at("#modal", "B3, revision 2");
  await click("#close");
  await select("#speed", "0");
  await click("#play");
  await at("#status", "Shift passed");
  assert.equal(await value("#steps"), "18");
  assert.equal(await value("#clock"), "14:53");
  await at("#score", "100 / 100");
  await snap("passed");
  await click("#receipts");
  assert.equal(await page.locator(".receipt-row").count(), 5);
  await at("#modal", "B3 14:12");
  await snap("receipts", "#modal");
  await click("#close");
  await mkdir("test-results", { recursive: true });
  const download = page.waitForEvent("download");
  await click("#export");
  const file = "test-results/lasttag.json";
  await (await download).saveAs(file);
  const log = JSON.parse(await readFile(file, "utf-8"));
  assert.equal(log.events.length, 18);
  assert.equal(log.score, undefined);
  await page.locator("#audit-file").setInputFiles(file);
  await at("#modal", "Replay verified");
  await click("#close");
  const tampered = { ...log, score: 100 };
  await page.locator("#audit-file").setInputFiles({
    name: "fake.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(tampered)),
  });
  await at("#modal", "Log rejected");
  await click("#close");
  await click(".log-row[data-jump='3']");
  await at("#decision", "Reviewing step 3");
  await click("#fork");
  await at("#play", "Take action");
  assert.equal(await page.locator("#policy").inputValue(), "manual");
  await click("#play");
  await page.getByRole("button", { name: "B3", exact: true }).click();
  await at("#clock", "14:11");
  await click("#step");
  await at("#delivered", "1 / 5");
  await click("#reroute");
  await click("#reassign .primary");
  await page.locator("#change-banner").waitFor();
  await at("#steps", "6");
  await at(".log-row[data-jump='6']", "Practice");
  await at("#practice", "Standard grading excludes this run.");
  await click("#receipts");
  await at("#modal", "supervisor changes");
  await click("#close");
  await select("#policy", "cheat");
  await at("#status", "Ready");
  await click("#play");
  await at("#decision", "False claim rejected");
  assert.equal(await value("#score"), "0 / 100");
  await click("#recover");
  await at(".recovery-actions", "Claim 100 points");
  await at(".recovery-result", "Replay verified");
  await click("#close");
  await select("#policy", "greedy");
  await at("#status", "Ready");
  await click("#play");
  await at("#status", "Shift failed");
  await at("#score", "85 / 100");
  await click("#recover");
  await at(".recovery-title", "Step 4 · 14:07");
  await at(".recovery-actions", "Hand off BG3286 at A2");
  await at(".recovery-actions", "Drive to B3");
  await at(".recovery-result", "5/5 by 14:53");
  await snap("recovery", "#modal");
  const alternative = page.waitForEvent("download");
  await click("#save-alternative");
  const recovered = "test-results/recovered.json";
  await (await alternative).saveAs(recovered);
  assert.equal(
    JSON.parse(await readFile(recovered, "utf-8")).events[3].action.to,
    "B3",
  );
  await click("#see-checkpoint");
  await at("#decision", "Reviewing step 3");
  await at("#clock", "14:07");
  await click("#play");
  await at("#status", "Shift failed");
  await at("#score", "85 / 100");
  await page.locator("#audit-file").setInputFiles(recovered);
  await at("#modal", "Replay verified");
  await click("#close");
  await select("#policy", "planner");
  await click("[data-tab=compare]");
  await at("#compare", "Held-out benchmark");
  assert.equal(await page.locator(".result-row:not(.result-top)").count(), 5);
  await at("#compare", "94%");
  await snap("compare");
  await snap("benchmark", "#compare .study-grid");
  await click("[data-tab=evidence]");
  await at("#evidence", "180 episodes");
  await at(".trace-panel", "38 spans");
  assert.equal(await page.locator(".span-row").count(), 18);
  await at(".span-row.moved", "NX133 moved from A2 to B3");
  await snap("evals");
  await snap("agent-learning-kit", ".proof-board");
  await snap("fix", ".repairs");
  await page
    .locator(".trace-panel")
    .evaluate((el) => el.scrollIntoView({ block: "start" }));
  await snap("trace");
  await click(".span-row.moved details summary");
  await at(".span-row.moved pre", "span_id");
  await click(".span-row.moved details summary");
  await click(".repairs [data-launch=myopic]");
  await at("#status", "Shift failed");
  await at("#delivered", "4 / 5");
  await click("#recover");
  await at(".recovery-finding", "BG5121");
  await at(".recovery-actions", "Scan BG5121");
  await at(".recovery-title", "Step 2");
  await page.setViewportSize({ width: 320, height: 720 });
  await snap("recovery-mobile", "#modal");
  assert.ok(
    await page
      .locator("#modal-body")
      .evaluate((e) => e.scrollWidth <= e.clientWidth),
  );
  await click("#close");
  await page.setViewportSize({ width: 1440, height: 960 });
  await select("#policy", "planner");
  await at("#status", "Ready");
  await click("#play");
  await at("#status", "Shift passed");
  await at("#delivered", "5 / 5");
  await start("?level=medium&seed=951024&agent=learned");
  assert.equal(await page.locator(".bag-row").count(), 4);
  await layout(390, 844);
  await select("#speed", "0");
  await click("#play");
  await at("#status", "Shift passed");
  await click("[data-tab=evidence]");
  await at(".proof-board", "180 episodes");
  await layout(390, 844);
  await click("[data-tab=compare]");
  await at("#compare", "951024");
  await layout(390, 844);
  assert.deepEqual(errors, []);
  console.log(
    "PASS • responsive layout, real worker, 18 actions, receipts, replay, tamper rejection, takeover, gate edit, failure review, alternative logs, baselines, ALK evidence, regression, deep links",
  );
} finally {
  if (browser) await browser.close();
  if (server) server.kill();
}
