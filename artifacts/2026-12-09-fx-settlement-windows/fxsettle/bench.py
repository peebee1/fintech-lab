"""Run the policies, the sweeps and the injected defaults. One deterministic dict."""

from __future__ import annotations

from collections import defaultdict

from .book import Book, build_book
from .engine import (
    funding,
    funding_cost,
    expected_loss,
    peak_exposure,
    realized_loss,
    total_exposure,
    worst_instant,
)
from .policies import (
    POLICIES,
    gap_threshold,
    hold_short,
    offset_legs,
    pvp_minute,
    settle,
)
from .windows import LGD_PCT, hhmm, overlap

BASE_FEE_BPS = 50          # 0.50 bp of notional per PvP instruction, swept below
INTRADAY_RATE_BPS = 400    # 4.00 percent a year on an intraday shortfall


def defaults_for(book: Book) -> tuple[tuple[str, int, int], ...]:
    """The three largest counterparties, failing at their worst unpaid instant.

    The instant is read off the batch policy, then frozen and applied to every
    policy. It is a stress, not a random draw: it asks what one default costs at
    the minute the desk is most exposed to that name.
    """
    by_cp: dict[str, int] = defaultdict(int)
    for trade in book.trades:
        by_cp[trade.counterparty] += trade.cents
    largest = sorted(by_cp, key=lambda c: (-by_cp[c], c))[:3]
    legs = settle(book, POLICIES[0][2], 0)
    out = []
    for name in largest:
        at = worst_instant(legs, name)
        out.append((name, at // 1440, at % 1440))
    return tuple(out)


def measure(book: Book, policy, fee_bps: int, defaults) -> dict:
    legs = settle(book, policy, fee_bps)
    short_peak, short_weighted = funding(legs)
    fee = sum(lg.fee_cents for lg in legs)
    carry = funding_cost(short_weighted, INTRADAY_RATE_BPS)
    el = expected_loss(legs, book.pd_bps, LGD_PCT)
    loss = realized_loss(legs, defaults, LGD_PCT)
    return {
        "exposure_cents_minutes": total_exposure(legs),
        "peak_exposure_cents": peak_exposure(legs),
        "peak_funding_cents": short_peak,
        "funding_cents_minutes": short_weighted,
        "fee_cents": fee,
        "instructions": len(legs),
        "pvp_instructions": sum(1 for lg in legs if lg.is_pvp),
        "exposed_trades": sum(1 for lg in legs if lg.exposure_min > 0),
        "carry_cents": carry,
        "expected_loss_cents": el,
        "default_loss_cents": loss,
        "expected_total_cents": carry + fee + el,
        "year_with_defaults_cents": carry + fee + el + loss,
    }


def pair_breakdown(book: Book, legs) -> list[dict]:
    notional: dict[str, int] = defaultdict(int)
    exposure: dict[str, int] = defaultdict(int)
    gap_weighted: dict[str, int] = defaultdict(int)
    for trade in book.trades:
        key = f"{trade.buy}/{trade.sell}"
        notional[key] += trade.cents
        gap_weighted[key] += trade.cents * trade.gap_min
    for lg in legs:
        key = f"{lg.trade.buy}/{lg.trade.sell}"
        exposure[key] += lg.cents * lg.exposure_min
    book_total = sum(notional.values()) or 1
    exp_total = sum(exposure.values()) or 1
    rows = []
    for key in sorted(notional):
        lo, hi = overlap(*key.split("/"))
        rows.append({
            "pair": key,
            "notional_cents": notional[key],
            "notional_share_bps": round(10_000 * notional[key] / book_total),
            "exposure_cents_minutes": exposure[key],
            "exposure_share_bps": round(10_000 * exposure[key] / exp_total),
            "mean_gap_min_x100": round(100 * gap_weighted[key] / notional[key]),
            "window_min": max(0, hi - lo),
        })
    return rows


def hold_residual(book: Book) -> tuple[list[dict], dict]:
    """Where the hold policy cannot help, and how a gap threshold selects it."""
    legs = settle(book, POLICIES[1][2], 0)
    rows: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for lg in legs:
        if lg.exposure_min == 0:
            continue
        key = f"{lg.trade.buy}/{lg.trade.sell}"
        rows[key][0] += 1
        rows[key][1] += lg.cents * lg.exposure_min
    residual = [
        {"pair": key, "trades": count, "exposure_cents_minutes": exposure}
        for key, (count, exposure) in sorted(rows.items(), key=lambda kv: -kv[1][1])
    ]
    forced = {t.id for t in book.trades if hold_short(t)}
    table_rows = []
    for threshold in (5, 15, 30, 60, 180):
        covered = {t.id for t in book.trades if t.gap_min >= threshold}
        table_rows.append({
            "threshold_min": threshold,
            "covers": len(covered),
            "both": len(forced & covered),
            "missed": len(forced - covered),
            "wasted": len(covered - forced),
        })
    return residual, table_rows


def run_offset_sweep(book: Book) -> list[dict]:
    rows = []
    for pct in range(0, 101, 10):
        legs = offset_legs(book, pct)
        peak, weighted = funding(legs)
        rows.append({
            "offset_pct": pct,
            "exposure_cents_minutes": total_exposure(legs),
            "peak_funding_cents": peak,
            "funding_cents_minutes": weighted,
        })
    return rows


def fee_sweep(book: Book, defaults, baseline: dict) -> list[dict]:
    from .policies import hybrid_forced

    rows = []
    for fee_bps in (10, 25, 50, 75, 100, 150, 200, 300):
        row = measure(book, hybrid_forced, fee_bps, defaults)
        rows.append({
            "fee_bps": fee_bps,
            "fee_cents": row["fee_cents"],
            "default_loss_cents": row["default_loss_cents"],
            "expected_total_cents": row["expected_total_cents"],
            "beats_baseline_expected": row["expected_total_cents"] <= baseline["expected_total_cents"],
            "beats_baseline_with_defaults": row["year_with_defaults_cents"] <= baseline["year_with_defaults_cents"],
        })
    return rows


def gap_sweep(book: Book, defaults) -> list[dict]:
    rows = []
    for threshold in (30, 60, 90, 120, 180, 240, 300, 360, 480):
        policy = gap_threshold(threshold)
        row = measure(book, policy, BASE_FEE_BPS, defaults)
        rows.append({
            "threshold_min": threshold,
            "pvp_instructions": row["pvp_instructions"],
            "exposure_cents_minutes": row["exposure_cents_minutes"],
            "fee_cents": row["fee_cents"],
        })
    return rows


def run(book: Book | None = None, fee_bps: int = BASE_FEE_BPS) -> dict:
    book = book or build_book()
    defaults = defaults_for(book)
    rows = []
    by_key = {}
    for key, label, policy in POLICIES:
        row = measure(book, policy, fee_bps, defaults)
        row["key"] = key
        row["label"] = label
        rows.append(row)
        by_key[key] = row

    base = by_key["early_run"]
    held = by_key["receive_aware"]
    forced = by_key["pvp_forced_only"]
    everything = by_key["pvp_all"]

    # Sanity on the book itself before any prose is written about it.
    pair_rows = pair_breakdown(book, settle(book, POLICIES[0][2], fee_bps))
    assert sum(r["exposure_cents_minutes"] for r in pair_rows) == base["exposure_cents_minutes"]
    assert sum(r["notional_cents"] for r in pair_rows) == book.notional_cents

    checks = {
        "every_trade_settled": all(r["instructions"] == len(book.trades) for r in rows),
        "exposure_never_negative": all(
            lg.exposure_min >= 0 for lg in settle(book, POLICIES[0][2], fee_bps)
        ),
        "pair_partition_sums_to_total": True,
        "pvp_has_no_exposure": everything["exposure_cents_minutes"] == 0,
        "pvp_keeps_the_funding_need": everything["peak_funding_cents"] > 0,
        "pvp_has_no_default_loss": everything["default_loss_cents"] == 0,
        "hold_never_worse_than_batch": held["exposure_cents_minutes"] <= base["exposure_cents_minutes"],
        "hold_residual_is_the_forced_set": held["exposed_trades"]
        == sum(1 for t in book.trades if hold_short(t)),
        "forced_cover_costs_no_more_than_all": forced["fee_cents"] <= everything["fee_cents"],
        "forced_cover_removes_the_residual": forced["exposure_cents_minutes"] == 0,
        "forced_cover_still_funds": forced["peak_funding_cents"] > 0,
        "funding_binds_somewhere": base["peak_funding_cents"] > 0,
        "cover_is_not_free": everything["fee_cents"] > 0,
        "run_offset_moves_exposure": run_offset_sweep(book)[0]["exposure_cents_minutes"]
        > run_offset_sweep(book)[-1]["exposure_cents_minutes"],
    }

    tickets = sorted(t.cents for t in book.trades)
    median = tickets[len(tickets) // 2]
    residual, selection = hold_residual(book)

    data = {
        "seed": 20261209,
        "days": book.days,
        "trades": len(book.trades),
        "fee_bps": fee_bps,
        "intraday_rate_bps": INTRADAY_RATE_BPS,
        "lgd_pct": LGD_PCT,
        "book": {
            "notional_cents": book.notional_cents,
            "daily_notional_cents": book.daily_notional_cents,
            "median_ticket_cents": median,
            "counterparties": len(book.pd_bps),
            "largest": [name for name, _d, _m in defaults],
        },
        "defaults": [
            {
                "counterparty": name,
                "day": day,
                "at": hhmm(minute),
                "minute": minute,
            }
            for name, day, minute in defaults
        ],
        "policies": rows,
        "pairs": pair_rows,
        "residual": residual,
        "selection": selection,
        "run_offset_sweep": run_offset_sweep(book),
        "fee_sweep": fee_sweep(book, defaults, base),
        "gap_sweep": gap_sweep(book, defaults),
        "checks": checks,
    }
    return data
