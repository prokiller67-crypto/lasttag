"""Create a self-hosted site containing the same Python modules as the CLI."""
from __future__ import annotations

import json
from pathlib import Path
from shutil import copyfile, copytree

from lasttag.runtime import Session

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def build() -> None:
    modules = ROOT / "node_modules"
    runtime = modules / "pyodide"
    if not (runtime / "pyodide.asm.wasm").is_file():
        raise SystemExit("Install the web dependencies first with npm ci --ignore-scripts")
    copytree(ROOT / "web", DIST, dirs_exist_ok=True)
    (DIST / ".nojekyll").touch()
    (DIST / "vendor").mkdir(exist_ok=True)
    for name in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip"):
        copyfile(runtime / name, DIST / "vendor" / name)
    fonts = [("@fontsource-variable/figtree", "figtree-latin-wght-normal.woff2", "figtree"),
             ("@fontsource/ibm-plex-mono", "ibm-plex-mono-latin-500-normal.woff2", "plex")]
    for package, filename, name in fonts:
        copyfile(modules / package / "files" / filename, DIST / "vendor" / f"{name}.woff2")
        copyfile(modules / package / "LICENSE", DIST / "vendor" / f"{name}-OFL.txt")
    source = {file: (ROOT / "lasttag" / (file + ".py")).read_text(encoding="utf-8")
              for file in ("__init__", "engine", "agents", "learned", "weights", "runtime")}
    (DIST / "python.json").write_text(json.dumps(source), encoding="utf-8")
    # Only the initial manifest is pre-rendered. The worker executes every action.
    (DIST / "initial.json").write_text(json.dumps(Session().view()), encoding="utf-8")
    (DIST / "evidence").mkdir(exist_ok=True)
    for name in ("benchmark", "training", "future-agi"):
        data = json.loads((ROOT / "evidence" / (name + ".json")).read_bytes())
        (DIST / "evidence" / (name + ".json")).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print("Built the static LastTag lab in dist/")


if __name__ == "__main__":
    build()
