"""Synthetic daily price paths, 24 securities over 36 months of business days."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta

N_SECURITIES = 24
N_DAYS = 756
START = date(2023, 1, 3)


@dataclass(frozen=True)
class Market:
    dates: list[date]
    prices: dict[str, list[int]]

    def price(self, sec: str, day: int) -> int:
        return self.prices[sec][day]


def business_days(n: int, start: date = START) -> list[date]:
    out: list[date] = []
    cursor = start
    while len(out) < n:
        if cursor.weekday() < 5:
            out.append(cursor)
        cursor += timedelta(days=1)
    return out


def build_market(seed: int, n_secs: int = N_SECURITIES, n_days: int = N_DAYS) -> Market:
    """One seeded random walk per security, prices in integer cents."""
    rng = random.Random(seed)
    dates = business_days(n_days)
    prices: dict[str, list[int]] = {}
    for i in range(n_secs):
        name = f"SYN{i + 1:02d}"
        price = rng.randint(2000, 18000)
        drift = rng.uniform(-0.0002, 0.0003)
        vol = rng.uniform(0.010, 0.020)
        path = [price]
        for _ in range(n_days - 1):
            price = max(100, int(round(price * (1.0 + drift + vol * rng.gauss(0.0, 1.0)))))
            path.append(price)
        prices[name] = path
    return Market(dates=dates, prices=prices)
