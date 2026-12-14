"""The book: deterministic, synthetic, and blind to position."""

from __future__ import annotations

from alerttriage.book import book_totals, build_book
from alerttriage.model import CLASSES


def test_ids_are_dense_and_unique():
    book = build_book(seed=3, days=20, per_day=20)
    ids = [a.id for a in book]
    assert ids == list(range(len(book)))


def test_every_alert_carries_its_class_clock():
    book = build_book(seed=3, days=20, per_day=20)
    for alert in book:
        assert alert.clock == CLASSES[alert.klass]["clock"]
        assert alert.deadline == alert.day + alert.clock


def test_scores_are_bounded_and_amounts_positive():
    book = build_book(seed=5, days=20, per_day=20)
    assert all(0.0 < a.score < 1.0 for a in book)
    assert all(a.amount > 0 for a in book)
    assert all(a.minutes >= 6 for a in book)


def test_same_seed_same_book():
    first = build_book(seed=9, days=15, per_day=10)
    second = build_book(seed=9, days=15, per_day=10)
    assert first == second


def test_different_seed_different_book():
    first = build_book(seed=9, days=15, per_day=10)
    second = build_book(seed=10, days=15, per_day=10)
    assert [a.score for a in first] != [a.score for a in second]


def test_label_does_not_follow_position():
    """Records are shuffled before numbering, so id carries no label signal.

    Generation draws suspicious and clean records from the same random stream,
    so numbering before a shuffle would put the label in the tie break.
    """
    book = build_book(seed=41, days=120, per_day=60)
    half = len(book) // 2
    front = sum(a.suspicious for a in book[:half]) / half
    back = sum(a.suspicious for a in book[half:]) / (len(book) - half)
    overall = sum(a.suspicious for a in book) / len(book)
    assert abs(front - back) < 0.05
    assert abs(front - overall) < 0.05


def test_short_clock_classes_exist():
    book = build_book(seed=41, days=120, per_day=60)
    clocks = {a.klass: a.clock for a in book}
    assert clocks["payment_hold"] == 2
    assert clocks["structuring"] == 30
    assert min(clocks.values()) < 5


def test_burst_days_exceed_a_normal_day():
    book = build_book(seed=41, days=120, per_day=60)
    counts = {}
    for alert in book:
        counts[alert.day] = counts.get(alert.day, 0) + 1
    assert max(counts.values()) > 2 * (sum(counts.values()) / len(counts))


def test_totals_are_consistent():
    book = build_book(seed=41, days=60, per_day=40)
    totals = book_totals(book)
    assert totals["alerts"] == len(book)
    assert totals["suspicious"] == sum(1 for a in book if a.suspicious)
    assert round(sum(totals["class_mix"].values())) == len(book)


def test_rejects_a_book_too_short_to_have_a_queue():
    try:
        build_book(seed=1, days=2, per_day=5)
    except ValueError as error:
        assert "3 days" in str(error)
    else:
        raise AssertionError("expected a ValueError")
