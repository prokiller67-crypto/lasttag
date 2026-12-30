"""Command-line judge, smoke test and reproducible benchmark."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .agents import POLICIES
from .engine import BAG_COUNTS, Environment
from .runtime import COMPARISON, Session, benchmark, recovery, replay, tournament


def dump(data, path=None) -> None:
    result = json.dumps(data, indent=2) + "\n"
    if path:
        Path(path).write_text(result, encoding="utf-8")
    else:
        print(result, end="")


def serve(difficulty: str, seed: int) -> int:
    """One full JSON observation per line, one primitive action back."""
    env = Environment(difficulty, seed)
    obs = env.observe()
    while True:
        print(json.dumps(obs, separators=(",", ":")), flush=True)
        if obs["done"]:
            return 0 if obs["passed"] else 1
        raw = sys.stdin.buffer.readline(8193)
        if not raw:
            return 1
        if len(raw) > 8192 or not raw.endswith(b"\n"):
            raise ValueError("Action must fit one newline-terminated 8 KiB JSON line")
        obs = env.step(json.loads(raw))


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m lasttag", description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    for cmd, help_text in (
        ("run", "run one policy, with an optional action log"),
        ("compare", "compare five policies on the same shift"),
        ("benchmark", "measure policies on consecutive seeds and all levels"),
        ("grade", "recompute a score from an untrusted action log"),
        ("recover", "find a verified alternative for a failed shift without editing it"),
        ("stdio", "judge an external agent using a JSON Lines stream"),
    ):
        p = commands.add_parser(cmd, help=help_text)
        if cmd == "benchmark":
            p.add_argument("--start", type=int, default=31000)
            p.add_argument("--count", type=int, default=100)
            p.add_argument("--output", type=Path)
            p.add_argument("--policies", choices=POLICIES, nargs="+", default=[*COMPARISON, "myopic"])
        else:
            p.add_argument("--difficulty", choices=BAG_COUNTS, default="hard")
            p.add_argument("--seed", type=int, default=42)
        if cmd == "run":
            p.add_argument("--agent", choices=POLICIES, default="planner")
            p.add_argument("--log", type=Path)
            p.add_argument("--trace", action="store_true")
        elif cmd in ("grade", "recover"):
            p.add_argument("file", type=Path)
            p.add_argument("--allow-edits", action="store_true",
                           help="replay explicitly supervised demos, outside standard grading")
    args = parser.parse_args()
    try:
        if args.cmd == "stdio":
            return serve(args.difficulty, args.seed)
        if args.cmd == "benchmark":
            dump(benchmark(args.start, args.count, args.policies), args.output)
        elif args.cmd == "compare":
            for result in tournament(args.difficulty, args.seed):
                print(f"{result['policy']:>8}   {result['delivered']}/{result['total']} bags   "
                      f"{result['score']:6.2f}/100   {result['violations']} violations   "
                      f"{'PASS' if result['passed'] else 'FAIL'}")
        elif args.cmd in ("grade", "recover"):
            if args.file.stat().st_size > 1_048_576:
                raise ValueError("Action log exceeds 1 MiB")
            evaluate = replay if args.cmd == "grade" else recovery
            report = evaluate(json.loads(args.file.read_text(encoding="utf-8")),
                              expected_difficulty=args.difficulty, expected_seed=args.seed,
                              allow_edits=args.allow_edits)
            dump(report)
            if args.cmd == "recover":
                return 0 if report["alternative"] else 1
            return 0 if report["passed"] and report["done"] else 1
        else:
            s = Session(args.difficulty, args.seed, args.agent)
            while not s.env.report()["done"]:
                view = s.take()
                if args.trace:
                    print(f"{view['step']:02d}  +{view['time']:02d}m  {view['last']['message']}")
            if args.log:
                dump(s.log, args.log)
            dump(s.env.report())
    except (KeyError, TypeError, ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
