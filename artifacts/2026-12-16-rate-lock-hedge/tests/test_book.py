"""The synthetic lock book: ranges, determinism, totals."""

from __future__ import annotations

from ratelock.book import (
    AMOUNT_CAP,
    AMOUNT_FLOOR,
    BASELINE_FALLOUT,
    LOCK_DAYS,
    THRESHOLD_CAP,
    THRESHOLD_FLOOR,
    book_totals,
    build_book,
)


def test_same_seed_gives_the_same_book():
    assert build_book(seed=3, days=10, per_day=5) == build_book(seed=3, days=10, per_day=5)
    assert build_book(seed=3, days=10, per_day=5) != build_book(seed=4, days=10, per_day=5)


def test_locks_stay_inside_their_ranges():
    book = build_book(seed=5, days=40, per_day=10)
    assert len(book) == 400
    for lock in book:
        assert 0 <= lock.day < 40
        assert AMOUNT_FLOOR <= lock.amount <= AMOUNT_CAP
        assert THRESHOLD_FLOOR <= lock.threshold <= THRESHOLD_CAP
        assert lock.baseline_exit is None or 1 <= lock.baseline_exit <= LOCK_DAYS


def test_baseline_fallout_share_is_near_ten_percent():
    book = build_book(seed=9, days=100, per_day=25)
    share = sum(1 for lock in book if lock.baseline_exit is not None) / len(book)
    assert abs(share - BASELINE_FALLOUT) < 0.02


def test_totals_add_up(small_book):
    totals = book_totals(small_book)
    assert totals["locks"] == len(small_book)
    assert totals["volume"] == round(sum(lock.amount for lock in small_book), 2)
    assert totals["baseline_life_events"] == sum(
        1 for lock in small_book if lock.baseline_exit is not None)
    assert 0.0 < totals["share_threshold_le_25bp"] < 1.0
    assert totals["mean_amount"] > 0
    assert totals["median_threshold_pp"] > 0
    assert "Synthetic" in totals["note"]


def test_empty_book_does_not_raise():
    totals = book_totals(build_book(seed=1, days=0, per_day=0))
    assert totals["locks"] == 0
    assert totals["volume"] == 0
    assert totals["median_amount"] == 0.0
