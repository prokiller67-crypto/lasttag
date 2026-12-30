/* The simulation runs on a separate thread. No decisions are scripted in JS. */
import { loadPyodide } from "./vendor/pyodide.mjs";

async function boot() {
  const [py, modules] = await Promise.all([
    loadPyodide({ indexURL: new URL("./vendor/", import.meta.url).href }),
    fetch("./python.json").then((res) => {
      if (!res.ok) throw Error("Python source is unavailable");
      return res.json();
    }),
  ]);
  py.FS.mkdirTree("/app/lasttag");
  for (const [file, body] of Object.entries(modules)) {
    py.FS.writeFile("/app/lasttag/" + file + ".py", body, { encoding: "utf8" });
  }
  py.runPython(
    "import sys\nsys.path.insert(0, '/app')\nfrom lasttag.runtime import Bridge\nbridge=Bridge()",
  );
  return py.globals.get("bridge");
}
const ready = boot();
ready
  .then(() => postMessage({ ready: true }))
  .catch((error) => postMessage({ failure: String(error) }));
self.onmessage = async ({ data: { id, request } }) => {
  try {
    const bridge = await ready;
    postMessage({
      id,
      value: JSON.parse(bridge.call(JSON.stringify(request))),
    });
  } catch (error) {
    postMessage({ id, error: String(error).trim().split("\n").at(-1) });
  }
};
