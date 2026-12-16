"""The bench: one synthetic lock book, a shock ladder, 128 rate paths, four hedges."""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import mean, pstdev

from .book import (
    DEFAULT_DAYS,
    DEFAULT_PER_DAY,
    DEFAULT_SEED,
    book_totals,
    build_book,
)
from .model import (
    BASELINE_FALLOUT,
    DURATION,
    HEDGE_RATIOS,
    LOCK_DAYS,
    ORIGINATION_MARGIN,
    PATH_VOL_BP,
    SHOCK_BPS,
    SPREAD,
    shock_pnl,
)
from .simulate import (
    POLICIES,
    DeltaModel,
    affine_components,
    analytic_option_value,
    daily_pnl,
    exit_totals,
    expected_pull_through,
    make_path,
    resolve_exits,
)

RESULTS = Path(__file__).resolve().parents[1] / "results"
PATHS = 256
PATH_SEED_BASE = 1000
SWEEP_RATIOS = tuple(round(i / 10.0, 2) for i in range(11))


def _cov(xs: list[float], ys: list[float]) -> float:
    mx, my = mean(xs), mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / len(xs)


def _var(xs: list[float]) -> float:
    mx = mean(xs)
    return sum((x - mx) ** 2 for x in xs) / len(xs)


def _p05(values: list[float]) -> float:
    ordered = sorted(values)
    idx = max(0, math.ceil(0.05 * len(ordered)) - 1)
    return ordered[idx]


def run(seed: int = DEFAULT_SEED, days: int = DEFAULT_DAYS,
        per_day: int = DEFAULT_PER_DAY, paths: int = PATHS,
        path_seed_base: int = PATH_SEED_BASE, vol_bp: float = PATH_VOL_BP) -> dict:
    book = build_book(seed=seed, days=days, per_day=per_day)
    volume = sum(lock.amount for lock in book)
    horizon = days + LOCK_DAYS
    path_list = [make_path(path_seed_base + i, horizon, vol_bp=vol_bp) for i in range(paths)]

    ladder = []
    for shock in SHOCK_BPS:
        by_hedge = {}
        for ratio in HEDGE_RATIOS:
            row = shock_pnl(book, shock, ratio)
            by_hedge[str(ratio)] = {
                "rate_pnl": round(row["rate_pnl"], 2),
                "margin": round(row["margin"], 2),
                "total": round(row["total"], 2),
                "closed": row["closed"],
                "fell_rate": row["fell_rate"],
                "fell_life": row["fell_life"],
                "pull_through": round(row["pull_through"], 4),
            }
        ladder.append({
            "shock_bp": shock,
            "pull_through": by_hedge[str(HEDGE_RATIOS[0])]["pull_through"],
            "by_hedge": by_hedge,
        })

    worst_by_hedge = {
        str(ratio): min(row["by_hedge"][str(ratio)]["total"] for row in ladder)
        for ratio in HEDGE_RATIOS
    }
    best_ratio = max(HEDGE_RATIOS, key=lambda r: worst_by_hedge[str(r)])

    model = DeltaModel(vol_bp=vol_bp)
    static_h = expected_pull_through(model)
    bases: list[float] = []
    units: list[float] = []
    margins: list[float] = []
    policy_rates: dict[str, list[float]] = {p: [] for p in POLICIES}
    policy_totals: dict[str, list[float]] = {p: [] for p in POLICIES}
    pull_throughs: list[float] = []
    ends: list[float] = []
    lows: list[float] = []
    highs: list[float] = []

    for i, path in enumerate(path_list):
        exits = resolve_exits(book, path)
        totals = exit_totals(exits)
        base, unit = affine_components(exits)
        bases.append(base)
        units.append(unit)
        margins.append(totals["margin"])
        for policy in POLICIES:
            series = daily_pnl(book, path, policy, model=model, static_h=static_h, exits=exits)
            total = sum(series)
            policy_totals[policy].append(total)
            policy_rates[policy].append(total - totals["margin"])
        pull_throughs.append(totals["pull_through"])
        ends.append(path[-1])
        lows.append(min(path))
        highs.append(max(path))

    base_totals = [b + m for b, m in zip(bases, margins)]
    sweep = []
    for ratio in SWEEP_RATIOS:
        rates = [b + ratio * u for b, u in zip(bases, units)]
        sweep.append({
            "hedge_ratio": ratio,
            "mean_rate_pnl": round(mean(rates), 2),
            "std_rate_pnl": round(pstdev(rates), 2),
            "min_rate_pnl": round(min(rates), 2),
            "max_rate_pnl": round(max(rates), 2),
        })
    variance_optimal = round(-_cov(base_totals, units) / _var(units), 3) if _var(units) else 0.0

    policies = {}
    for policy in POLICIES:
        rates = policy_rates[policy]
        policies[policy] = {
            "mean_rate_pnl": round(mean(rates), 2),
            "se_rate_pnl": round(pstdev(rates) / math.sqrt(len(rates)), 2),
            "std_rate_pnl": round(pstdev(rates), 2),
            "min_rate_pnl": round(min(rates), 2),
            "p05_rate_pnl": round(_p05(rates), 2),
            "max_rate_pnl": round(max(rates), 2),
            "mean_total": round(mean(policy_totals[policy]), 2),
        }

    option_analytic = analytic_option_value(book, vol_bp=vol_bp)
    option_simulated = -mean(policy_rates["unhedged"])
    headline = {
        "volume": round(volume, 2),
        "locks": len(book),
        "option_value_usd": round(option_analytic, 2),
        "option_value_bps": round(option_analytic / volume * 10000.0, 2),
        "simulated_option_loss_usd": round(option_simulated, 2),
        "simulated_option_loss_bps": round(option_simulated / volume * 10000.0, 2),
        "static_pull_through": round(static_h, 4),
        "mean_pull_through": round(mean(pull_throughs), 4),
        "pull_through_min": round(min(pull_throughs), 4),
        "pull_through_max": round(max(pull_throughs), 4),
        "origination_margin_usd": round(ORIGINATION_MARGIN * volume, 2),
        "worst_total_by_hedge": {k: round(v, 2) for k, v in worst_by_hedge.items()},
        "minmax_hedge_ratio": best_ratio,
        "variance_optimal_hedge_ratio": variance_optimal,
        "paths": {
            "count": paths,
            "path_seed_base": path_seed_base,
            "start_yield": 4.30,
            "end_yield_min": round(min(ends), 3),
            "end_yield_max": round(max(ends), 3),
            "yield_min": round(min(lows), 3),
            "yield_max": round(max(highs), 3),
        },
    }

    return {
        "meta": {
            "seed": seed,
            "days": days,
            "per_day": per_day,
            "lock_days": LOCK_DAYS,
            "horizon_days": horizon,
            "paths": paths,
            "path_seed_base": path_seed_base,
            "vol_bp": vol_bp,
            "duration": DURATION,
            "spread_pp": SPREAD,
            "origination_margin": ORIGINATION_MARGIN,
            "baseline_fallout": BASELINE_FALLOUT,
            "shock_bps": list(SHOCK_BPS),
            "hedge_ratios": list(HEDGE_RATIOS),
            "note": "Synthetic lock book and seeded rate paths. No market or borrower data.",
        },
        "book": book_totals(book),
        "headline": headline,
        "ladder": ladder,
        "sweep": {
            "ratios": sweep,
            "variance_optimal": variance_optimal,
        },
        "policies": policies,
    }


def _md_table(ladder: list[dict], ratios: list) -> str:
    head = "| Shock bp | Pull-through | " + " | ".join(f"h={r:.2f}" for r in ratios) + " |"
    sep = "|---" * (2 + len(ratios)) + "|"
    lines = [head, sep]
    for row in ladder:
        cells = [f"{row['shock_bp']:+d}", f"{row['pull_through'] * 100:.1f}%"]
        cells += [f"{row['by_hedge'][str(r)]['total']:,.0f}" for r in ratios]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def render_markdown(summary: dict) -> str:
    head = summary["headline"]
    book = summary["book"]
    paths = head["paths"]
    ratios = [0.0, 0.25, 0.5, 0.75, 1.0]
    lines = [
        "# Rate lock hedge summary",
        "",
        f"Synthetic book: {book['locks']:,} rate locks over {book['days']} days, "
        f"USD {book['volume']:,.0f} of loan volume, median ticket "
        f"USD {book['median_amount']:,.0f}, {summary['meta']['lock_days']} day lock.",
        "",
        f"Borrower walk option: USD {head['option_value_usd']:,.0f}, "
        f"{head['option_value_bps']:.2f} bps of volume (continuous monitoring). "
        f"Daily monitored simulation, unhedged over {paths['count']} paths: "
        f"USD {head['simulated_option_loss_usd']:,.0f}, "
        f"{head['simulated_option_loss_bps']:.2f} bps.",
        "",
        f"Origination margin on the book: USD {head['origination_margin_usd']:,.0f}. "
        f"Expected pull-through at lock: {head['static_pull_through'] * 100:.1f} percent. "
        f"Realised pull-through: mean {head['mean_pull_through'] * 100:.1f} percent, "
        f"{head['pull_through_min'] * 100:.1f} to {head['pull_through_max'] * 100:.1f} percent.",
        "",
        "## Shock ladder, total P&L in USD",
        "",
        _md_table(summary["ladder"], ratios),
        "",
        "Worst total across the ladder by hedge ratio (USD):",
        "",
    ]
    for key, value in head["worst_total_by_hedge"].items():
        lines.append(f"- h={float(key):.2f}: {value:,.0f}")
    lines += [
        "",
        f"Min-max hedge ratio: {head['minmax_hedge_ratio']:.2f}. "
        f"Ex-post variance minimiser over the paths: "
        f"{head['variance_optimal_hedge_ratio']:.2f}.",
        "",
        "## Hedge ratio sweep over the paths",
        "",
        "| h | Mean rate P&L | Std rate P&L | Min | Max |",
        "|---|---|---|---|---|",
    ]
    for row in summary["sweep"]["ratios"]:
        lines.append(
            f"| {row['hedge_ratio']:.2f} | {row['mean_rate_pnl']:,.0f} "
            f"| {row['std_rate_pnl']:,.0f} | {row['min_rate_pnl']:,.0f} "
            f"| {row['max_rate_pnl']:,.0f} |"
        )
    lines += [
        "",
        "## Policies",
        "",
        "| Policy | Mean rate P&L | Std | 5th pct | Worst path |",
        "|---|---|---|---|---|",
    ]
    for name, row in summary["policies"].items():
        lines.append(
            f"| {name} | {row['mean_rate_pnl']:,.0f} | {row['std_rate_pnl']:,.0f} "
            f"| {row['p05_rate_pnl']:,.0f} | {row['min_rate_pnl']:,.0f} |"
        )
    lines += [
        "",
        "## Paths",
        "",
        f"{paths['count']} seeded zero-drift paths from {paths['start_yield']:.2f} percent: "
        f"ending yields {paths['end_yield_min']:.2f} to {paths['end_yield_max']:.2f} percent, "
        f"intraday lows {paths['yield_min']:.2f} and highs {paths['yield_max']:.2f} percent.",
        "",
        "Generated by `python -m ratelock.cli bench`.",
        "",
    ]
    return "\n".join(lines)


def write_results(directory: Path | None = None, summary: dict | None = None) -> dict:
    """Write the committed results. Directory resolved at call time on purpose."""
    directory = RESULTS if directory is None else directory
    summary = run() if summary is None else summary
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (directory / "summary.md").write_text(render_markdown(summary), encoding="utf-8")
    return summary
