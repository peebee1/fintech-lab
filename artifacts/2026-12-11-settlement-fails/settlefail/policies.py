"""Policies are combinations of four levers, nothing else."""

from __future__ import annotations

from dataclasses import dataclass

from .model import CHASE_CAPACITY, daily_cost_half_bps


@dataclass(frozen=True)
class Policy:
    key: str
    label: str
    partial: bool = False
    chase: int = 0
    priority: str = "exposure"
    recall: bool = False
    buy_in: bool = False


POLICIES = (
    Policy("passive", "No intervention"),
    Policy("partial", "Release the available portion on day one", partial=True),
    Policy("chase_arrival", "Chase in arrival order", chase=CHASE_CAPACITY, priority="arrival"),
    Policy("chase_exposure", "Chase by daily cost at risk", chase=CHASE_CAPACITY),
    Policy("recall", "Borrow the stock shortfall", recall=True),
    Policy("buyin_partial", "Release, then buy in at the deadline", partial=True, buy_in=True),
    Policy("composite", "Release, chase by cost, recall the short", partial=True,
           chase=CHASE_CAPACITY, recall=True),
    Policy("oracle_floor", "Everything settles on the intended date", priority="instant"),
)


def priority_key(policy: Policy, isd: int, trade_id: int, outstanding: int, group: str):
    """Queue order. Ties break on id so the order is total and reproducible."""
    if policy.priority == "arrival":
        return (isd, trade_id)
    if policy.priority == "largest":
        return (-outstanding, trade_id)
    return (-(outstanding * daily_cost_half_bps(group)), trade_id)
