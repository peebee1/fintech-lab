"""Seeded synthetic deposit book: accounts, deposits and hidden return outcomes.

Every policy is scored on the same draws, including the check's return flag and
the customer's intended use day, so a policy comparison moves release dates only.
No real customer, account or check data is used.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import date

from . import calendar as cal
from .rules import CHECK_TYPES, LARGE_DEPOSIT_CENTS, NEW_ACCOUNT_DAYS

SEED = 20261218
START = date(2026, 1, 5)
DAYS = 180
ACCOUNTS = 1_200
DEPOSITS = 18_000

KIND_WEIGHTS = (
    ("cash_teller", 0.10), ("electronic", 0.40), ("official_check", 0.02),
    ("on_us_check", 0.04), ("local_check", 0.24), ("nonlocal_check", 0.20),
)
AMOUNT_SHAPE = {  # median dollars, sigma, floor dollars, cap dollars
    "cash_teller": (450, 0.65, 20, 12_000), "electronic": (1_800, 1.00, 50, 60_000),
    "official_check": (1_500, 0.75, 100, 50_000), "on_us_check": (900, 0.90, 25, 30_000),
    "local_check": (1_200, 1.15, 25, 50_000), "nonlocal_check": (1_400, 1.15, 25, 50_000),
}
TIER_WEIGHTS = (("prime", 0.80), ("watch", 0.15), ("high", 0.05))
RETURN_RATE = {"prime": 0.005, "watch": 0.020, "high": 0.090}
NEGATIVE_RATE = {"prime": 0.004, "watch": 0.025, "high": 0.090}
NEGATIVE_MEDIAN = {"prime": 180, "watch": 400, "high": 1_200}
NEGATIVE_SIGMA = {"prime": 0.9, "watch": 1.1, "high": 1.3}
PRIOR_RETURN_RATE = {"prime": 0.01, "watch": 0.30, "high": 0.70}
RETURN_DAY_WEIGHTS = (0.10, 0.20, 0.22, 0.20, 0.15, 0.13)  # 1..6 business days
INTENT_DAY_WEIGHTS = (0.28, 0.20, 0.16, 0.11, 0.08, 0.05, 0.04, 0.03, 0.02, 0.02, 0.01)


@dataclass(frozen=True)
class Account:
    id: int
    open_date: date
    tier: str
    activity: float
    prior_returns_12m: int
    negative_days: tuple[tuple[date, int], ...]


@dataclass(frozen=True)
class Deposit:
    id: int
    account_id: int
    day: date
    minute: int
    banking_day: date
    kind: str
    amount_cents: int
    returns: bool
    return_day: int  # 1..6 business days after banking day if returned, else 0
    intent_day: int  # business days after banking day the customer wants the funds


@dataclass(frozen=True)
class Book:
    seed: int
    start: date
    banking_days: tuple[date, ...]
    accounts: tuple[Account, ...]
    deposits: tuple[Deposit, ...]

    def account_map(self) -> dict[int, Account]:
        return {account.id: account for account in self.accounts}


def _weighted(rng: random.Random, pairs) -> str:
    return rng.choices([name for name, _ in pairs], weights=[w for _, w in pairs], k=1)[0]


def _amount_cents(rng: random.Random, kind: str) -> int:
    median, sigma, floor, cap = AMOUNT_SHAPE[kind]
    value = rng.lognormvariate(math.log(median), sigma)
    return int(round(min(max(value, floor), cap) * 100))


def _deficit_cents(rng: random.Random, tier: str) -> int:
    value = rng.lognormvariate(math.log(NEGATIVE_MEDIAN[tier]), NEGATIVE_SIGMA[tier])
    return int(round(min(max(value, 35.0), 30_000.0) * 100))


def build_book(
    seed: int = SEED, *, n_accounts: int = ACCOUNTS, n_deposits: int = DEPOSITS,
    days: int = DAYS, start: date = START,
) -> Book:
    rng = random.Random(seed)
    horizon = cal.business_days_between(start, days)
    all_days = cal.business_days_between(date(2024, 1, 2), days + 420)
    pre_days = [d for d in all_days if d < start]
    new_slots = list(horizon[: max(1, (len(horizon) * 3) // 5)])
    history_days = [d for d in all_days if d <= horizon[-1]]

    accounts: list[Account] = []
    for account_id in range(1, n_accounts + 1):
        tier = _weighted(rng, TIER_WEIGHTS)
        open_date = (
            pre_days[rng.randrange(len(pre_days))]
            if rng.random() < 0.85 else new_slots[rng.randrange(len(new_slots))]
        )
        activity = min(max(rng.lognormvariate(0.0, 0.7), 0.2), 8.0)
        prior_returns = (
            rng.randint(1, 3) if rng.random() < PRIOR_RETURN_RATE[tier] else 0
        )
        negatives: list[tuple[date, int]] = []
        for cursor in history_days:
            if cursor >= open_date and rng.random() < NEGATIVE_RATE[tier]:
                negatives.append((cursor, _deficit_cents(rng, tier)))
        accounts.append(Account(
            account_id, open_date, tier, activity, prior_returns, tuple(negatives)
        ))

    day_counts = [0] * len(horizon)
    for _ in range(n_deposits):
        day_counts[rng.randrange(len(horizon))] += 1

    deposits: list[Deposit] = []
    next_id = 1
    for day, count in zip(horizon, day_counts):
        open_accounts = [a for a in accounts if a.open_date <= day]
        if not open_accounts or count == 0:
            continue
        picked = rng.choices(open_accounts, weights=[a.activity for a in open_accounts], k=count)
        for account in picked:
            minute = rng.randint(8 * 60, 18 * 60 - 1)
            kind = _weighted(rng, KIND_WEIGHTS)
            amount = _amount_cents(rng, kind)
            returns, return_day, intent_day = False, 0, 0
            if kind in CHECK_TYPES and rng.random() < RETURN_RATE[account.tier]:
                returns = True
                return_day = rng.choices(range(1, 7), weights=RETURN_DAY_WEIGHTS, k=1)[0]
                intent_day = rng.choices(range(0, 11), weights=INTENT_DAY_WEIGHTS, k=1)[0]
            deposits.append(Deposit(
                next_id, account.id, day, minute, cal.banking_day(day, minute), kind,
                amount, returns, return_day, intent_day,
            ))
            next_id += 1
    return Book(seed, start, horizon, tuple(accounts), tuple(deposits))


def check_groups(book: Book) -> dict[tuple[int, date], list[Deposit]]:
    groups: dict[tuple[int, date], list[Deposit]] = {}
    for deposit in book.deposits:
        if deposit.kind in CHECK_TYPES:
            groups.setdefault((deposit.account_id, deposit.banking_day), []).append(deposit)
    return groups


def book_stats(book: Book) -> dict:
    by_kind: dict[str, dict[str, int]] = {}
    for deposit in book.deposits:
        row = by_kind.setdefault(deposit.kind, {"deposits": 0, "cents": 0})
        row["deposits"] += 1
        row["cents"] += deposit.amount_cents
    checks = [d for d in book.deposits if d.kind in CHECK_TYPES]
    returned = [d for d in checks if d.returns]
    groups = check_groups(book)
    accounts = book.account_map()
    return {
        "accounts": len(book.accounts),
        "banking_days": len(book.banking_days),
        "first_banking_day": book.banking_days[0].isoformat(),
        "last_banking_day": book.banking_days[-1].isoformat(),
        "deposits": len(book.deposits),
        "deposit_cents": sum(d.amount_cents for d in book.deposits),
        "check_deposits": len(checks),
        "check_cents": sum(d.amount_cents for d in checks),
        "returned_checks": len(returned),
        "returned_cents": sum(d.amount_cents for d in returned),
        "check_groups": len(groups),
        "groups_over_6725": sum(
            1 for items in groups.values() if sum(d.amount_cents for d in items) > LARGE_DEPOSIT_CENTS
        ),
        "new_account_groups": sum(
            1 for (aid, day) in groups
            if 0 <= (day - accounts[aid].open_date).days < NEW_ACCOUNT_DAYS
        ),
        "by_kind": dict(sorted(by_kind.items())),
        "accounts_by_tier": {
            tier: sum(1 for a in book.accounts if a.tier == tier)
            for tier in ("prime", "watch", "high")
        },
    }
