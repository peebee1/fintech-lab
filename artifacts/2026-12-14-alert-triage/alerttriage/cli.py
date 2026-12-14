"""Command line for the alert triage bench."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from alerttriage.bench import run, write_results  # noqa: E402
from alerttriage.book import build_book, book_totals  # noqa: E402
from alerttriage.engine import simulate  # noqa: E402
from alerttriage.policies import all_policies  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="alerttriage")
    sub = parser.add_subparsers(dest="cmd", required=True)

    bench = sub.add_parser("bench", help="run the sweep and write results/")
    bench.add_argument("--seed", type=int, default=None)

    show = sub.add_parser("show", help="one book, one capacity, all policies")
    show.add_argument("--analysts", type=int, default=5)

    sub.add_parser("book", help="print the synthetic book totals")
    args = parser.parse_args(argv)

    if args.cmd == "bench":
        kwargs = {} if args.seed is None else {"seed": args.seed}
        summary = write_results(summary=run(**kwargs))
        head = summary["headline"]
        for key, value in head["breaches"].items():
            print(f"{key:9s} breaches {value:5d}  "
                  f"catch {head['catch_rate'][key] * 100:5.2f} percent  "
                  f"hours {head['analyst_hours'][key]:6.1f}")
        print(f"wrote results/summary.json and results/summary.md "
              f"for {head['alerts']:,} alerts at {head['base_analysts']} analysts")
        return 0

    if args.cmd == "show":
        book = build_book()
        print(json.dumps(book_totals(book), indent=2, sort_keys=True))
        for policy in all_policies():
            result = simulate(book, policy, analysts=args.analysts)
            print(f"{policy.key:9s} {len(result.breaches):5d} breaches, "
                  f"{result.catch_rate * 100:5.2f} percent caught")
        return 0

    print(json.dumps(book_totals(build_book()), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
