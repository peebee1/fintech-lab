"""Policies: compliance, return loss, exception notices and audit."""

from __future__ import annotations

from datetime import date

import pytest

from avails import calendar as cal
from avails.bench import measure
from avails.book import Account, Book, Deposit, book_stats, build_book
from avails.policies import audit_notices, base_requirements, build_plan
from avails.rules import LARGE_DEPOSIT_CENTS

BASE = date(2026, 1, 5)


def account(open_date=date(2024, 1, 2), negatives=(), prior=0):
    return Account(1, open_date, "prime", 1.0, prior, tuple(negatives))


def deposit(id=1, kind="local_check", amount=100_000, *, returns=False, return_day=0, intent_day=0):
    return Deposit(id, 1, BASE, 600, BASE, kind, amount, returns, return_day, intent_day)


def book_with(deposits, acct=None):
    return Book(0, BASE, (BASE,), (acct or account(),), tuple(deposits))


def row_for(book, name):
    base = base_requirements(book)
    plan = build_plan(book, base, name)
    total = sum(d * a for tranches in base.values() for d, a in tranches)
    return measure(plan, book, book_stats(book), total), plan, base


def test_blanket_five_breaches_a_local_check_exactly():
    row, plan, _ = row_for(book_with([deposit(amount=100_000)]), "blanket_five")
    assert plan.releases[1] == ((5, 100_000),)
    assert (row["breach_deposits"], row["breach_amount_cents"]) == (1, 100_000)
    assert row["late_cents_days"] == 27_500 + 3 * 100_000


def test_day_table_without_the_first_275_breaches_a_nonlocal_check():
    row, plan, _ = row_for(book_with([deposit(kind="nonlocal_check")]), "schedule_days_only")
    assert plan.releases[1] == ((5, 100_000),)
    assert row["breach_deposits"] == 1
    assert (row["breach_amount_cents"], row["late_cents_days"]) == (27_500, 4 * 27_500)


def test_legal_floor_has_no_breach_zero_excess_and_timed_loss():
    book = book_with([
        deposit(1, "local_check", 100_000), deposit(2, "nonlocal_check", 300_000),
        deposit(3, "official_check", 200_000), deposit(4, "cash_teller", 50_000),
        deposit(5, "electronic", 75_000),
    ])
    row, plan, base = row_for(book, "legal_floor")
    assert (row["breach_deposits"], row["late_cents_days"], row["excess_over_base_cents_days"]) == (0, 0, 0)
    assert row["held_cents_days"] == sum(d * a for tr in base.values() for d, a in tr)
    assert plan.releases == plan.required == base
    cases = [
        ("local_check", 4, 0, 100_000), ("local_check", 2, 0, 27_500),
        ("local_check", 2, 3, 0), ("nonlocal_check", 5, 0, 27_500),
    ]
    for kind, return_day, intent_day, expected in cases:
        book = book_with([deposit(kind=kind, returns=True, return_day=return_day, intent_day=intent_day)])
        lost, _, _ = row_for(book, "legal_floor")
        assert lost["return_loss_cents"] == expected, (kind, return_day, intent_day)


def test_next_day_all_loses_more_than_the_legal_floor():
    book = book_with([deposit(returns=True, return_day=2, intent_day=0)])
    legal, _, _ = row_for(book, "legal_floor")
    fast, _, _ = row_for(book, "next_day_all")
    assert (legal["return_loss_cents"], fast["return_loss_cents"]) == (27_500, 100_000)
    assert fast["breach_deposits"] == 0 and fast["excess_over_base_cents_days"] < 0


def test_exceptions_max_extends_and_notices_a_large_deposit():
    row, plan, _ = row_for(book_with([deposit(amount=1_000_000)]), "exceptions_max")
    assert plan.releases[1] == plan.required[1] == (
        (1, 27_500), (2, LARGE_DEPOSIT_CENTS - 27_500), (7, 1_000_000 - LARGE_DEPOSIT_CENTS)
    )
    assert (row["breach_deposits"], row["notice_violations"]) == (0, 0)
    assert (row["notices"], row["large_deposit_groups"]) == (1, 1)
    notice = plan.notices[0]
    assert notice["account_code"] == "0001"
    assert notice["deposit_date"] == notice["banking_day"] == notice["notice_date"] == "2026-01-05"
    assert notice["amount_delayed_cents"] == 1_000_000 - LARGE_DEPOSIT_CENTS
    assert "229.13(b)" in notice["reason"] and notice["available_on"] == "2026-01-14"


def test_overdraft_exception_saves_loss_and_screen_needs_a_signal():
    recent = [date(2025, 8, 1), date(2025, 8, 15), date(2025, 9, 1),
              date(2025, 9, 15), date(2025, 10, 1), date(2025, 10, 15)]
    acct = account(negatives=[(d, 5_000) for d in recent])
    dep = deposit(amount=1_000_000, returns=True, return_day=4, intent_day=0)
    book = book_with([dep], acct)
    legal, _, _ = row_for(book, "legal_floor")
    maxed, plan, _ = row_for(book, "exceptions_max")
    assert legal["return_loss_cents"] == 1_000_000 and maxed["return_loss_cents"] == 0
    assert maxed["breach_deposits"] == 0 and plan.releases[1] == ((7, 1_000_000),)
    assert maxed["notices"] == 1 and "229.13(d)" in plan.notices[0]["reason"]
    assert maxed["overdraft_groups"] == 1
    assert maxed["excess_over_base_cents_days"] > legal["excess_over_base_cents_days"]
    quiet = book_with([deposit(amount=1_000_000)])
    row, plan, base = row_for(quiet, "exceptions_screened")
    assert row["notices"] == 0 and plan.required == base and plan.releases == base
    row, plan, _ = row_for(book_with([deposit(amount=1_000_000)], account(prior=1)), "exceptions_screened")
    assert (row["notices"], row["large_deposit_groups"]) == (1, 1)


def test_notice_audit_binds_and_notices_are_complete():
    book = book_with([deposit(amount=1_000_000)])
    _, plan, base = row_for(book, "exceptions_max")
    assert audit_notices(plan, base) == 0
    plan.notices.clear()
    assert audit_notices(plan, base) == 1

    new = book_with([deposit(amount=1_000_000)], account(open_date=date(2026, 1, 2)))
    row, plan, base = row_for(new, "exceptions_max")
    assert row["notices"] == 0 and plan.required == base and row["notice_violations"] == 0
    assert base[1] == ((1, LARGE_DEPOSIT_CENTS), (9, 1_000_000 - LARGE_DEPOSIT_CENTS))

    real = build_book(seed=11, n_accounts=120, n_deposits=1200, days=60)
    base = base_requirements(real)
    plan = build_plan(real, base, "exceptions_max")
    accounts, deposits = real.account_map(), {d.id: d for d in real.deposits}
    assert plan.notices
    for notice in plan.notices:
        dep = deposits[notice["deposit_id"]]
        assert notice["account_code"] == f"{accounts[dep.account_id].id % 10_000:04d}"
        assert notice["banking_day"] == dep.banking_day.isoformat()
        assert notice["deposit_date"] == dep.day.isoformat()
        assert notice["notice_date"] <= dep.banking_day.isoformat()
        last = max(day for day, _ in plan.required[dep.id])
        assert notice["available_on"] == cal.add_business_days(dep.banking_day, last).isoformat()
        assert notice["amount_delayed_cents"] > 0 and "229.13" in notice["reason"]
    assert audit_notices(plan, base) == 0


def test_unknown_policy_is_rejected():
    book = book_with([deposit()])
    with pytest.raises(ValueError):
        build_plan(book, base_requirements(book), "do_nothing")
