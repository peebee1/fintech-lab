"""Synthetic weekly payroll book with garnishment orders. No real worker data.

2,500 workers, 52 weekly paychecks, garnishment orders on about one worker in
twelve. Wages are hourly and
hours are full time, part time or variable. Each worker may have a 401(k)
deferral and a health premium, both voluntary and therefore added back when
disposable earnings are computed. Orders are either a consumer debt
garnishment (a balance and a weekly request) or a support order (an ongoing
weekly request), and a worker can carry more than one.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .rules import MIN_WAGE_CENTS, payroll

SEED = 20261228
WEEKS = 52
N_WORKERS = 2500

WAGE_BANDS = (
    (725, 1000, 18),
    (1000, 1500, 27),
    (1500, 2200, 25),
    (2200, 3500, 20),
    (3500, 6000, 10),
)
HOUR_MODES = (("full", 68), ("part", 20), ("var", 12))
DEFERRAL_BPS = (0, 0, 0, 200, 300, 400, 500, 600, 800)
ORDER_MIX = (("none", 915), ("creditor", 50), ("support", 20), ("both", 15))


@dataclass(frozen=True)
class Check:
    week: int
    hours: int
    gross_cents: int
    pretax_401k_cents: int
    health_cents: int
    fica_cents: int
    fit_cents: int
    disposable_cents: int
    net_cents: int


@dataclass(frozen=True)
class Order:
    seq: int
    kind: str  # "creditor" or "support"
    start_week: int
    weekly_bps: int
    weekly_cents: int
    balance_cents: int  # -1 for an ongoing support order
    supports_other: bool = False
    arrears: bool = False

    def requested_cents(self, disposable_cents: int) -> int:
        if self.weekly_bps:
            return disposable_cents * self.weekly_bps // 10000
        return self.weekly_cents


@dataclass(frozen=True)
class Worker:
    id: str
    wage_cents: int
    hours_mode: str
    base_hours: int
    deferral_bps: int
    health_cents: int
    checks: tuple[Check, ...]
    orders: tuple[Order, ...]


@dataclass(frozen=True)
class Book:
    seed: int
    weeks: int
    workers: tuple[Worker, ...]


def lognormal_cents(rng: random.Random, median_cents: float, sigma: float) -> int:
    return int(round(median_cents * rng.gauss(0.0, sigma)))


def draw_wage(rng: random.Random) -> int:
    lo, hi, _ = rng.choices(WAGE_BANDS, weights=[w[2] for w in WAGE_BANDS])[0]
    return rng.randrange(lo, hi + 1, 5)


def draw_order_fields(rng: random.Random, kind: str) -> tuple[int, int]:
    """A weekly request, either a percentage of disposable earnings or a fixed amount."""
    if kind == "creditor":
        if rng.random() < 0.60:
            return rng.randrange(1500, 3501, 100), 0
        return 0, rng.randrange(6000, 45001, 500)
    if rng.random() < 0.55:
        return rng.randrange(1800, 5501, 100), 0
    return 0, rng.randrange(12000, 60001, 500)


def build_orders(rng: random.Random, weeks: int) -> tuple[Order, ...]:
    category = rng.choices([c for c, _ in ORDER_MIX], weights=[w for _, w in ORDER_MIX])[0]
    raw: list[dict] = []
    if category in ("creditor", "both"):
        count = 1 if category == "both" else rng.choices((1, 2), weights=(80, 20))[0]
        for _ in range(count):
            bps, cents = draw_order_fields(rng, "creditor")
            balance = max(30000, min(2500000, lognormal_cents(rng, 350000, 0.7)))
            raw.append({"kind": "creditor", "start_week": rng.randint(0, min(38, max(0, weeks - 1))),
                        "weekly_bps": bps, "weekly_cents": cents, "balance_cents": balance})
    if category in ("support", "both"):
        bps, cents = draw_order_fields(rng, "support")
        raw.append({"kind": "support", "start_week": rng.randint(0, min(30, max(0, weeks - 1))),
                    "weekly_bps": bps, "weekly_cents": cents, "balance_cents": -1,
                    "supports_other": rng.random() < 0.45, "arrears": rng.random() < 0.15})
    rng.shuffle(raw)
    raw.sort(key=lambda o: o["start_week"])
    return tuple(
        Order(seq, o["kind"], o["start_week"], o["weekly_bps"], o["weekly_cents"],
              o["balance_cents"], o.get("supports_other", False), o.get("arrears", False))
        for seq, o in enumerate(raw)
    )


def build_worker(rng: random.Random, index: int, weeks: int) -> Worker:
    wage = draw_wage(rng)
    mode = rng.choices([m for m, _ in HOUR_MODES], weights=[w for _, w in HOUR_MODES])[0]
    base_hours = 40 if mode == "full" else (rng.randrange(16, 33, 2) if mode == "part" else 0)
    deferral = rng.choice(DEFERRAL_BPS) if rng.random() < 0.45 else 0
    health = rng.randrange(2000, 15001, 500) if rng.random() < 0.60 else 0

    checks: list[Check] = []
    for week in range(weeks):
        if mode == "full":
            hours = 40
        elif mode == "part":
            hours = base_hours
        else:
            hours = rng.randrange(6, 41)
        gross = wage * hours
        pretax = gross * deferral // 10000
        premium = min(health, gross // 4)
        pay = payroll(gross, pretax, premium)
        checks.append(
            Check(week, hours, gross, pretax, premium, pay["fica_cents"], pay["fit_cents"],
                  pay["disposable_cents"], pay["net_cents"])
        )

    return Worker(f"W{index + 1:04d}", wage, mode, base_hours, deferral, health,
                  tuple(checks), build_orders(rng, weeks))


def build_book(seed: int = SEED, n_workers: int = N_WORKERS, weeks: int = WEEKS) -> Book:
    rng = random.Random(seed)
    workers = tuple(build_worker(rng, index, weeks) for index in range(n_workers))
    return Book(seed=seed, weeks=weeks, workers=workers)


def quantile(values: list[int], q: float) -> int:
    """Nearest rank quantile."""
    if not values:
        return 0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1))
    return ordered[index]


def book_stats(book: Book) -> dict:
    workers = book.workers
    gross = disposable = net = 0
    checks = 0
    wage_shares: list[int] = []
    net_shares: list[int] = []
    creditor_workers = support_workers = both_workers = 0
    creditor_orders = support_orders = multi_creditor_workers = 0
    for worker in workers:
        kinds = [o.kind for o in worker.orders]
        if "creditor" in kinds:
            creditor_workers += 1
            creditor_orders += kinds.count("creditor")
            if kinds.count("creditor") > 1:
                multi_creditor_workers += 1
        if "support" in kinds:
            support_workers += 1
            support_orders += kinds.count("support")
        if "creditor" in kinds and "support" in kinds:
            both_workers += 1
        for check in worker.checks:
            checks += 1
            gross += check.gross_cents
            disposable += check.disposable_cents
            net += check.net_cents
            wage_shares.append(check.disposable_cents * 10000 // check.gross_cents)
            net_shares.append(check.net_cents * 10000 // check.disposable_cents)
    return {
        "workers": len(workers),
        "weeks": book.weeks,
        "checks": checks,
        "gross_cents": gross,
        "disposable_cents": disposable,
        "net_cents": net,
        "median_disposable_share_bp": quantile(wage_shares, 0.5),
        "median_net_share_bp": quantile(net_shares, 0.5),
        "median_gross_cents": quantile([c.gross_cents for w in workers for c in w.checks], 0.5),
        "median_disposable_cents": quantile([c.disposable_cents for w in workers for c in w.checks], 0.5),
        "min_wage_cents": MIN_WAGE_CENTS,
        "floor_cents": 30 * MIN_WAGE_CENTS,
        "creditor_workers": creditor_workers,
        "support_workers": support_workers,
        "both_workers": both_workers,
        "creditor_orders": creditor_orders,
        "support_orders": support_orders,
        "multi_creditor_workers": multi_creditor_workers,
    }
