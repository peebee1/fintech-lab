"""Engine invariants: one review, one clock, no minutes invented."""

from __future__ import annotations

from alerttriage.book import build_book
from alerttriage.engine import SETTLE_DAYS, simulate
from alerttriage.model import Alert
from alerttriage.policies import Deadline, Fifo, ScoreFirst, Tiered


def make_alert(alert_id: int, day: int, clock: int = 30, minutes: int = 100,
               score: float = 0.5, klass: str = "velocity",
               suspicious: bool = False, amount: float = 1000.0) -> Alert:
    return Alert(id=alert_id, seq=alert_id, day=day, klass=klass, clock=clock,
                 score=score, amount=amount, suspicious=suspicious,
                 minutes=minutes)


def test_every_alert_is_accounted_for_once():
    book = build_book(seed=13, days=30, per_day=20)
    result = simulate(book, Deadline(), analysts=4)
    assert set(result.worked) == {a.id for a in book}
    finished = [i for i, day in result.worked.items() if day is not None]
    assert len(finished) == result.reviews
    assert len(finished) + (len(book) - result.reviews) == len(book)


def test_no_day_spends_more_than_capacity():
    book = build_book(seed=13, days=30, per_day=20)
    policy = Tiered()
    capacity = 3 * 200
    result = simulate(book, policy, analysts=3, minutes_per_day=200)
    by_id = {a.id: a for a in book}
    per_day: dict[int, int] = {}
    for alert_id, day in result.worked.items():
        if day is None:
            continue
        per_day[day] = per_day.get(day, 0) + policy.cost(by_id[alert_id])
    assert per_day, "nothing was worked"
    assert max(per_day.values()) <= capacity


def test_work_never_starts_before_detection():
    book = build_book(seed=13, days=30, per_day=20)
    result = simulate(book, Fifo(), analysts=5)
    for alert in book:
        day = result.worked[alert.id]
        assert day is None or day >= alert.day


def test_horizon_covers_the_last_deadline():
    book = build_book(seed=2, days=15, per_day=10)
    result = simulate(book, Deadline(), analysts=2)
    assert result.horizon == max(a.deadline for a in book) + SETTLE_DAYS
    assert result.capacity_minutes == 2 * 330 * (result.horizon + 1)


def test_working_on_the_deadline_day_is_not_a_breach():
    book = [make_alert(0, day=0, clock=3, minutes=100)]
    result = simulate(book, Deadline(), analysts=1, minutes_per_day=100)
    assert result.worked[0] == 0
    assert result.breaches == []


def test_one_day_past_the_deadline_is_a_breach():
    book = [
        make_alert(0, day=0, clock=0, minutes=100),
        make_alert(1, day=0, clock=0, minutes=100),
    ]
    result = simulate(book, Deadline(), analysts=1, minutes_per_day=100)
    assert result.worked[0] == 0
    assert result.worked[1] == 1
    assert result.breaches == [1]


def test_late_completion_is_counted_separately_from_never_worked():
    book = build_book(seed=13, days=60, per_day=40)
    scarce = simulate(book, Fifo(), analysts=1)
    assert scarce.never_worked > 0 or scarce.late_completed > 0
    assert scarce.late_completed + scarce.never_worked == len(scarce.breaches)
    assert scarce.mean_days_late > 0


def test_the_capacity_control_bites():
    book = build_book(seed=13, days=60, per_day=40)
    scarce = simulate(book, Deadline(), analysts=2)
    ample = simulate(book, Deadline(), analysts=12)
    assert scarce.breaches, "a short desk has to breach something"
    assert ample.breaches == []
    assert scarce.max_backlog > ample.max_backlog


def test_deadline_order_beats_arrival_order_at_the_same_capacity():
    book = build_book(seed=41, days=120, per_day=60)
    fifo = simulate(book, Fifo(), analysts=5)
    deadline = simulate(book, Deadline(), analysts=5)
    assert deadline.minutes_spent == fifo.minutes_spent
    assert len(deadline.breaches) < len(fifo.breaches)


def test_score_order_does_not_remove_the_clock_defect():
    """Same work, same capacity, only the order changes."""
    book = build_book(seed=41, days=120, per_day=60)
    score = simulate(book, ScoreFirst(), analysts=5)
    deadline = simulate(book, Deadline(), analysts=5)
    assert score.minutes_spent == deadline.minutes_spent
    assert len(score.breaches) > 0
    assert deadline.breaches == []


def test_short_clock_alerts_are_never_screened():
    book = build_book(seed=41, days=60, per_day=40)
    policy = Tiered()
    result = simulate(book, policy, analysts=4)
    by_id = {a.id: a for a in book}
    screened = [by_id[i] for i in range(len(book)) if policy.screens(by_id[i])]
    assert screened, "the tiered policy has to screen something"
    assert all(a.clock > 10 for a in screened)
    assert all(a.score < 0.35 for a in screened)
    assert all(a.klass != "payment_hold" for a in screened)


def test_screen_costs_less_than_a_review():
    alert = make_alert(1, day=0, clock=30, minutes=48, score=0.1)
    assert Tiered().cost(alert) < alert.minutes
    assert 3 <= Tiered().cost(alert) <= 6
    assert Tiered().screens(alert) is True
    assert Fifo().screens(alert) is False


def test_a_blocked_payment_keeps_a_full_review():
    alert = make_alert(1, day=0, clock=2, minutes=48, score=0.05, klass="payment_hold")
    assert Tiered().screens(alert) is False
    assert Tiered().cost(alert) == 48


def test_simulation_is_deterministic():
    book = build_book(seed=21, days=40, per_day=25)
    first = simulate(book, Tiered(), analysts=3)
    second = simulate(book, Tiered(), analysts=3)
    assert first.as_row() == second.as_row()
    assert first.worked == second.worked


def test_refuses_an_empty_book_and_zero_analysts():
    try:
        simulate([], Deadline(), analysts=1)
    except ValueError as error:
        assert "empty" in str(error)
    else:
        raise AssertionError("expected a ValueError")

    book = [make_alert(0, day=0)]
    try:
        simulate(book, Deadline(), analysts=0)
    except ValueError as error:
        assert "analysts" in str(error)
    else:
        raise AssertionError("expected a ValueError")
