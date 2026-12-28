"""Command line entry point: `python -m garnish.cli bench`."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .bench import run_bench
from .book import SEED
from .render import render_markdown

RESULTS = Path("results")


def write_results(directory=None, seed: int = SEED):
    """Write summary.json and summary.md. The default path resolves inside the call."""
    out = Path(directory) if directory is not None else RESULTS
    out.mkdir(parents=True, exist_ok=True)
    summary = run_bench(seed)
    json_path, md_path = out / "summary.json", out / "summary.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(summary), encoding="utf-8")
    return json_path, md_path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="garnish.cli",
        description="Audit wage garnishment withholding policies on a synthetic weekly payroll.",
    )
    sub = parser.add_subparsers(dest="command")
    bench = sub.add_parser("bench", help="run every policy and write results/")
    bench.add_argument("--out", default=None)
    bench.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args(argv)
    if args.command in (None, "bench"):
        json_path, md_path = write_results(getattr(args, "out", None), getattr(args, "seed", SEED))
        print(f"wrote {json_path}\nwrote {md_path}")
        return 0
    parser.error(f"unknown command {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
