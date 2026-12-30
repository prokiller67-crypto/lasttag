"""Bundle the self-hosted simulator and Python judge for an offline demo."""
from __future__ import annotations

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from scripts.build_web import ROOT, DIST, build


def bundle(target: Path) -> None:
    build()
    members = {"START-HERE.txt": b"""LastTag by WANNALARP | Future AGI Hacks

Extract the full archive. Open Terminal in this LastTag folder.
Run Python 3.12 or newer. No package installation or network required.

    python3 -m http.server 8321 --bind 127.0.0.1 --directory site

Open http://127.0.0.1:8321/ in Chrome or Firefox. Stop with Ctrl+C.
On Windows, use py instead of python3.
The browser worker needs HTTP, so double-clicking index.html won't work.

Choose Hard, seed 42, and click Step three times. Follow NX133 to its new gate.
Click Run agent, then Receipts. Compare agents to check why Old tag failed.
Use Future AGI to inspect local evaluation and tracing records.

To test the three track controls or inspect one shift, run

    python3 -m scripts.referee
    python3 -m lasttag compare --difficulty hard --seed 42
    python3 -m lasttag run --trace --log shift.json
    python3 -m lasttag grade shift.json --seed 42 --difficulty hard
    python3 -m lasttag run --agent greedy --log failed.json
    python3 -m lasttag recover failed.json --seed 42 --difficulty hard

For optional training, SDK integration and full source, visit
https://github.com/prokiller67-crypto/lasttag
Attribution and upstream licenses are in site/credits.html.
"""}
    members["scripts/referee.py"] = (ROOT / "scripts" / "referee.py").read_bytes()
    for path in sorted(DIST.rglob("*")):
        if path.is_file() and not path.name.startswith("."):
            members[f"site/{path.relative_to(DIST).as_posix()}"] = path.read_bytes()
    for name in ("__init__", "__main__", "engine", "agents", "learned", "weights", "runtime"):
        key = f"lasttag/{name}.py"
        members[key] = (ROOT / key).read_bytes()
    target.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(target, "w") as archive:
        for filename, data in members.items():
            item = ZipInfo("LastTag/" + filename, (2026, 12, 30, 0, 0, 0))
            item.external_attr = 0o100644 << 16
            archive.writestr(item, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    print(f"Created {target} with {len(members)} files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    bundle(parser.parse_args().output)
