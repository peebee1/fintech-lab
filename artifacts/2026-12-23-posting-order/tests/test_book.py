"""The book is deterministic, sorted, and fully synthetic."""

from __future__ import annotations

from posting.book import DAYS, N_ACCOUNTS, build_book, book_stats


def test_book_is_deterministic():
    one = build_book(seed=7, n_accounts=12, days=45)
    two = build_book(seed=7, n_accounts=12, days=45)
    assert [[(i.day, i.seq, i.kind, i.cents, i.label) for i in a.items] for a in one.accounts] == [
        [(i.day, i.seq, i.kind, i.cents, i.label) for i in a.items] for a in two.accounts
    ]


def test_different_seed_changes_the_book():
    one = build_book(seed=7, n_accounts=12, days=45)
    two = build_book(seed=8, n_accounts=12, days=45)
    assert [a.items for a in one.accounts] != [a.items for a in two.accounts]


def test_items_are_sorted_positive_and_inside_the_horizon(book):
    for account in book.accounts:
        keys = [(item.day, item.seq) for item in account.items]
        assert keys == sorted(keys)
        assert len({item.seq for item in account.items}) == len(account.items)
        assert all(0 <= item.day < 60 for item in account.items)
        assert all(item.cents > 0 for item in account.items)
        assert {item.kind for item in account.items} <= {"credit", "debit"}


def test_every_account_receives_income(book):
    for account in book.accounts:
        assert any(item.kind == "credit" and item.label in {"paycheck", "gig"} for item in account.items)


def test_book_stats_sum_to_the_items(book):
    stats = book_stats(book)
    credits = sum(i.cents for a in book.accounts for i in a.items if i.kind == "credit")
    debits = sum(i.cents for a in book.accounts for i in a.items if i.kind == "debit")
    assert stats["credit_cents"] == credits
    assert stats["debit_cents"] == debits
    assert stats["credits"] + stats["debits"] == stats["items"]
    assert stats["accounts"] == len(book.accounts)


def test_default_book_shape():
    assert DAYS == 120
    assert N_ACCOUNTS == 1200
