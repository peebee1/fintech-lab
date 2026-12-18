"""Synthetic book determinism, invariants and labeled data."""

from __future__ import annotations

from pathlib import Path

from avails import calendar as cal
from avails.book import book_stats, build_book, check_groups
from avails.rules import ALL_TYPES, CHECK_TYPES, LARGE_DEPOSIT_CENTS


def test_book_is_deterministic_for_a_seed(small_book):
    again = build_book(seed=7, n_accounts=40, n_deposits=240, days=20)
    assert again.deposits == small_book.deposits and again.accounts == small_book.accounts
    other = build_book(seed=8, n_accounts=40, n_deposits=240, days=20)
    assert other.deposits != small_book.deposits


def test_book_deposit_and_account_invariants(small_book):
    assert len(small_book.accounts) == 40 and len(small_book.deposits) == 240
    accounts = small_book.account_map()
    for d in small_book.deposits:
        assert d.kind in ALL_TYPES and d.amount_cents > 0
        assert d.banking_day >= d.day and cal.is_business_day(d.banking_day)
        assert accounts[d.account_id].open_date <= d.day
        if d.kind in CHECK_TYPES and d.returns:
            assert 1 <= d.return_day <= 6 and 0 <= d.intent_day <= 10
        else:
            assert not d.returns and d.return_day == 0
    assert [d.id for d in small_book.deposits] == list(range(1, 241))


def test_book_stats_agree_with_the_deposits(small_book):
    stats = book_stats(small_book)
    checks = [d for d in small_book.deposits if d.kind in CHECK_TYPES]
    returned = [d for d in checks if d.returns]
    assert stats["deposits"] == len(small_book.deposits)
    assert stats["deposit_cents"] == sum(d.amount_cents for d in small_book.deposits)
    assert stats["check_deposits"] == len(checks) and stats["check_cents"] == sum(d.amount_cents for d in checks)
    assert stats["returned_checks"] == len(returned) and stats["returned_cents"] == sum(d.amount_cents for d in returned)
    assert sum(r["deposits"] for r in stats["by_kind"].values()) == len(small_book.deposits)
    assert sum(r["cents"] for r in stats["by_kind"].values()) == stats["deposit_cents"]
    groups = check_groups(small_book)
    over = sum(1 for items in groups.values() if sum(d.amount_cents for d in items) > LARGE_DEPOSIT_CENTS)
    assert stats["check_groups"] == len(groups) and stats["groups_over_6725"] == over
    assert sum(stats["accounts_by_tier"].values()) == len(small_book.accounts)


def test_book_never_reads_the_clock():
    package = Path(__file__).resolve().parents[1] / "avails"
    source = "\n".join(p.read_text(encoding="utf-8") for p in package.glob("*.py"))
    assert "datetime.now" not in source and "date.today" not in source and "time.time" not in source
