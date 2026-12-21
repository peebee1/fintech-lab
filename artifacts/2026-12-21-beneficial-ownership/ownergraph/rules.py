"""Named ownership rules and the record cost of running each one."""

from __future__ import annotations

from fractions import Fraction

from .registry import Registry, effective_shares, exact_shares, records_needed

THRESHOLD = 0.25
EPS = 1e-12
EXACT_LINE = Fraction(1, 4)

# label, number of holding layers opened beyond the customer's own record.
# None means every layer.
POLICIES: tuple[tuple[str, int | None], ...] = (
    ("direct record only", 0),
    ("one hop", 1),
    ("two hops", 2),
    ("three hops", 3),
    ("four hops", 4),
    ("five hops", 5),
    ("full look through", None),
)


def owners_found(
    registry: Registry, entity: str, steps: int | None, threshold: float = THRESHOLD
) -> set[str]:
    """Natural persons the rule reports for one customer entity.

    The legal test is at least 25 percent, so a 50 by 50 chain lands exactly on
    the line and has to be reported. The tolerance absorbs float multiplication
    error in shares that were stored as exact basis points.
    """
    shares = effective_shares(registry, entity, steps)
    return {p for p, value in shares.items() if value >= threshold - EPS}


def exact_owners(registry: Registry, entity: str, line: Fraction = EXACT_LINE) -> set[str]:
    return {p for p, value in exact_shares(registry, entity).items() if value >= line}


def records_for(registry: Registry, entity: str, steps: int | None) -> set[str]:
    return records_needed(registry, entity, steps)
