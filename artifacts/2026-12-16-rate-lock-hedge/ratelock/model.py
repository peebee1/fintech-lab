"""A rate lock is a short option. Pure functions over a synthetic lock book.

Units:
    rates and rate changes are percentage points (4.30 means 4.30 percent)
    amounts are dollars
    duration is years
    a basis point is 0.01 percentage points

No clock, no network, no borrower or lender data.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

DURATION = 6.5               # modified duration of the loan, years
SPREAD = 1.75                # note rate over the 10 year yield, percentage points
LOCK_DAYS = 45               # business days from lock to close
BASELINE_FALLOUT = 0.10      # life event fallout over the lock, rate invariant
ORIGINATION_MARGIN = 0.0075  # gain on sale at close, share of loan amount
PATH_VOL_BP = 4.0            # daily yield change standard deviation, basis points
SHOCK_BPS = (-100, -75, -50, -25, 0, 25, 50, 75, 100)
HEDGE_RATIOS = (0.0, 0.25, 0.5, 0.75, 1.0)


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


@dataclass(frozen=True)
class Lock:
    """One borrower's rate lock.

    threshold is the improvement in the offered note rate, in percentage points,
    that makes this borrower leave for another lender. baseline_exit is the day
    offset (1 to LOCK_DAYS) of a rate invariant life event, or None.
    """

    day: int
    amount: float
    threshold: float
    baseline_exit: int | None


def rate_pnl(amount: float, delta_pp: float, hedge_ratio: float, closed: bool) -> float:
    """Rate P&L on one lock: the loan mark plus a duration matched short hedge.

    delta_pp is the change in the offered note rate from lock to exit. Positive
    means yields rose: the locked loan is worth less and the short hedge gains.
    A lock that falls out never becomes a loan, so only the hedge leg realizes.
    """
    scale = amount * DURATION * delta_pp / 100.0
    if closed:
        return (hedge_ratio - 1.0) * scale
    return hedge_ratio * scale


def shock_pnl(book: list[Lock], shock_bp: int, hedge_ratio: float) -> dict:
    """Book P&L if the offered rate moves by shock_bp during every lock."""
    delta_pp = shock_bp / 100.0
    improvement = -delta_pp
    rate_total = 0.0
    margin_total = 0.0
    volume = 0.0
    closed_volume = 0.0
    closed = 0
    fell_rate = 0
    fell_life = 0
    for lock in book:
        volume += lock.amount
        by_rate = improvement > lock.threshold
        by_life = lock.baseline_exit is not None
        is_closed = not by_rate and not by_life
        rate_total += rate_pnl(lock.amount, delta_pp, hedge_ratio, is_closed)
        if is_closed:
            margin_total += ORIGINATION_MARGIN * lock.amount
            closed_volume += lock.amount
            closed += 1
        elif by_rate:
            fell_rate += 1
        else:
            fell_life += 1
    return {
        "shock_bp": shock_bp,
        "hedge_ratio": hedge_ratio,
        "rate_pnl": rate_total,
        "margin": margin_total,
        "total": rate_total + margin_total,
        "pull_through": closed_volume / volume if volume else 0.0,
        "closed": closed,
        "fell_rate": fell_rate,
        "fell_life": fell_life,
    }
