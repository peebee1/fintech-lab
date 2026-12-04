"""The ladder shapes, and the two things a ladder cannot do."""

import pytest

from dunning.book import Book, build_book
from dunning.model import DAYS_PER_MONTH, Subscriber, Charge
from dunning.policies import POLICIES, attempt_days, replay, run_all


def tiny_book(cause: str, success_day: int | None, *, payday_dom: int = 20, sub_id: int = 0,
              updater_fix: bool = False) -> Book:
    billing_dom = 3
    sub = Subscriber(
        id=sub_id,
        tier_cents=2900,
        billing_dom=billing_dom,
        payday_dom=payday_dom,
        issuer="northbank",
        expiry_day=10_000,
        updater_fix=updater_fix,
        known_share=True,
    )
    charge = Charge(
        id=0,
        sub=sub_id,
        cycle=0,
        amount_cents=2900,
        abs_day=billing_dom - 1,
        cause=cause,
        success_day=success_day,
        card_dead=cause == "expired",
    )
    return Book(subscribers=[sub], charges=[charge], coverage="model")


def test_attempt_days_are_sorted_and_unique(book):
    subs = book.by_id()
    for key, _, _ in POLICIES:
        if key in {"oracle", "oracle_all"}:
            continue
        for charge in book.charges[:200]:
            days = attempt_days(charge, subs[charge.sub], key)
            assert days == sorted(set(days)), key
            assert days[0] == charge.abs_day, key


def test_a_week_long_ladder_cannot_reach_a_payday_that_is_twenty_days_out():
    book = tiny_book("insufficient_funds", success_day=2 + 20)
    result = replay(book, "ladder_3")
    assert result.recovered_cents == 0
    assert result.failed_attempts == 3


def test_the_same_charge_is_recovered_by_a_later_single_retry():
    book = tiny_book("insufficient_funds", success_day=2 + 14)
    assert replay(book, "window_14").recovered_cents == 2900
    assert replay(book, "ladder_3").recovered_cents == 0


def test_payday_policy_places_the_retry_on_the_payday():
    book = tiny_book("insufficient_funds", success_day=2 + 17, payday_dom=20)
    subs = book.by_id()
    days = attempt_days(book.charges[0], subs[0], "payday_2")
    assert days == [2, 19]


def test_payday_policy_drops_a_payday_outside_the_window():
    book = tiny_book("insufficient_funds", success_day=0 + 27, payday_dom=28)
    subs = book.by_id()
    days = attempt_days(book.charges[0], subs[0], "payday_2")
    assert days == [2]


def test_code_aware_stops_on_a_hard_decline():
    for cause in ("expired", "closed"):
        book = tiny_book(cause, success_day=None)
        subs = book.by_id()
        assert attempt_days(book.charges[0], subs[0], "code_aware_100") == [2]


def test_code_aware_covers_the_transient_window_with_two_attempts():
    book = tiny_book("do_not_honor", success_day=2 + 9)
    subs = book.by_id()
    assert attempt_days(book.charges[0], subs[0], "code_aware_100") == [2, 5, 11]


def test_code_aware_uses_the_payday_only_when_it_knows_it():
    known = tiny_book("insufficient_funds", success_day=2 + 17, payday_dom=20, sub_id=7)
    unknown = tiny_book("insufficient_funds", success_day=2 + 17, payday_dom=20, sub_id=99)
    subs = known.by_id()
    assert attempt_days(known.charges[0], subs[7], "code_aware_38") == [2, 19, 21]
    subs = unknown.by_id()
    assert attempt_days(unknown.charges[0], subs[99], "code_aware_38") == [2, 12, 14]


def test_unknown_payday_falls_back_to_a_fixed_offset():
    book = tiny_book("insufficient_funds", success_day=2 + 17, payday_dom=20, sub_id=99)
    subs = book.by_id()
    days = attempt_days(book.charges[0], subs[99], "code_aware_0")
    assert days[1] == 2 + 10


def test_the_updater_is_the_only_policy_that_touches_an_expired_card():
    book = tiny_book("expired", success_day=None, updater_fix=True)
    assert replay(book, "one_shot").recovered_cents == 0
    assert replay(book, "ladder_6").recovered_cents == 0
    assert replay(book, "updater_only").recovered_cents == 2900


def test_an_expired_card_on_an_uncovered_issuer_stays_lost():
    book = tiny_book("expired", success_day=None, updater_fix=False)
    assert replay(book, "updater_only").recovered_cents == 0
    assert replay(book, "updater_code_100").recovered_cents == 0


def test_accounting_closes_for_every_policy(book):
    failed = len(book.failed)
    for key, _, _ in POLICIES:
        result = replay(book, key)
        assert result.recovered_charges + result.written_off_charges == failed
        assert result.recovered_cents + result.written_off_cents == result.failed_cents


def test_attempts_match_the_attempt_days(book):
    subs = book.by_id()
    expected = 0
    for charge in book.failed:
        days = attempt_days(charge, subs[charge.sub], "ladder_6")
        settle = charge.success_day
        used = len(days)
        for index, day in enumerate(days):
            if settle is not None and day >= settle:
                used = index + 1
                break
        expected += used
    assert replay(book, "ladder_6").attempts == expected


def test_oracle_ceiling_is_the_maximum():
    book = build_book(subscribers=500)
    results = run_all(book)
    ceiling = next(r.recovered_cents for r in results if r.key == "oracle_all")
    assert ceiling == max(r.recovered_cents for r in results)
    assert all(r.recovered_cents <= ceiling for r in results)


def test_the_learned_policy_records_some_signals_but_not_many(book):
    result = replay(book, "learned")
    assert 0 < result.signals_learned < len(book.subscribers)
    assert result.signals_learned < len(book.subscribers) // 10


def test_replay_rejects_an_unknown_policy(book):
    with pytest.raises(ValueError):
        attempt_days(book.charges[0], book.subscribers[0], "ladder_9")


def test_payday_window_is_a_constant_not_a_clock():
    book = tiny_book("insufficient_funds", success_day=2 + 29, payday_dom=1)
    subs = book.by_id()
    days = attempt_days(book.charges[0], subs[0], "payday_2")
    assert max(days) - 2 <= DAYS_PER_MONTH
