"""The Regulation CC availability schedule as a pure function of a check group.

A group is one customer's check deposits on one banking day, because the $275
next-day allowance and the $6,725 large-deposit cap are daily aggregates. Dollar
amounts are the 12 CFR 229.11(c) values in effect from July 1, 2025.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

FIRST_DAY_CENTS = 27_500
LARGE_DEPOSIT_CENTS = 672_500
NEW_ACCOUNT_DAYS = 30
NEW_ACCOUNT_EXCESS_DAY = 9
NOTICE_TOLERANCE_CENTS = 100
EXTENSION_LOCAL = 5
EXTENSION_NONLOCAL = 6
NEXT_DAY_CHECK_TYPES = frozenset({"official_check", "on_us_check"})
CHECK_TYPES = NEXT_DAY_CHECK_TYPES | {"local_check", "nonlocal_check"}
NON_CHECK_TYPES = frozenset({"cash_teller", "electronic"})
ALL_TYPES = CHECK_TYPES | NON_CHECK_TYPES


@dataclass(frozen=True)
class CheckItem:
    id: int
    kind: str
    amount_cents: int


def subtract_months(day: date, months: int) -> date:
    year, month = day.year, day.month - months
    while month <= 0:
        month += 12
        year -= 1
    for candidate in (day.day, 30, 29, 28):
        try:
            return date(year, month, candidate)
        except ValueError:
            continue
    raise ValueError(f"cannot subtract {months} months from {day}")


def is_new_account(open_date: date, day: date) -> bool:
    """12 CFR 229.13(a)(2): the first 30 calendar days after the account opens."""
    age = (day - open_date).days
    return 0 <= age < NEW_ACCOUNT_DAYS


def negative_days(account, day: date) -> tuple[int, int]:
    """Negative days, and negative days of $6,725 or more, in the prior 6 months."""
    start = subtract_months(day, 6)
    any_days = big_days = 0
    for when, deficit_cents in account.negative_days:
        if start <= when < day:
            any_days += 1
            if deficit_cents >= LARGE_DEPOSIT_CENTS:
                big_days += 1
    return any_days, big_days


def overdraft_eligible(account, day: date) -> bool:
    """12 CFR 229.13(d): 6 negative days, or 2 of $6,725 or more, in 6 months."""
    any_days, big_days = negative_days(account, day)
    return any_days >= 6 or big_days >= 2


def screen_signal(account, day: date) -> bool:
    """Observable facts on the account record; never the incoming check's return flag."""
    any_days, _ = negative_days(account, day)
    return account.prior_returns_12m > 0 or any_days >= 2


def split_cents(total: int, weights: list[int]) -> list[int]:
    """Split integer cents across weights so the parts sum to total exactly."""
    if not weights:
        return []
    if total <= 0:
        return [0] * len(weights)
    weight_sum = sum(weights)
    if weight_sum <= 0:
        raise ValueError("weights must carry positive total")
    raw = [total * w / weight_sum for w in weights]
    parts = [int(x) for x in raw]
    order = sorted(range(len(weights)), key=lambda i: (-(raw[i] - parts[i]), i))
    for i in order[: total - sum(parts)]:
        parts[i] += 1
    return parts


def _extension_day(kind: str) -> int:
    """Extended date for a check in an exception group under 229.13(h)(2), (4).

    Local checks: base day 2 + 5 = 7. Nonlocal: day 5 + 6 = 11. An on-us branch
    check under 229.10(c)(1)(vi) gets one extra business day, day 2. Other next-day
    check types in the excess map to day 7, the local path of 229.13(h)(2).
    """
    if kind == "nonlocal_check":
        return 11
    if kind == "on_us_check":
        return 2
    return 7


def _merge(tranches: list[tuple[int, int]]) -> tuple[tuple[int, int], ...]:
    by_day: dict[int, int] = {}
    for day, amount in tranches:
        if amount:
            by_day[day] = by_day.get(day, 0) + amount
    return tuple(sorted(by_day.items()))


def group_schedule(
    items: list,
    *,
    new_account: bool,
    overdraft_eligible: bool = False,
    invoke_large: bool = False,
    invoke_overdraft: bool = False,
) -> tuple[dict[int, tuple[tuple[int, int], ...]], bool, str | None]:
    """Return (tranches by deposit id, notice required, invoked exception).

    The invoked exception is None, "large" (229.13(b)) or "overdraft" (229.13(d)).
    The new account rule (229.13(a)) is part of the base schedule and needs no
    229.13(g) exception notice.
    """
    for item in items:
        if item.kind not in CHECK_TYPES:
            raise ValueError(f"{item.kind!r} is not a check deposit type")
        if item.amount_cents <= 0:
            raise ValueError("check amounts must be positive")
    if not items:
        raise ValueError("a group needs at least one check")
    amounts = [item.amount_cents for item in items]
    total = sum(amounts)

    if invoke_overdraft and overdraft_eligible and not new_account:
        # 229.13(d): 229.10(c) and 229.12 do not apply. 229.13(h)(4) allows 5
        # extra business days local, 6 nonlocal and 1 for an on-us branch check.
        return {
            item.id: ((_extension_day(item.kind), item.amount_cents),)
            for item in items
        }, True, "overdraft"

    if new_account:
        # 229.13(a)(1): the first $6,725 of the day's check deposits next
        # business day, the excess by the ninth business day.
        protected = split_cents(min(total, LARGE_DEPOSIT_CENTS), amounts)
        excess = split_cents(max(0, total - LARGE_DEPOSIT_CENTS), amounts)
        return {
            item.id: _merge([(1, p), (NEW_ACCOUNT_EXCESS_DAY, e)])
            for item, p, e in zip(items, protected, excess)
        }, False, None

    invoke = invoke_large and total > LARGE_DEPOSIT_CENTS
    cap = LARGE_DEPOSIT_CENTS if invoke else total
    protected = split_cents(cap, amounts)
    excess = split_cents(total - cap, amounts)
    others = [i for i, item in enumerate(items) if item.kind not in NEXT_DAY_CHECK_TYPES]
    other_total = sum(protected[i] for i in others)
    allowance = min(FIRST_DAY_CENTS, other_total)
    allowance_parts = split_cents(allowance, [protected[i] for i in others]) if other_total else []
    allowance_by_index = dict(zip(others, allowance_parts))

    out: dict[int, tuple[tuple[int, int], ...]] = {}
    for index, item in enumerate(items):
        tranches: list[tuple[int, int]] = []
        if item.kind in NEXT_DAY_CHECK_TYPES:
            tranches.append((1, protected[index]))
        else:
            first = allowance_by_index.get(index, 0)
            tranches.append((1, first))
            tranches.append((2 if item.kind == "local_check" else 5, protected[index] - first))
        if excess[index] and invoke:
            # 229.13(h)(4): 5 extra days local, 6 nonlocal, 1 on-us; other
            # next-day check types in the excess are mapped to day 7.
            tranches.append((_extension_day(item.kind), excess[index]))
        out[item.id] = _merge(tranches)
    return out, invoke, ("large" if invoke else None)
