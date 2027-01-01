"""Synthetic T+1 trade and dividend book.

One security, 400 holders, three years of daily trades. Trades settle the next
business day. A share of them fail delivery: the trade's settlement date slips
by 2 to 12 business days. A dividend is declared each quarter. Under T+1 the
ex-dividend date is the record date (FINRA Rule 11140(b)(1), amended for T+1
effective May 28, 2024), so a trade one business day before the record date is
still cum-dividend and settles on the record date itself.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import date, timedelta

SEED = 20270101
N_HOLDERS = 400
SHARES_OUTSTANDING = 60_000_000
N_DAYS = 780
START = date(2024, 1, 2)
TRADES_PER_DAY = 60
RUNUP_DAYS = 4
RUNUP_EXTRA = 25
AVG_QTY = 2000
FAIL_RATE = 0.05
FAIL_MIN_DELAY = 2
FAIL_MAX_DELAY = 12
DPS_CENTS = (44, 44, 46, 46, 48, 48, 50, 50, 52, 52, 54, 56)
EX_DAY_INDICES = (40, 104, 168, 232, 296, 360, 424, 488, 552, 616, 680, 744)
PAYABLE_OFFSET = 15


@dataclass(frozen=True)
class Dividend:
    index: int
    ex_day: int
    record_day: int
    payable_day: int
    dps_cents: int


@dataclass(frozen=True)
class Trade:
    id: int
    day: int
    seller: int
    buyer: int
    qty: int
    settle_day: int
    failed: bool


@dataclass
class Book:
    holders: int
    shares: int
    opening: list[int]
    trades: list[Trade]
    dividends: list[Dividend]
    fail_rate: float
    n_days: int
    calendar: list[date] = field(default_factory=list)


def business_days(start: date, n: int) -> list[date]:
    """n weekday dates from start. Exchange holidays are ignored, see Limits."""
    out: list[date] = []
    day = start
    while len(out) < n:
        if day.weekday() < 5:
            out.append(day)
        day += timedelta(days=1)
    return out


def dividend_schedule(n_days: int) -> list[Dividend]:
    events: list[Dividend] = []
    for i, (ex, dps) in enumerate(zip(EX_DAY_INDICES, DPS_CENTS)):
        record = ex
        payable = record + PAYABLE_OFFSET
        if payable < n_days:
            events.append(Dividend(i, ex, record, payable, dps))
    return events


def _opening_holdings(rng: random.Random, n_holders: int, shares: int) -> list[int]:
    weights = [rng.lognormvariate(0.0, 0.9) for _ in range(n_holders)]
    total = sum(weights)
    biggest_lot = shares // (n_holders * 2)
    holdings = []
    for w in weights:
        raw = int(shares * w / total)
        lot = 100 if biggest_lot >= 100 else 1
        holdings.append(max(lot, (raw // lot) * lot))
    diff = shares - sum(holdings)
    if diff < 0:
        raise ValueError("opening holdings exceed shares outstanding")
    holdings[0] += diff
    return holdings


def _draw_qty(rng: random.Random, avg_qty: int, available: int) -> int:
    raw = int(rng.lognormvariate(math.log(avg_qty) - 0.15, 0.7))
    capped = min(raw, available)
    if capped < 100:
        return 0
    return (capped // 100) * 100


def build_book(
    seed: int = SEED,
    n_holders: int = N_HOLDERS,
    shares: int = SHARES_OUTSTANDING,
    n_days: int = N_DAYS,
    trades_per_day: int = TRADES_PER_DAY,
    avg_qty: int = AVG_QTY,
    fail_rate: float = FAIL_RATE,
) -> Book:
    rng = random.Random(seed)
    opening = _opening_holdings(rng, n_holders, shares)
    owned = opening[:]
    settled = opening[:]
    pending = [0] * n_holders
    events = dividend_schedule(n_days)

    extra: dict[int, int] = {}
    for event in events:
        for offset in range(1, RUNUP_DAYS + 1):
            day = event.ex_day - offset
            if day >= 0:
                extra[day] = extra.get(day, 0) + RUNUP_EXTRA

    trades: list[Trade] = []
    settling: dict[int, list[Trade]] = {}

    def add_trade(day: int) -> None:
        seller = -1
        available = 0
        for _ in range(60):
            cand = rng.randrange(n_holders)
            cand_avail = settled[cand] - pending[cand]
            if cand_avail >= 100:
                seller, available = cand, cand_avail
                break
        if seller < 0:
            return
        qty = _draw_qty(rng, avg_qty, available)
        if qty <= 0:
            return
        buyer = rng.randrange(n_holders)
        for _ in range(10):
            if buyer != seller:
                break
            buyer = rng.randrange(n_holders)
        if buyer == seller:
            return
        failed = rng.random() < fail_rate
        delay = rng.randint(FAIL_MIN_DELAY, FAIL_MAX_DELAY) if failed else 1
        trade = Trade(len(trades), day, seller, buyer, qty, day + delay, failed)
        trades.append(trade)
        owned[seller] -= qty
        owned[buyer] += qty
        pending[seller] += qty
        if trade.settle_day < n_days:
            settling.setdefault(trade.settle_day, []).append(trade)

    for day in range(n_days):
        for trade in settling.pop(day, []):
            settled[trade.seller] -= trade.qty
            pending[trade.seller] -= trade.qty
            settled[trade.buyer] += trade.qty
        count = trades_per_day + extra.get(day, 0)
        for _ in range(count):
            add_trade(day)

    return Book(
        holders=n_holders,
        shares=shares,
        opening=opening,
        trades=trades,
        dividends=events,
        fail_rate=fail_rate,
        n_days=n_days,
        calendar=business_days(START, n_days),
    )


def book_stats(book: Book) -> dict:
    failed = sum(1 for t in book.trades if t.failed)
    aged = sum(1 for t in book.trades if t.failed and t.settle_day >= book.n_days)
    return {
        "holders": book.holders,
        "shares_outstanding": book.shares,
        "trades": len(book.trades),
        "failed_trades": failed,
        "aged_fails_at_horizon": aged,
        "shares_traded": sum(t.qty for t in book.trades),
        "dividends": len(book.dividends),
        "first_day": book.calendar[0].isoformat(),
        "last_day": book.calendar[-1].isoformat(),
        "fail_rate": book.fail_rate,
    }
