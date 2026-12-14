"""Policy keys and costs, pinned so a later edit cannot silently reorder the desk."""

from __future__ import annotations

from alerttriage.model import Alert
from alerttriage.policies import Deadline, Fifo, ScoreFirst, Tiered, all_policies


def make_alert(alert_id: int, day: int, clock: int = 30, score: float = 0.5,
               klass: str = "velocity", minutes: int = 20) -> Alert:
    return Alert(id=alert_id, seq=alert_id, day=day, klass=klass, clock=clock,
                 score=score, amount=100.0, suspicious=False, minutes=minutes)


def test_all_policies_have_distinct_keys():
    policies = all_policies()
    keys = [p.key for p in policies]
    assert keys == ["fifo", "score", "deadline", "tiered"]
    assert len(set(keys)) == len(keys)


def test_fifo_orders_by_arrival():
    early = make_alert(0, day=1)
    late = make_alert(1, day=2)
    assert Fifo().order(early) < Fifo().order(late)


def test_score_orders_by_score_not_arrival():
    old_low = make_alert(0, day=1, score=0.2)
    new_high = make_alert(1, day=9, score=0.9)
    assert ScoreFirst().order(new_high) < ScoreFirst().order(old_low)


def test_deadline_orders_by_the_clock():
    old_long = make_alert(0, day=0, clock=30)
    new_short = make_alert(1, day=20, clock=2, klass="payment_hold")
    assert Deadline().order(new_short) < Deadline().order(old_long)


def test_deadline_breaks_ties_on_score():
    weak = make_alert(0, day=0, clock=10, score=0.3)
    strong = make_alert(1, day=0, clock=10, score=0.8)
    assert Deadline().order(strong) < Deadline().order(weak)


def test_tiered_keeps_deadline_order():
    old_long = make_alert(0, day=0, clock=30)
    new_short = make_alert(1, day=20, clock=2, klass="payment_hold")
    assert Tiered().order(new_short) < Tiered().order(old_long)


def test_only_the_tiered_policy_screens():
    alert = make_alert(0, day=0, score=0.1, clock=30)
    assert Tiered().screens(alert)
    for policy in (Fifo(), ScoreFirst(), Deadline()):
        assert policy.screens(alert) is False
        assert policy.cost(alert) == alert.minutes


def test_high_score_alert_gets_a_full_review_even_on_the_long_clock():
    alert = make_alert(0, day=0, score=0.8, clock=30, minutes=40)
    assert Tiered().screens(alert) is False
    assert Tiered().cost(alert) == 40
