"""Queue disciplines under test.

Every policy gets the same alerts, the same capacity and the same review costs,
so the only thing that changes is the order and whether a low score alert on a
long clock can take the template screen.
"""

from __future__ import annotations

from .model import Alert, Policy


class Fifo(Policy):
    """Work in arrival order, the default when nobody has set a rule."""

    def __init__(self) -> None:
        super().__init__(key="fifo", label="First come, first served")

    def order(self, alert: Alert) -> tuple:
        return (alert.day, alert.seq)


class ScoreFirst(Policy):
    """Work the highest model score first, the intuitive risk based queue."""

    def __init__(self) -> None:
        super().__init__(key="score", label="Highest score first")

    def order(self, alert: Alert) -> tuple:
        return (-alert.score, alert.day, alert.seq)


class Deadline(Policy):
    """Earliest deadline first, ties broken by score."""

    def __init__(self) -> None:
        super().__init__(key="deadline", label="Earliest deadline first")

    def order(self, alert: Alert) -> tuple:
        return (alert.deadline, -alert.score, alert.seq)


class Tiered(Deadline):
    """Deadline order, with a template screen for low score long clock alerts."""

    def __init__(self, fast_score: float = 0.35) -> None:
        super().__init__()
        self.key = "tiered"
        self.label = "Deadline first, low score screen"
        self.fast_score = fast_score


def all_policies() -> list[Policy]:
    return [Fifo(), ScoreFirst(), Deadline(), Tiered()]
