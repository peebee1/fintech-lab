"""Run the four dividend engines on one synthetic book and a fail rate sweep."""

from __future__ import annotations

from .book import (
    FAIL_RATE,
    N_DAYS,
    N_HOLDERS,
    SEED,
    SHARES_OUTSTANDING,
    build_book,
    book_stats,
)
from .engine import POLICIES, run_all

FAIL_SWEEP = (0.0, 0.02, 0.05, 0.10)


def run_bench(
    seed: int = SEED,
    n_holders: int = N_HOLDERS,
    n_days: int = N_DAYS,
    shares: int = SHARES_OUTSTANDING,
    fail_rate: float = FAIL_RATE,
) -> dict:
    book = build_book(
        seed=seed, n_holders=n_holders, n_days=n_days, shares=shares,
        fail_rate=fail_rate,
    )
    stats = book_stats(book)
    result = run_all(book)
    declared = result["declared_cents"]

    rows = []
    for name in POLICIES:
        row = dict(result["policy_totals"][name])
        row["misallocated_bp"] = (
            round(10000 * row["misallocated_cents"] / declared) if declared else 0
        )
        rows.append(row)

    events = []
    for d in result["events"]:
        events.append({
            "event": d["event"],
            "ex_date": d["ex_date"],
            "record_date": d["record_date"],
            "payable_date": d["payable_date"],
            "dps_cents": d["dps_cents"],
            "declared_cents": d["declared_cents"],
            "due_bill_count": d["due_bill_count"],
            "due_bill_cents": d["due_bill_cents"],
            "last_cum_shares": d["last_cum_day_qty"],
            "register_only_cents": d["policies"]["register_only"]["misallocated_cents"],
            "night_before_cents": d["policies"]["night_before"]["misallocated_cents"],
            "t2_entitlement_cents": d["policies"]["t2_entitlement"]["misallocated_cents"],
            "due_bill_register_cents": d["policies"]["due_bill_register"]["misallocated_cents"],
            "register_only_holders": (
                d["policies"]["register_only"]["over_holders"]
                + d["policies"]["register_only"]["under_holders"]
            ),
            "night_before_holders": (
                d["policies"]["night_before"]["over_holders"]
                + d["policies"]["night_before"]["under_holders"]
            ),
        })

    sweep = []
    for rate in FAIL_SWEEP:
        sample = build_book(
            seed=seed, n_holders=n_holders, n_days=n_days, shares=shares,
            fail_rate=rate,
        )
        res = run_all(sample)
        sweep.append({
            "fail_rate": rate,
            "trades": len(sample.trades),
            "failed_trades": sum(1 for t in sample.trades if t.failed),
            "due_bill_count": res["due_bills"]["obligations"],
            "due_bill_cents": res["due_bills"]["gross_cents"],
            "register_only_cents": res["policy_totals"]["register_only"]["misallocated_cents"],
            "night_before_cents": res["policy_totals"]["night_before"]["misallocated_cents"],
            "t2_entitlement_cents": res["policy_totals"]["t2_entitlement"]["misallocated_cents"],
            "due_bill_register_cents": res["policy_totals"]["due_bill_register"]["misallocated_cents"],
            "identity_breaks": res["invariants"]["due_bill_identity_breaks"],
        })

    return {
        "book": stats,
        "declared_cents": declared,
        "dividend_cents": declared,
        "policies": rows,
        "due_bills": result["due_bills"],
        "events": events,
        "sweep": sweep,
        "invariants": result["invariants"],
    }
