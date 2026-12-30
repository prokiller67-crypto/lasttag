/* Inlined by package_portable.py after the compressed file dictionary.
   Every executable module, Python file and recording comes from dist/. */
const local = {};
const code = (body) =>
  URL.createObjectURL(new Blob([body], { type: "text/javascript" }));
const content = (name) => fetch(local[name]).then((r) => r.text());
const rewrite = (text, key, value) => {
  if (!text.includes(key)) throw Error("Missing module reference: " + key);
  return text.replaceAll(key, () => value);
};

async function unpack([name, data], inWorker) {
  const type = {
    wasm: "application/wasm",
    mjs: "text/javascript",
    js: "text/javascript",
    html: "text/html;charset=utf-8",
    json: "application/json",
    zip: "application/zip",
  }[name.split(".").at(-1)];
  const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
  // Reading a Blob stream inside a data: worker can require a blob:null
  // request in WebKit. Start decompression directly from a memory buffer.
  const stream = new Response(bytes).body.pipeThrough(
    new DecompressionStream("gzip"),
  );
  const file = new Response(stream, {
    headers: { "Content-Type": type },
  });
  if (inWorker) {
    local[name] = name.endsWith(".mjs")
      ? "data:text/javascript;charset=utf-8," +
        encodeURIComponent(await file.text())
      : { bytes: await file.arrayBuffer(), type };
  } else {
    local[name] = URL.createObjectURL(await file.blob());
  }
}

async function start() {
  const runtime = {};
  for (const key of Object.keys(files)) {
    if (key === "python.json" || key.startsWith("vendor/")) {
      runtime[key] = files[key];
      delete files[key];
    }
  }
  await Promise.all(Object.entries(files).map((file) => unpack(file, false)));
  document.getElementById("credits").href = local["credits.html"];
  // File pages and their data: workers can have different opaque origins.
  // Keep binary files in the worker's memory and import only the two modules.
  const prefix = `
    const local = {};
    const files = await new Promise(resolve => {
      self.onmessage = ({data}) => resolve(data);
    });
    ${unpack.toString()}
    await Promise.all(Object.entries(files).map((file) => unpack(file, true)));
    const {default: createPyodideModule} = await import(local["vendor/pyodide.asm.mjs"]);
    const {loadPyodide} = await import(local["vendor/pyodide.mjs"]);
    self.fetch = async (resource) => {
      const name = new URL(resource, "file:///").pathname.slice(1);
      if (!Object.hasOwn(local, name)) throw Error("No bundled file " + name);
      const { bytes, type } = local[name];
      return new Response(bytes, {headers: {"Content-Type": type}});
    };
  `;
  let worker = await content("worker.js");
  worker = rewrite(
    worker,
    'import { loadPyodide } from "./vendor/pyodide.mjs";',
    "",
  );
  worker = rewrite(
    worker,
    'new URL("./vendor/", import.meta.url).href',
    '"file:///vendor/", createPyodideModule',
  );
  // Post the runtime as a message to keep the worker bootstrap URL small.
  const source = `try {${prefix}${worker}} catch(e) { postMessage({failure:String(e)}); }`;
  local["worker.js"] =
    "data:text/javascript;charset=utf-8," + encodeURIComponent(source);

  let insights = await content("insights.js");
  insights = rewrite(insights, "./icons.js", local["icons.js"]);
  for (const key of Object.keys(local)) {
    if (key.startsWith("evidence/"))
      insights = rewrite(insights, "./" + key, local[key]);
  }
  local["insights.js"] = code(insights);

  let app = await content("app.js");
  for (const key of [
    "airfield.js",
    "icons.js",
    "insights.js",
    "initial.json",
  ]) {
    app = rewrite(app, "./" + key, local[key]);
  }
  app = rewrite(
    app,
    'new URL("./worker.js", import.meta.url)',
    JSON.stringify(local["worker.js"]),
  );
  app = rewrite(
    app,
    "worker.onmessage =",
    "worker.postMessage(globalThis.lastTagRuntime);\nworker.onmessage =",
  );
  const data = Object.fromEntries(
    ["benchmark", "future-agi", "training"].map((key) => [
      key,
      local[`evidence/${key}.json`],
    ]),
  );
  app = rewrite(
    app,
    "fetch(`./evidence/${name}.json`)",
    `fetch(${JSON.stringify(data)}[name])`,
  );
  // Local files cannot reliably change the query string with History API.
  // Sharing a challenge must never copy the local path of this document.
  app = rewrite(app, 'window.history.replaceState(null, "", url())', "void 0");
  app = rewrite(
    app,
    "new URL(location.href)",
    'new URL(location.hash, "https://prokiller67-crypto.github.io/lasttag/")',
  );
  globalThis.lastTagRuntime = runtime;
  try {
    await import(code(app));
  } finally {
    delete globalThis.lastTagRuntime;
  }
}

start().catch((reason) => {
  console.error(reason);
  const failure = document.getElementById("failure");
  failure.textContent =
    "Open this file in an up-to-date desktop browser with WebAssembly enabled.";
  failure.hidden = false;
});
