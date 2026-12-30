"""A synthetic taxpayer book with a labelled replacement class on every sale.

Synthetic data, one seed. The generator keeps its own lot ledger so it knows, at
construction time, how many replacement shares it placed inside the 61 day wash
window for each sale, then emits a flat trade list that the engine re-derives
from. The label is the injected ground truth.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .market import N_DAYS, N_SECURITIES, Market, build_market

SEED = 20261230
N_TAXPAYERS = 400
SECURITIES_PER_TAXPAYER = 4

CLASSES = ("wait", "same_day", "partial", "late", "ira", "prior", "drip")
WEIGHTS = (0.34, 0.18, 0.14, 0.10, 0.08, 0.10, 0.06)
PRIOR_DAY = 15
MIN_SALE_GAP = 110
OLD_DAYS = 40


@dataclass(frozen=True)
class Trade:
    seq: int
    taxpayer: int
    sec: str
    account: str
    day: int
    shares: int
    price: int
    side: str


@dataclass(frozen=True)
class Sale:
    seq: int
    taxpayer: int
    sec: str
    day: int
    shares: int
    price: int
    cls: str
    window_shares: int
    replacement_account: str
    label_gain: int


@dataclass
class Book:
    seed: int
    market: Market
    trades: list[Trade]
    sales: list[Sale]
    classes: tuple[str, ...] = CLASSES


def _script(t: int, sec: str, market: Market, rng: random.Random, n_days: int,
            trades: list[Trade], sales: list[Sale], seq: list[int]) -> None:
    def px(day: int) -> int:
        return market.prices[sec][day]

    def emit(side: str, day: int, shares: int, account: str = "tax") -> None:
        seq[0] += 1
        trades.append(Trade(seq[0], t, sec, account, day, shares, px(day), side))

    cursor = rng.randint(0, 20)
    first = rng.randint(80, 400)
    lots: list[list[int]] = [[cursor, first, px(cursor)]]
    emit("buy", cursor, first)
    last_sale = -10_000
    round_no = 0
    while True:
        hold = rng.randint(150, 420) if round_no == 0 else rng.randint(130, 300)
        s = max(cursor + hold, last_sale + MIN_SALE_GAP, max(l[0] for l in lots) + 45)
        if s > n_days - 45:
            break
        old = [l for l in lots if l[0] <= s - OLD_DAYS]
        sold = sum(l[1] for l in old)
        if sold == 0:
            break
        left = sold
        gain = 0
        for lot in sorted(old, key=lambda x: x[0]):
            take = min(lot[1], left)
            gain += (px(s) - lot[2]) * take
            left -= take
        cls = rng.choices(CLASSES, WEIGHTS)[0]
        added = 0
        replaced = 0
        offset = 0
        r_acct = "tax"
        if cls == "prior":
            added = max(1, int(sold * rng.choice((0.25, 0.5, 0.75))))
        elif cls == "drip":
            added = rng.randint(2, 12)
        elif cls == "same_day":
            replaced, offset = sold, 1
        elif cls == "partial":
            replaced = max(1, int(sold * rng.choice((0.25, 0.5, 0.75))))
            offset = rng.randint(2, 10)
        elif cls == "late":
            replaced, offset = sold, rng.randint(22, 30)
        elif cls == "ira":
            replaced, offset, r_acct = sold, rng.randint(2, 10), "ira"
        if added:
            emit("buy", s - PRIOR_DAY, added)
        if replaced:
            emit("buy", s + offset, replaced, r_acct)
        emit("sell", s, sold)
        window = added + replaced
        seq[0] += 1
        sales.append(Sale(seq[0], t, sec, s, sold, px(s), cls, window,
                          r_acct if replaced else ("tax" if added else ""), gain))
        lots = [l for l in lots if l[0] > s - OLD_DAYS]
        if added:
            lots.append([s - PRIOR_DAY, added, px(s - PRIOR_DAY)])
        if replaced and r_acct == "tax":
            lots.append([s + offset, replaced, px(s + offset)])
        last_sale = s
        cursor = s
        round_no += 1
        if not lots:
            b = s + rng.randint(40, 50)
            if b > n_days - 80:
                break
            n0 = rng.randint(80, 400)
            emit("buy", b, n0)
            lots = [[b, n0, px(b)]]


def build_book(seed: int = SEED, n_taxpayers: int = N_TAXPAYERS,
               n_days: int = N_DAYS, n_secs: int = N_SECURITIES) -> Book:
    market = build_market(seed, n_secs=n_secs, n_days=n_days)
    rng = random.Random(seed + 1)
    trades: list[Trade] = []
    sales: list[Sale] = []
    seq = [0]
    names = sorted(market.prices)
    for t in range(n_taxpayers):
        for sec in rng.sample(names, SECURITIES_PER_TAXPAYER):
            _script(t, sec, market, rng, n_days, trades, sales, seq)
    trades.sort(key=lambda x: x.seq)
    sales.sort(key=lambda x: x.seq)
    return Book(seed=seed, market=market, trades=trades, sales=sales)


def book_stats(book: Book) -> dict:
    buys = [t for t in book.trades if t.side == "buy"]
    sells = [t for t in book.trades if t.side == "sell"]
    losses = [s for s in book.sales if s.label_gain < 0]
    classes = {}
    for name in book.classes:
        rows = [s for s in book.sales if s.cls == name]
        classes[name] = {
            "sales": len(rows),
            "loss_sales": sum(1 for s in rows if s.label_gain < 0),
            "window_shares": sum(s.window_shares for s in rows),
        }
    return {
        "taxpayers": N_TAXPAYERS if book.seed == SEED else len({t.taxpayer for t in book.trades}),
        "securities": len(book.market.prices),
        "days": len(book.market.dates),
        "start": book.market.dates[0].isoformat(),
        "end": book.market.dates[-1].isoformat(),
        "trades": len(book.trades),
        "buys": len(buys),
        "sells": len(sells),
        "shares_bought": sum(t.shares for t in buys),
        "shares_sold": sum(t.shares for t in sells),
        "sell_value_cents": sum(t.shares * t.price for t in sells),
        "loss_sales": len(losses),
        "loss_cents": -sum(s.label_gain for s in losses),
        "gain_cents": sum(s.label_gain for s in book.sales if s.label_gain > 0),
        "classes": classes,
    }
