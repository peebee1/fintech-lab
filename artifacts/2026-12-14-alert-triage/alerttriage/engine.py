"""Day by day queue simulation.

One alert, one review, one desk. Capacity is minutes per day and a review cannot
be split, so leftover minutes at end of day are lost: that waste is reported as
idle time rather than hidden.
"""

from __future__ import annotations

import heapq
from typing import Dict, List, Optional

from .model import Alert, Policy, SimResult

MINUTES_PER_ANALYST_DAY = 330
SETTLE_DAYS = 30


def simulate(book: List[Alert], policy: Policy, analysts: int,
             minutes_per_day: int = MINUTES_PER_ANALYST_DAY,
             horizon: Optional[int] = None) -> SimResult:
    """Run one policy over one book at one capacity."""
    if analysts < 1:
        raise ValueError("analysts must be at least 1")
    if not book:
        raise ValueError("empty book")

    last_arrival = max(a.day for a in book)
    last_deadline = max(a.deadline for a in book)
    if horizon is None:
        # The horizon has to cover the last arrival plus its whole clock, or
        # alerts detected near the end are scored while still open. The settle
        # window then separates "late but eventually done" from "never done".
        horizon = last_deadline + SETTLE_DAYS

    capacity = analysts * minutes_per_day
    arrivals: Dict[int, List[Alert]] = {}
    for alert in book:
        arrivals.setdefault(alert.day, []).append(alert)

    worked: Dict[int, Optional[int]] = {a.id: None for a in book}
    screened: set[int] = set()
    heap: List[tuple] = []
    minutes_spent = 0
    max_backlog = 0
    idle_minutes = 0

    for today in range(horizon + 1):
        for alert in arrivals.get(today, ()):
            heapq.heappush(heap, (policy.order(alert), alert.id, alert))

        left = capacity
        while heap:
            _, _, alert = heap[0]
            cost = policy.cost(alert)
            if cost > left:
                break
            heapq.heappop(heap)
            left -= cost
            minutes_spent += cost
            worked[alert.id] = today
            if policy.screens(alert):
                screened.add(alert.id)
        idle_minutes += left
        max_backlog = max(max_backlog, len(heap))

    by_id = {a.id: a for a in book}
    breaches = [a.id for a in book
                if worked[a.id] is None or worked[a.id] > a.deadline]
    missed_by_class: Dict[str, int] = {}
    missed_suspicious = 0
    value_missed = 0.0
    for alert_id in breaches:
        alert = by_id[alert_id]
        missed_by_class[alert.klass] = missed_by_class.get(alert.klass, 0) + 1
        if alert.suspicious:
            missed_suspicious += 1
            value_missed += alert.amount

    late = [a for a in book
            if worked[a.id] is not None and worked[a.id] > a.deadline]
    late_days = [worked[a.id] - a.deadline for a in late]

    suspicious = [a for a in book if a.suspicious]
    caught = [a for a in suspicious
              if worked[a.id] is not None and worked[a.id] <= a.deadline
              and a.id not in screened]
    screened_suspicious = [a for a in suspicious if a.id in screened]
    finished = [a for a in book if worked[a.id] is not None]
    ages = [worked[a.id] - a.day for a in finished]
    clean_reviews = sum(1 for a in finished if not a.suspicious)

    return SimResult(
        policy=policy.key,
        label=policy.label,
        analysts=analysts,
        minutes_per_day=minutes_per_day,
        horizon=horizon,
        alerts=len(book),
        breaches=breaches,
        late_completed=len(late),
        never_worked=len(book) - len(finished),
        mean_days_late=round(sum(late_days) / len(late_days), 2) if late_days else 0.0,
        missed_by_class=dict(sorted(missed_by_class.items())),
        missed_suspicious=missed_suspicious,
        value_missed_suspicious=round(value_missed, 2),
        suspicious=len(suspicious),
        suspicious_caught=len(caught),
        screened=len(screened),
        screened_suspicious=len(screened_suspicious),
        value_screened_suspicious=round(sum(a.amount for a in screened_suspicious), 2),
        reviews=len(finished),
        clean_reviews=clean_reviews,
        minutes_spent=minutes_spent,
        capacity_minutes=capacity * (horizon + 1),
        max_backlog=max_backlog,
        mean_queue_days=round(sum(ages) / len(ages), 2) if ages else 0.0,
        worked=worked,
    )


def idle_minutes(result: SimResult) -> int:
    return result.capacity_minutes - result.minutes_spent


def backlog_series(book: List[Alert], policy: Policy, analysts: int,
                   minutes_per_day: int = MINUTES_PER_ANALYST_DAY) -> List[int]:
    """Open queue size at end of each day, for the backlog shape."""
    horizon = max(a.deadline for a in book)
    capacity = analysts * minutes_per_day
    arrivals: Dict[int, List[Alert]] = {}
    for alert in book:
        arrivals.setdefault(alert.day, []).append(alert)
    heap: List[tuple] = []
    series: List[int] = []
    for today in range(horizon + 1):
        for alert in arrivals.get(today, ()):
            heapq.heappush(heap, (policy.order(alert), alert.id, alert))
        left = capacity
        while heap:
            _, _, alert = heap[0]
            cost = policy.cost(alert)
            if cost > left:
                break
            heapq.heappop(heap)
            left -= cost
        series.append(len(heap))
    return series
