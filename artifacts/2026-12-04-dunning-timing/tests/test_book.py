"""The book has to be a fixed, dated, internally consistent set of charges."""

import pytest

from dunning.book import build_book
from dunning.model import DAYS_PER_MONTH


def test_book_is_deterministic():
    a = build_book(subscribers=400)
    b = build_book(subscribers=400)
    assert [(c.id, c.cause, c.success_day, c.amount_cents) for c in a.charges] == [
        (c.id, c.cause, c.success_day, c.amount_cents) for c in b.charges
    ]


def test_charge_ids_are_sequential(book):
    assert [c.id for c in book.charges] == list(range(len(book.charges)))


def test_every_charge_has_one_of_the_declared_causes(book):
    allowed = {"none", "insufficient_funds", "do_not_honor", "expired", "closed"}
    assert {c.cause for c in book.charges} <= allowed


def test_success_day_never_precedes_the_attempt(book):
    for charge in book.charges:
        if charge.success_day is None:
            continue
        assert charge.success_day >= charge.abs_day


def test_insufficient_funds_clears_on_a_payday(book):
    subs = book.by_id()
    for charge in book.charges:
        if charge.cause != "insufficient_funds":
            continue
        sub = subs[charge.sub]
        day_of_month = charge.success_day % DAYS_PER_MONTH + 1
        assert day_of_month == sub.payday_dom
        assert charge.success_day > charge.abs_day


def test_insufficient_funds_never_clears_more_than_two_paydays_out(book):
    for charge in book.charges:
        if charge.cause != "insufficient_funds":
            continue
        assert charge.success_day - charge.abs_day <= DAYS_PER_MONTH + 29


def test_do_not_honor_clears_inside_the_transient_window(book):
    for charge in book.charges:
        if charge.cause != "do_not_honor":
            continue
        assert 2 <= charge.success_day - charge.abs_day <= 9


def test_a_dead_card_is_billed_at_most_twice(book):
    counts: dict[int, int] = {}
    for charge in book.charges:
        if charge.cause == "expired":
            counts[charge.sub] = counts.get(charge.sub, 0) + 1
    assert counts, "the book has to contain expired cards for the class to exist"
    assert max(counts.values()) <= 2


def test_expired_cause_starts_at_the_expiry_day(book):
    subs = book.by_id()
    for charge in book.charges:
        sub = subs[charge.sub]
        if charge.abs_day < sub.expiry_day:
            assert charge.cause != "expired"
        if charge.cause == "expired":
            assert charge.abs_day >= sub.expiry_day


def test_hard_declines_take_precedence_over_soft_ones(book):
    subs = book.by_id()
    for charge in book.charges:
        if charge.abs_day >= subs[charge.sub].expiry_day:
            assert charge.cause in {"expired", "closed"}


def test_updater_fix_only_reaches_participating_issuers():
    book = build_book(subscribers=800)
    participants = {s.issuer for s in book.subscribers if s.updater_fix}
    from dunning.book import ISSUERS

    assert all(ISSUERS[name][2] for name in participants)


def test_coverage_swap_keeps_every_charge_identical():
    model = build_book(subscribers=600, coverage="model")
    swap = build_book(subscribers=600, coverage="swap")
    assert [(c.sub, c.abs_day, c.cause, c.success_day, c.amount_cents) for c in model.charges] == [
        (c.sub, c.abs_day, c.cause, c.success_day, c.amount_cents) for c in swap.charges
    ]
    assert [s.expiry_day for s in model.subscribers] == [s.expiry_day for s in swap.subscribers]


def test_coverage_swap_flips_the_reach():
    model = build_book(subscribers=600, coverage="model")
    swap = build_book(subscribers=600, coverage="swap")
    assert [s.updater_fix for s in model.subscribers] != [s.updater_fix for s in swap.subscribers]


def test_every_subscriber_appears_and_has_at_most_twelve_charges():
    book = build_book(subscribers=200)
    per_sub: dict[int, int] = {}
    for charge in book.charges:
        per_sub[charge.sub] = per_sub.get(charge.sub, 0) + 1
    assert set(per_sub) == {s.id for s in book.subscribers}
    assert max(per_sub.values()) <= 12


def test_book_totals_match_the_charges():
    book = build_book(subscribers=200)
    failed = [c for c in book.charges if c.cause != "none"]
    assert book.failed_cents() == sum(c.amount_cents for c in failed)
    assert len(book.failed) == len(failed)


def test_book_rejects_an_unknown_coverage_mode():
    with pytest.raises(ValueError):
        build_book(subscribers=10, coverage="guess")
