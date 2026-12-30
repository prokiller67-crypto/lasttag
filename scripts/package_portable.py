"""Embed the tested static build in a single HTML document for offline demos."""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import re
from pathlib import Path

from scripts.build_web import DIST, ROOT, build


def encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def bundle(target: Path) -> None:
    build()
    html = (DIST / "index.html").read_text(encoding="utf-8")
    styles = (DIST / "style.css").read_text(encoding="utf-8")
    html = re.sub(r'<link\s+rel="preload"[^>]*>', "", html)
    logo = encode((DIST / "mark.svg").read_bytes())
    html = html.replace("./mark.svg", "data:image/svg+xml;base64," + logo)
    credits = (DIST / "credits.html").read_text(encoding="utf-8")
    credits = credits.replace('href="./"', 'href="https://prokiller67-crypto.github.io/lasttag/"')
    for face in ("figtree", "plex"):
        font = encode((DIST / "vendor" / f"{face}.woff2").read_bytes())
        styles = styles.replace(f"./vendor/{face}.woff2", "data:font/woff2;base64," + font)
        license_data = encode((DIST / "vendor" / f"{face}-OFL.txt").read_bytes())
        credits = credits.replace(f'href="vendor/{face}-OFL.txt"',
                                  f'download="{face}-OFL.txt" href="data:text/plain;base64,{license_data}"')
    html = html.replace('<link rel="stylesheet" href="./style.css" />', f"<style>{styles}</style>")
    html = html.replace('<script src="./app.js" type="module"></script>', "")
    html = html.replace('href="./credits.html"', 'id="credits" href="#credits"')
    names = ("app.js", "icons.js", "airfield.js", "insights.js", "worker.js",
             "initial.json", "python.json", "evidence/benchmark.json", "evidence/training.json",
             "evidence/future-agi.json", "vendor/pyodide.mjs", "vendor/pyodide.asm.mjs",
             "vendor/pyodide.asm.wasm", "vendor/pyodide-lock.json", "vendor/python_stdlib.zip")
    files = {key: encode(gzip.compress((DIST / key).read_bytes(), mtime=0)) for key in names}
    files["credits.html"] = encode(gzip.compress(credits.encode("utf-8"), mtime=0))
    boot = (ROOT / "scripts" / "portable.mjs").read_text(encoding="utf-8")
    if html.count("</body>") != 1 or html.count('id="credits"') != 1 or 'src="./' in html:
        raise ValueError("The web entry point changed. Check the portable bundle.")
    script = '<script type="module">\nconst files = ' + json.dumps(files) + ';\n' + boot + '\n</script>'
    html = html.replace("</body>", script + "\n</body>")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    print(f"Created {target} ({target.stat().st_size:,} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    bundle(parser.parse_args().output)
