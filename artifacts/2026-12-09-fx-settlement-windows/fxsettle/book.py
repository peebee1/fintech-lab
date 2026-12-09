"""Deterministic FX desk book with settlement times attached to every trade.

Both legs are valued at mid in USD cents, so each trade nets to zero and every
dollar of funding need in the model is timing, not P&L. Payment times are a
desk batch per currency per day; receipt times are the counterparty's own batch
plus a processing lag, and they are exogenous: our policy can move our leg and
can never move theirs. That is what makes the policies comparable, because the
same trades, the same receipts and the same random draws are reused.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .windows import CURRENCIES, PD_CHOICES_BPS, closing, length, opening

SEED = 20261209
DAYS = 60
TRADES_PER_DAY = 40
COUNTERPARTIES = 14
MEDIAN_TICKET_CENTS = 150_000_000  # USD 1.5M

# (buy, sell, weight). We buy the first currency and pay the second.
PAIRS: tuple[tuple[str, str, int], ...] = (
    ("JPY", "USD", 26),
    ("USD", "INR", 22),
    ("EUR", "USD", 18),
    ("GBP", "USD", 14),
    ("JPY", "EUR", 10),
    ("USD", "GBP", 10),
)


@dataclass(frozen=True, slots=True)
class Trade:
    id: int
    day: int
    counterparty: str
    buy: str
    sell: str
    cents: int          # USD equivalent of one leg at mid
    pay_min: int        # our payment batch, minutes UTC
    recv_min: int       # expected receipt from the counterparty, minutes UTC
    open_buy: int
    close_buy: int
    open_sell: int
    close_sell: int

    @property
    def gap_min(self) -> int:
        """Minutes between our payment and their receipt under the raw schedule."""
        return max(0, self.recv_min - self.pay_min)


@dataclass(frozen=True, slots=True)
class Book:
    trades: tuple[Trade, ...]
    pd_bps: dict[str, int]
    days: int

    @property
    def notional_cents(self) -> int:
        return sum(t.cents for t in self.trades)

    @property
    def daily_notional_cents(self) -> int:
        return self.notional_cents // self.days


def build_book(
    seed: int = SEED,
    days: int = DAYS,
    per_day: int = TRADES_PER_DAY,
    counterparties: int = COUNTERPARTIES,
) -> Book:
    rng = random.Random(seed)
    names = [f"CP-{i:02d}" for i in range(1, counterparties + 1)]
    pd_bps = {name: rng.choice(PD_CHOICES_BPS) for name in names}

    # A counterparty runs its payments at a stable point in each currency window.
    # CURRENCIES is a tuple on purpose: iterating a set would reorder the random
    # draws between processes and the book would differ on every run.
    cp_frac = {
        (name, ccy): rng.uniform(0.05, 0.60)
        for name in names
        for ccy in CURRENCIES
    }

    weights = [w for _, _, w in PAIRS]
    mu = math.log(MEDIAN_TICKET_CENTS)
    trades: list[Trade] = []
    tid = 0
    for day in range(days):
        # The desk's own batch per currency, 10 to 40 percent into the window.
        our_frac = {
            ccy: rng.uniform(0.10, 0.40)
            for ccy in CURRENCIES
        }
        for _ in range(per_day):
            buy, sell, _w = rng.choices(PAIRS, weights=weights, k=1)[0]
            cents = int(round(rng.lognormvariate(mu, 0.9)))
            cents = max(15_000_000, min(cents, 1_200_000_000))
            name = rng.choice(names)
            lag = rng.randint(20, 80)
            pay_min = opening(sell) + int(our_frac[sell] * length(sell))
            recv_raw = opening(buy) + int(cp_frac[(name, buy)] * length(buy)) + lag
            recv_min = min(recv_raw, closing(buy))
            trades.append(
                Trade(
                    id=tid,
                    day=day,
                    counterparty=name,
                    buy=buy,
                    sell=sell,
                    cents=cents,
                    pay_min=pay_min,
                    recv_min=recv_min,
                    open_buy=opening(buy),
                    close_buy=closing(buy),
                    open_sell=opening(sell),
                    close_sell=closing(sell),
                )
            )
            tid += 1
    return Book(trades=tuple(trades), pd_bps=pd_bps, days=days)
