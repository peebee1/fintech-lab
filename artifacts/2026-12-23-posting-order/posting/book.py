"""Synthetic checking account book. No real customer data.

One book of presented items: paychecks, rent, recurring bills, card purchases,
cash withdrawals and occasional repairs. Every account is a deterministic draw
from the seed. Each item carries the day it was presented and a sequence number
for arrival order, so posting policies can reorder the same day's debits.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

SEED = 20261223
DAYS = 120
N_ACCOUNTS = 1200

BILL_TYPES = (
    ("phone", 4500, 9500),
    ("insurance", 6000, 22000),
    ("internet", 5000, 8000),
    ("utility", 8000, 26000),
    ("streaming", 999, 1999),
    ("loan", 15000, 45000),
)
CYCLES = ("biweekly", "weekly", "monthly", "gig")
CYCLE_WEIGHTS = (55, 20, 13, 12)
CARD_LAMBDA = 1.6
RENT_RANGE = (0.24, 0.30)
OPENING_MEDIAN = 200000
OPENING_SIGMA = 1.0


@dataclass(frozen=True)
class Item:
    day: int
    seq: int
    kind: str  # "credit" or "debit"
    cents: int
    label: str


@dataclass
class Account:
    id: str
    opening: int
    monthly_income: int
    items: list[Item]


@dataclass
class Book:
    seed: int
    days: int
    accounts: list[Account]


def lognormal_cents(rng: random.Random, median_cents: float, sigma: float) -> int:
    return int(round(median_cents * math.exp(rng.gauss(0.0, sigma))))


def poisson(rng: random.Random, lam: float) -> int:
    limit = math.exp(-lam)
    k, p = 0, 1.0
    while True:
        k += 1
        p *= rng.random()
        if p <= limit:
            return k - 1


def card_amount(rng: random.Random) -> int:
    r = rng.random()
    if r < 0.86:
        return max(130, min(lognormal_cents(rng, 850, 0.65), 3900))
    if r < 0.97:
        return max(1950, min(lognormal_cents(rng, 5525, 0.5), 16250))
    return max(9750, min(lognormal_cents(rng, 20800, 0.45), 78000))


def build_account(rng: random.Random, index: int, days: int) -> Account:
    income = lognormal_cents(rng, 340000, 0.42)
    opening = min(lognormal_cents(rng, OPENING_MEDIAN, OPENING_SIGMA), 300000)
    cycle = rng.choices(CYCLES, weights=CYCLE_WEIGHTS)[0]
    items: list[Item] = []
    seq = 0

    def add(day: int, kind: str, cents: int, label: str) -> None:
        nonlocal seq
        seq += 1
        items.append(Item(day, seq, kind, cents, label))

    if cycle == "biweekly":
        amount, start = income * 12 // 26, rng.randrange(0, 14)
        for day in range(start, days, 14):
            add(day, "credit", amount, "paycheck")
    elif cycle == "weekly":
        amount, start = income * 12 // 52, rng.randrange(0, 7)
        for day in range(start, days, 7):
            add(day, "credit", amount, "paycheck")
    elif cycle == "monthly":
        start = rng.randrange(0, 28)
        for day in range(start, days, 30):
            add(day, "credit", income, "paycheck")
    else:
        day = rng.randrange(0, 8)
        while day < days:
            add(day, "credit", lognormal_cents(rng, income / 3.2, 0.45), "gig")
            day += rng.randint(5, 16)

    rent_day = rng.choice((1, 2, 3))
    rent = int(income * rng.uniform(*RENT_RANGE))
    for period in range(0, days, 30):
        if period + rent_day < days:
            add(period + rent_day, "debit", rent, "rent")

    for _ in range(rng.randint(2, 4)):
        label, low, high = rng.choice(BILL_TYPES)
        amount = rng.randrange(low, high + 1)
        day0 = rng.randint(4, 27)
        for period in range(0, days, 30):
            if period + day0 < days:
                add(period + day0, "debit", amount, label)

    for day in range(days):
        for _ in range(poisson(rng, CARD_LAMBDA)):
            add(day, "debit", card_amount(rng), "card")
        if rng.random() < 0.015:
            add(day, "debit", rng.choice((4000, 6000, 10000, 20000)), "atm")

    if rng.random() < 0.35:
        amount = min(lognormal_cents(rng, 42000, 0.6), 250000)
        add(rng.randrange(days), "debit", amount, "repair")

    items.sort(key=lambda item: (item.day, item.seq))
    return Account(f"A{index + 1:04d}", opening, income, items)


def build_book(seed: int = SEED, n_accounts: int = N_ACCOUNTS, days: int = DAYS) -> Book:
    rng = random.Random(seed)
    accounts = [build_account(rng, index, days) for index in range(n_accounts)]
    return Book(seed=seed, days=days, accounts=accounts)


def book_stats(book: Book) -> dict:
    credits = debits = 0
    credit_count = debit_count = 0
    labels: dict[str, int] = {}
    openings = []
    for account in book.accounts:
        openings.append(account.opening)
        for item in account.items:
            labels[item.label] = labels.get(item.label, 0) + 1
            if item.kind == "credit":
                credits += item.cents
                credit_count += 1
            else:
                debits += item.cents
                debit_count += 1
    ordered = sorted(openings)
    median = ordered[len(ordered) // 2] if ordered else 0
    return {
        "accounts": len(book.accounts),
        "days": book.days,
        "items": credit_count + debit_count,
        "credits": credit_count,
        "debits": debit_count,
        "credit_cents": credits,
        "debit_cents": debits,
        "opening_cents": sum(openings),
        "median_opening_cents": median,
        "labels": dict(sorted(labels.items())),
        "days_per_item": round((credit_count + debit_count) / max(len(book.accounts) * book.days, 1), 2),
        "monthly_income_cents": sum(a.monthly_income for a in book.accounts) // max(len(book.accounts), 1),
    }
