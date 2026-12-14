"""The bench: one book, four queue disciplines, a capacity sweep."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

from .book import DEFAULT_DAYS, DEFAULT_PER_DAY, DEFAULT_SEED, build_book, book_totals
from .engine import MINUTES_PER_ANALYST_DAY, idle_minutes, simulate
from .model import CLASSES, SHORT_CLOCK, SimResult
from .policies import all_policies

RESULTS = Path(__file__).resolve().parents[1] / "results"
ANALYST_SWEEP = (3, 4, 5, 6, 7, 8, 9)
BASE_ANALYSTS = 5


def run(seed: int = DEFAULT_SEED, days: int = DEFAULT_DAYS,
        per_day: int = DEFAULT_PER_DAY,
        analysts: tuple = ANALYST_SWEEP,
        minutes_per_day: int = MINUTES_PER_ANALYST_DAY) -> dict:
    book = build_book(seed=seed, days=days, per_day=per_day)
    policies = all_policies()

    rows: List[dict] = []
    for policy in policies:
        for capacity in analysts:
            result = simulate(book, policy, analysts=capacity,
                              minutes_per_day=minutes_per_day)
            row = result.as_row()
            row["idle_hours"] = round(idle_minutes(result) / 60.0, 1)
            rows.append(row)

    def row_for(key: str, capacity: int) -> dict:
        for row in rows:
            if row["policy"] == key and row["analysts"] == capacity:
                return row
        raise KeyError(f"{key} at {capacity}")

    def zero_at(key: str) -> int | None:
        for capacity in analysts:
            if row_for(key, capacity)["breaches"] == 0:
                return capacity
        return None

    base = {policy.key: row_for(policy.key, BASE_ANALYSTS) for policy in policies}
    fifo = base["fifo"]
    headline = {
        "base_analysts": BASE_ANALYSTS,
        "minutes_per_analyst_day": minutes_per_day,
        "alerts": len(book),
        "days": max(a.day for a in book) + 1,
        "breaches": {key: row["breaches"] for key, row in base.items()},
        "breach_rate": {key: row["breach_rate"] for key, row in base.items()},
        "breaches_by_class": {key: row["missed_by_class"] for key, row in base.items()},
        "fifo_short_clock_share": round(
            sum(count for klass, count in fifo["missed_by_class"].items()
                if CLASSES[klass]["clock"] <= SHORT_CLOCK)
            / max(1, fifo["breaches"]), 4),
        "catch_rate": {key: row["catch_rate"] for key, row in base.items()},
        "missed_suspicious": {key: row["missed_suspicious"] for key, row in base.items()},
        "value_missed_suspicious": {key: row["value_missed_suspicious"]
                                    for key, row in base.items()},
        "analyst_hours": {key: row["analyst_hours"] for key, row in base.items()},
        "screened": {key: row["screened"] for key, row in base.items()},
        "screened_suspicious": {key: row["screened_suspicious"]
                                for key, row in base.items()},
        "value_screened_suspicious": {key: row["value_screened_suspicious"]
                                      for key, row in base.items()},
        "zero_breach_capacity": {policy.key: zero_at(policy.key) for policy in policies},
        "max_backlog": {key: row["max_backlog"] for key, row in base.items()},
    }

    return {
        "meta": {
            "seed": seed,
            "days": days,
            "per_day": per_day,
            "analyst_sweep": list(analysts),
            "minutes_per_analyst_day": minutes_per_day,
            "note": "Synthetic alert book. No customer data, no live system.",
        },
        "book": book_totals(book),
        "headline": headline,
        "rows": rows,
    }


def _md_table(rows: List[dict]) -> str:
    lines = [
        "| Policy | Analysts | Breaches | Rate | Missed suspicious | Value missed USD "
        "| Screened | Catch rate | Hours | Utilisation | Max backlog |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['policy']} | {row['analysts']} | {row['breaches']} "
            f"| {row['breach_rate']:.3f} | {row['missed_suspicious']} "
            f"| {row['value_missed_suspicious']:,.2f} | {row['screened']} "
            f"| {row['catch_rate']:.3f} "
            f"| {row['analyst_hours']:.0f} | {row['utilization']:.2f} "
            f"| {row['max_backlog']} |"
        )
    return "\n".join(lines)


def render_markdown(summary: dict) -> str:
    head = summary["headline"]
    book = summary["book"]
    zero = head["zero_breach_capacity"]
    lines = [
        "# Alert triage summary",
        "",
        f"Synthetic book: {book['alerts']:,} alerts over {book['days']} days, "
        f"{book['suspicious']:,} truly suspicious "
        f"({book['suspicious_rate'] * 100:.2f} percent), "
        f"USD {book['value']:,.0f} of underlying transactions.",
        f"Capacity is {head['minutes_per_analyst_day']} review minutes per analyst day.",
        "",
        "## Breaches at "
        f"{head['base_analysts']} analysts",
        "",
    ]
    for key, value in head["breaches"].items():
        lines.append(f"- {key}: {value} late ({head['breach_rate'][key] * 100:.2f} percent)")
    lines += [
        "",
        "## Zero breach capacity",
        "",
    ]
    for key, value in zero.items():
        lines.append(f"- {key}: {value if value is not None else 'not reached'}")
    lines += [
        "",
        "## Full sweep",
        "",
        _md_table(summary["rows"]),
        "",
        "## First come first served breach mix at base capacity",
        "",
    ]
    for klass, count in head["breaches_by_class"]["fifo"].items():
        lines.append(f"- {klass}: {count}")
    lines += [
        "",
        f"Short clock classes are {head['fifo_short_clock_share'] * 100:.2f} percent "
        "of the first come first served breaches.",
        "",
        "Breach mix for every policy at base capacity:",
        "",
    ]
    for key, mix in head["breaches_by_class"].items():
        detail = ", ".join(f"{klass} {count}" for klass, count in mix.items()) or "none"
        lines.append(f"- {key}: {detail}")
    lines += [
        "",
        "## Truly suspicious alerts",
        "",
        "Caught means reviewed and escalated before the clock. Screened means closed "
        "by a template, which is a miss even though the minutes were spent.",
        "",
    ]
    for key, value in head["catch_rate"].items():
        lines.append(
            f"- {key}: caught {value * 100:.2f} percent, "
            f"{head['missed_suspicious'][key]} late "
            f"(USD {head['value_missed_suspicious'][key]:,.2f}), "
            f"{head['screened_suspicious'][key]} screened "
            f"(USD {head['value_screened_suspicious'][key]:,.2f})")
    lines += [
        "",
        f"The tiered queue screens {head['screened']['tiered']} alerts at base capacity.",
        "",
        "Generated by `python -m alerttriage.cli bench`.",
        "",
    ]
    return "\n".join(lines)


def write_results(directory: Path | None = None, summary: dict | None = None) -> dict:
    """Write the committed results. Directory resolved at call time on purpose.

    A default argument bound at import time ignores a monkeypatched module
    constant and lets a test run overwrite the committed payload.
    """
    directory = RESULTS if directory is None else directory
    summary = run() if summary is None else summary
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (directory / "summary.md").write_text(render_markdown(summary), encoding="utf-8")
    return summary
