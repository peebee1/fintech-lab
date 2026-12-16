"""Command line for the rate lock hedge bench."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ratelock.bench import run, write_results  # noqa: E402
from ratelock.book import book_totals, build_book  # noqa: E402
from ratelock.model import HEDGE_RATIOS, SHOCK_BPS, shock_pnl  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ratelock")
    sub = parser.add_subparsers(dest="cmd", required=True)

    bench = sub.add_parser("bench", help="run the ladder and paths, write results/")
    bench.add_argument("--seed", type=int, default=None)

    ladder = sub.add_parser("ladder", help="print the shock ladder in a terminal")
    ladder.add_argument("--shock", type=int, default=0)

    sub.add_parser("book", help="print the synthetic book totals")
    args = parser.parse_args(argv)

    if args.cmd == "bench":
        summary = write_results(summary=run() if args.seed is None else run(seed=args.seed))
        head = summary["headline"]
        print(f"option value USD {head['option_value_usd']:,.0f} "
              f"({head['option_value_bps']:.2f} bps); pull-through "
              f"{head['static_pull_through'] * 100:.1f} percent; minmax hedge "
              f"{head['minmax_hedge_ratio']:.2f}; variance optimal "
              f"{head['variance_optimal_hedge_ratio']:.2f}")
        for name, row in summary["policies"].items():
            print(f"{name:20s} mean {row['mean_rate_pnl']:>14,.0f}  "
                  f"se {row['se_rate_pnl']:>10,.0f}  "
                  f"std {row['std_rate_pnl']:>12,.0f}  "
                  f"worst {row['min_rate_pnl']:>12,.0f}")
        print(f"wrote results/summary.json and results/summary.md for {head['locks']} locks")
        return 0

    if args.cmd == "ladder":
        book = build_book()
        print(f"shock {args.shock:+d} bp")
        for ratio in HEDGE_RATIOS:
            row = shock_pnl(book, args.shock, ratio)
            print(f"h={ratio:.2f}  rate {row['rate_pnl']:>14,.0f}  "
                  f"margin {row['margin']:>12,.0f}  total {row['total']:>14,.0f}  "
                  f"pull-through {row['pull_through'] * 100:5.1f} percent")
        return 0

    print(json.dumps(book_totals(build_book()), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
