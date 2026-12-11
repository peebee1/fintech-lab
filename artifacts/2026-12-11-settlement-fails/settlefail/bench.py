"""Run the policies, the sweeps and the checks. One deterministic dict."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace

from .book import Book, build_book
from .engine import simulate, totals
from .model import (
    BORROW_BPS_ANNUAL,
    BUY_IN_DELAY_DAYS,
    BUY_IN_FEE_CENTS,
    BUY_IN_SPREAD_BPS,
    CHASE_CAPACITY,
    CHASE_COST_CENTS,
    FUNDING_BPS_ANNUAL,
    GROUP_PENALTY_HALF_BPS,
    HORIZON,
    PARTIAL_COST_CENTS,
    annual_bps_to_cents,
    half_bps_to_cents,
)
from .policies import POLICIES, Policy

CAPACITY_SWEEP = (0, 2, 4, 6, 12, 24)
SPREAD_SWEEP = (5, 10, 25, 50, 100)


def measure(book: Book, policy: Policy, spread_bps: int = BUY_IN_SPREAD_BPS) -> dict:
    result = simulate(book.fails, policy, spread_bps=spread_bps)
    row = totals(result)
    row.update({
        "key": policy.key,
        "label": policy.label,
        "fails": result["fails"],
        "fail_days": result["fail_days"],
        "actions": result["actions"],
        "partials": result["partials"],
        "bought_in": result["bought_in"],
        "unsettled": result["unsettled"],
        "worst_fail_days": result["worst_fail_days"],
        "last_settle": max(r["settle_day"] for r in result["rows"]),
        "priority": policy.priority,
        "chase": policy.chase,
    })
    return row


def capacity_sweep(book: Book) -> list[dict]:
    base = Policy("capacity", "Release, recall, chase", partial=True, recall=True)
    rows = []
    for capacity in CAPACITY_SWEEP:
        row = measure(book, replace(base, chase=capacity))
        rows.append({
            "capacity": capacity,
            "penalty_cents": row["penalty_cents"],
            "funding_cents": row["funding_cents"],
            "ops_cents": row["ops_cents"],
            "actions": row["actions"],
            "total_cents": row["total_cents"],
        })
    return rows


def spread_sweep(book: Book) -> list[dict]:
    policy = Policy("spread", "Release then buy in", partial=True, buy_in=True)
    rows = []
    for spread in SPREAD_SWEEP:
        row = measure(book, policy, spread_bps=spread)
        rows.append({
            "spread_bps": spread,
            "buy_in_cents": row["buy_in_cents"],
            "bought_in": row["bought_in"],
            "total_cents": row["total_cents"],
        })
    return rows


def priority_sweep(book: Book) -> list[dict]:
    rows = []
    for priority in ("arrival", "largest", "exposure"):
        policy = Policy(priority, priority, partial=True, recall=True,
                        chase=CHASE_CAPACITY, priority=priority)
        row = measure(book, policy)
        rows.append({
            "priority": priority,
            "penalty_cents": row["penalty_cents"],
            "funding_cents": row["funding_cents"],
            "ops_cents": row["ops_cents"],
            "total_cents": row["total_cents"],
        })
    return rows


def run(book: Book | None = None) -> dict:
    book = book or build_book()
    rows = [measure(book, policy) for policy in POLICIES]
    by_key = {row["key"]: row for row in rows}
    by_policy = {policy.key: policy for policy in POLICIES}

    sweep = capacity_sweep(book)
    spreads = spread_sweep(book)
    priorities = priority_sweep(book)

    causes = Counter(f.cause for f in book.fails)
    groups = Counter(f.instruction.group for f in book.fails)
    cause_rows = []
    for cause, count in sorted(causes.items(), key=lambda kv: (-kv[1], kv[0])):
        subset = [f for f in book.fails if f.cause == cause]
        cause_rows.append({
            "cause": cause,
            "fails": count,
            "fix_days_mean_x100": 100 * sum(f.fix_days for f in subset) // count,
            "consideration_cents": sum(f.instruction.cents for f in subset),
        })
    tickets = sorted(i.cents for i in book.instructions)
    median = tickets[len(tickets) // 2]

    checks = {
        "every_fail_settled": all(row["unsettled"] == 0 for row in rows),
        "horizon_covers_the_last_settle": all(row["last_settle"] < HORIZON for row in rows),
        "partial_cuts_the_penalty_base": by_key["partial"]["penalty_cents"]
        < by_key["passive"]["penalty_cents"],
        "chase_never_costs_more_than_passive": by_key["chase_exposure"]["total_cents"]
        <= by_key["passive"]["total_cents"],
        "exposure_priority_beats_arrival": by_key["chase_exposure"]["total_cents"]
        <= by_key["chase_arrival"]["total_cents"],
        "buy_in_binds": by_key["buyin_partial"]["bought_in"] > 0,
        "buy_in_ends_the_fail": all(
            row["fail_days"] <= BUY_IN_DELAY_DAYS
            for row in simulate(book.fails, by_policy["buyin_partial"])["rows"]
            if row["bought_in"]
        ),
        "buy_in_costs_more_than_the_partial": by_key["buyin_partial"]["total_cents"]
        > by_key["partial"]["total_cents"],
        "composite_never_reaches_the_deadline": by_key["composite"]["bought_in"] == 0,
        "oracle_is_the_floor": by_key["oracle_floor"]["total_cents"] == 0
        and all(row["total_cents"] >= 0 for row in rows),
        "capacity_binds": sweep[1]["total_cents"] > sweep[-1]["total_cents"],
        "capacity_returns_diminish": sweep[-1]["total_cents"] * 100
        >= sweep[3]["total_cents"] * 90,
        "queue_capacity_is_not_free": sweep[-1]["ops_cents"] > sweep[0]["ops_cents"],
        "carry_costs_more_than_the_penalty_per_day": 2 * FUNDING_BPS_ANNUAL * 100 // 365
        > 100 * GROUP_PENALTY_HALF_BPS["liquid"],
        "priority_order_matters": by_key["chase_arrival"]["total_cents"]
        > by_key["chase_exposure"]["total_cents"],
        "recall_only_touches_stock_shorts": by_key["recall"]["borrow_cents"] > 0
        and causes["stock_short"] > 0,
        "book_is_plausible": 400 <= len(book.fails) <= 1_500
        and 200_000_000_000 <= book.notional_cents <= 2_000_000_000_000,
        "fail_rate_is_plausible": 280 <= 10_000 * len(book.fails) // len(book.instructions) <= 600,
        "passive_penalty_is_not_zero": by_key["passive"]["penalty_cents"] > 0,
        "passive_funding_is_not_zero": by_key["passive"]["funding_cents"] > 0,
        "every_row_accounts_for_its_total": all(
            row["total_cents"]
            == row["penalty_cents"] + row["funding_cents"] + row["borrow_cents"]
            + row["ops_cents"] + row["buy_in_cents"]
            for row in rows
        ),
    }

    data = {
        "seed": book.seed,
        "days": book.days,
        "per_day": book.per_day,
        "horizon": HORIZON,
        "rates": {
            "penalty_half_bps": dict(GROUP_PENALTY_HALF_BPS),
            "funding_bps_annual": FUNDING_BPS_ANNUAL,
            "funding_bps_per_day_x100": 100 * FUNDING_BPS_ANNUAL // 365,
            "borrow_bps_annual": BORROW_BPS_ANNUAL,
            "buy_in_delay_days": BUY_IN_DELAY_DAYS,
            "buy_in_spread_bps": BUY_IN_SPREAD_BPS,
            "buy_in_fee_cents": BUY_IN_FEE_CENTS,
            "chase_capacity": CHASE_CAPACITY,
            "chase_cost_cents": CHASE_COST_CENTS,
            "partial_cost_cents": PARTIAL_COST_CENTS,
        },
        "book": {
            "instructions": len(book.instructions),
            "notional_cents": book.notional_cents,
            "median_ticket_cents": median,
            "fails": len(book.fails),
            "fail_cents": book.fail_cents,
            "fail_rate_bps": 10_000 * len(book.fails) // len(book.instructions),
            "by_cause": dict(sorted(causes.items())),
            "by_group": dict(sorted(groups.items())),
            "cause_rows": cause_rows,
            "last_isd": book.fails[-1].instruction.isd,
        },
        "policies": rows,
        "capacity_sweep": sweep,
        "spread_sweep": spreads,
        "priority_sweep": priorities,
        "checks": checks,
    }
    return data
