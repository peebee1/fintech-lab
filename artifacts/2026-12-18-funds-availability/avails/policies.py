"""Availability policies scored against the Regulation CC schedule.

A policy maps every deposit to (business_day_offset, cents) releases. Compliance
is always measured against the legal requirement: when a policy invokes a
229.13(b)-(e) exception, the extended date is the requirement and every extended
deposit needs a 229.13(g) notice.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import calendar as cal
from .book import Book, check_groups
from .rules import (
    CHECK_TYPES, LARGE_DEPOSIT_CENTS, NEXT_DAY_CHECK_TYPES, NOTICE_TOLERANCE_CENTS,
    group_schedule, is_new_account, overdraft_eligible, screen_signal,
)

POLICY_NAMES = (
    "next_day_all", "blanket_five", "schedule_days_only", "legal_floor",
    "exceptions_max", "exceptions_screened", "exceptions_oracle",
)
POLICY_TEXT = {
    "next_day_all": (
        "Release everything next day",
        "Every deposit available the next business day: legal, and the bank eats every return.",
    ),
    "blanket_five": (
        "Hold every check five business days",
        "Cash and electronic next day, every check released on day 5 regardless of type or amount.",
    ),
    "schedule_days_only": (
        "Day table without the $275 rule",
        "Local checks day 2, nonlocal day 5, official checks day 1; no first-$275 next-day tranche.",
    ),
    "legal_floor": (
        "Legal floor",
        "Release every tranche on its Regulation CC date, including the first $275 and new accounts.",
    ),
    "exceptions_max": (
        "Legal floor + every exception to the maximum",
        "Invoke 229.13(b) large deposits and 229.13(d) repeated overdrafts on every eligible customer-day, with notices.",
    ),
    "exceptions_screened": (
        "Legal floor + screened exceptions",
        "Invoke the same exceptions only where an observable signal is on the account record: a prior return or two negative days.",
    ),
    "exceptions_oracle": (
        "Legal floor + return-aware ceiling",
        "Invoke an exception only on eligible groups that actually contain a returned check; not implementable, bounds the saving.",
    ),
}


@dataclass
class Plan:
    name: str
    releases: dict[int, tuple[tuple[int, int], ...]]
    required: dict[int, tuple[tuple[int, int], ...]]
    notices: list[dict] = field(default_factory=list)
    notice_violations: int = 0
    large_deposit_groups: int = 0
    overdraft_groups: int = 0


def _cum(tranches, day: int) -> int:
    return sum(amount for offset, amount in tranches if offset <= day)


def delayed_cents(base, extended) -> int:
    """Peak amount whose required availability moved later under an exception."""
    last = max([0] + [d for d, _ in base] + [d for d, _ in extended])
    return max((_cum(base, d) - _cum(extended, d) for d in range(1, last + 1)), default=0)


def audit_notices(plan: Plan, base: dict) -> int:
    """Deposits whose legal date moved under an exception without a notice."""
    extended = {
        dep_id for dep_id, tranches in plan.required.items()
        if delayed_cents(base[dep_id], tranches) > NOTICE_TOLERANCE_CENTS
    }
    return len(extended - {notice["deposit_id"] for notice in plan.notices})


def base_requirements(book: Book) -> dict[int, tuple[tuple[int, int], ...]]:
    accounts = book.account_map()
    out: dict[int, tuple[tuple[int, int], ...]] = {
        d.id: ((1, d.amount_cents),) for d in book.deposits if d.kind not in CHECK_TYPES
    }
    for (account_id, day), items in check_groups(book).items():
        tranches, _, _ = group_schedule(
            items, new_account=is_new_account(accounts[account_id].open_date, day),
            overdraft_eligible=False, invoke_large=False, invoke_overdraft=False,
        )
        out.update(tranches)
    return out


def _simple_plan(book: Book, base: dict, name: str) -> Plan:
    releases: dict[int, tuple[tuple[int, int], ...]] = {}
    for d in book.deposits:
        amount = d.amount_cents
        if d.kind not in CHECK_TYPES or name in ("next_day_all", "legal_floor"):
            releases[d.id] = base[d.id] if name == "legal_floor" else ((1, amount),)
        elif name == "blanket_five":
            releases[d.id] = ((5, amount),)
        else:
            day = 1 if d.kind in NEXT_DAY_CHECK_TYPES else (2 if d.kind == "local_check" else 5)
            releases[d.id] = ((day, amount),)
    return Plan(name, releases, dict(base))


def _exception_plan(book: Book, base: dict, name: str) -> Plan:
    accounts = book.account_map()
    releases: dict[int, tuple[tuple[int, int], ...]] = {
        d.id: ((1, d.amount_cents),) for d in book.deposits if d.kind not in CHECK_TYPES
    }
    required = dict(releases)
    plan = Plan(name, releases, required)
    for (account_id, bday), items in check_groups(book).items():
        account = accounts[account_id]
        total = sum(d.amount_cents for d in items)
        new_account = is_new_account(account.open_date, bday)
        od = overdraft_eligible(account, bday) if not new_account else False
        invoke_overdraft = invoke_large = False
        if not new_account:
            if name == "exceptions_max":
                invoke_overdraft, invoke_large = od, (not od and total > LARGE_DEPOSIT_CENTS)
            elif name == "exceptions_screened" and screen_signal(account, bday):
                invoke_overdraft, invoke_large = od, (not od and total > LARGE_DEPOSIT_CENTS)
            elif name == "exceptions_oracle" and any(d.returns for d in items):
                invoke_overdraft, invoke_large = od, (not od and total > LARGE_DEPOSIT_CENTS)
            elif name not in ("exceptions_max", "exceptions_screened", "exceptions_oracle"):
                raise ValueError(name)
        tranches, notice_flag, invoked = group_schedule(
            items, new_account=new_account, overdraft_eligible=od,
            invoke_large=invoke_large, invoke_overdraft=invoke_overdraft,
        )
        required.update(tranches)
        releases.update(tranches)
        if invoked == "large":
            plan.large_deposit_groups += 1
        elif invoked == "overdraft":
            plan.overdraft_groups += 1
        if not notice_flag:
            continue
        for item in items:
            moved = delayed_cents(base[item.id], tranches[item.id])
            if moved <= NOTICE_TOLERANCE_CENTS:
                continue
            reason = (
                "repeated overdrafts, 12 CFR 229.13(d)" if invoked == "overdraft"
                else "large deposit, 12 CFR 229.13(b)"
            )
            plan.notices.append({
                "deposit_id": item.id,
                "account_code": f"{account_id % 10_000:04d}",
                "deposit_date": item.day.isoformat(),
                "banking_day": bday.isoformat(),
                "amount_delayed_cents": moved,
                "reason": reason,
                "available_on": cal.add_business_days(
                    bday, max(day for day, _ in tranches[item.id])
                ).isoformat(),
                "notice_date": bday.isoformat(),
            })
    plan.notice_violations = audit_notices(plan, base)
    return plan


def build_plan(book: Book, base: dict, name: str) -> Plan:
    if name not in POLICY_NAMES:
        raise ValueError(f"unknown policy {name!r}")
    if name in {"exceptions_max", "exceptions_screened", "exceptions_oracle"}:
        return _exception_plan(book, base, name)
    return _simple_plan(book, base, name)
