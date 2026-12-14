"""Types for the alert triage bench.

Synthetic only. No customer data, no vendor calls, no wall clock.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

# Alert classes. The clock is the number of calendar days the operations desk has
# to finish the review, counted from the detection day (inclusive).
# payment_hold: a payment is blocked while the review runs, so the release clock is short.
# mule_network, geo_anomaly, velocity, structuring: financial crime filing clocks.
CLASSES: Dict[str, dict] = {
    "payment_hold": {"clock": 2, "share": 0.10, "review": 38, "mu": 8.6, "suspicious": 0.34},
    "mule_network": {"clock": 10, "share": 0.14, "review": 34, "mu": 7.9, "suspicious": 0.22},
    "geo_anomaly": {"clock": 15, "share": 0.16, "review": 16, "mu": 6.4, "suspicious": 0.10},
    "velocity": {"clock": 30, "share": 0.26, "review": 19, "mu": 6.9, "suspicious": 0.07},
    "structuring": {"clock": 30, "share": 0.34, "review": 23, "mu": 8.1, "suspicious": 0.05},
}

SHORT_CLOCK = 10  # classes at or under this many days can never take the fast track


@dataclass(frozen=True)
class Alert:
    """One alert as the queue sees it.

    `suspicious` is ground truth from the generator. The simulated analyst never
    reads it: every policy decides on day, clock, score, amount and review cost.
    """

    id: int
    day: int
    klass: str
    clock: int
    score: float
    amount: float
    suspicious: bool
    minutes: int
    seq: int

    @property
    def deadline(self) -> int:
        return self.day + self.clock


@dataclass
class Policy:
    """A queue discipline plus its review cost rule."""

    key: str
    label: str
    fast_score: Optional[float] = None

    def order(self, alert: Alert) -> tuple:
        raise NotImplementedError

    def screens(self, alert: Alert) -> bool:
        """True when this policy closes the alert on a template, no escalation.

        The tiered policy screens low score alerts on the long clocks and leaves
        every short clock on a full review. Screening a blocked payment on a
        template is not a thing an operations desk does.
        """
        if self.fast_score is None:
            return False
        return alert.clock > SHORT_CLOCK and alert.score < self.fast_score

    def cost(self, alert: Alert) -> int:
        """Minutes to finish this alert under the policy."""
        if self.screens(alert):
            return max(3, min(6, alert.minutes // 6))
        return alert.minutes


@dataclass
class SimResult:
    policy: str
    label: str
    analysts: int
    minutes_per_day: int
    horizon: int
    alerts: int
    breaches: List[int] = field(default_factory=list)
    late_completed: int = 0
    never_worked: int = 0
    mean_days_late: float = 0.0
    missed_by_class: Dict[str, int] = field(default_factory=dict)
    missed_suspicious: int = 0
    value_missed_suspicious: float = 0.0
    suspicious: int = 0
    suspicious_caught: int = 0
    screened: int = 0
    screened_suspicious: int = 0
    value_screened_suspicious: float = 0.0
    reviews: int = 0
    clean_reviews: int = 0
    minutes_spent: int = 0
    capacity_minutes: int = 0
    max_backlog: int = 0
    mean_queue_days: float = 0.0
    worked: Dict[int, Optional[int]] = field(default_factory=dict)

    @property
    def utilization(self) -> float:
        return self.minutes_spent / self.capacity_minutes if self.capacity_minutes else 0.0

    @property
    def breach_rate(self) -> float:
        return len(self.breaches) / self.alerts if self.alerts else 0.0

    @property
    def catch_rate(self) -> float:
        return self.suspicious_caught / self.suspicious if self.suspicious else 0.0

    def as_row(self) -> dict:
        return {
            "policy": self.policy,
            "analysts": self.analysts,
            "alerts": self.alerts,
            "breaches": len(self.breaches),
            "breach_rate": round(self.breach_rate, 4),
            "late_completed": self.late_completed,
            "never_worked": self.never_worked,
            "mean_days_late": round(self.mean_days_late, 2),
            "missed_by_class": dict(sorted(self.missed_by_class.items())),
            "missed_suspicious": self.missed_suspicious,
            "value_missed_suspicious": round(self.value_missed_suspicious, 2),
            "screened": self.screened,
            "screened_suspicious": self.screened_suspicious,
            "value_screened_suspicious": round(self.value_screened_suspicious, 2),
            "catch_rate": round(self.catch_rate, 4),
            "analyst_hours": round(self.minutes_spent / 60.0, 1),
            "utilization": round(self.utilization, 4),
            "max_backlog": self.max_backlog,
            "mean_queue_days": round(self.mean_queue_days, 2),
        }
