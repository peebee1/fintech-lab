"""One failing trade, day by day. Every lever is a price, not a flag with a mood."""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import (
    BORROW_BPS_ANNUAL,
    BUY_IN_DELAY_DAYS,
    BUY_IN_FEE_CENTS,
    BUY_IN_SPREAD_BPS,
    CHASE_COST_CENTS,
    FUNDING_BPS_ANNUAL,
    GROUP_PENALTY_HALF_BPS,
    HORIZON,
    PARTIAL_COST_CENTS,
    Fail,
    annual_bps_to_cents,
    half_bps_to_cents,
)
from .policies import Policy, priority_key


@dataclass
class State:
    fail: Fail
    outstanding: int
    remaining: int
    settle: int | None = None
    fail_days: int = 0
    released: int = 0
    actions: int = 0
    penalty_units: int = 0
    funding_units: int = 0
    borrow_units: int = 0
    ops_cents: int = 0
    buy_in_cents: int = 0
    bought_in: bool = False
    recalled: bool = False
    partial_done: bool = False

    @property
    def isd(self) -> int:
        return self.fail.instruction.isd


def simulate(fails, policy: Policy, horizon: int = HORIZON, spread_bps: int = BUY_IN_SPREAD_BPS) -> dict:
    states = [
        State(fail=f, outstanding=f.instruction.cents, remaining=f.fix_days) for f in fails
    ]
    if policy.priority == "instant":
        return {
            "rows": [
                {
                    "id": s.fail.instruction.id,
                    "isd": s.isd,
                    "settle_day": s.isd,
                    "fail_days": 0,
                    "cause": s.fail.cause,
                    "group": s.fail.instruction.group,
                    "bought_in": False,
                }
                for s in states
            ],
            "penalty_cents": 0,
            "funding_cents": 0,
            "borrow_cents": 0,
            "ops_cents": 0,
            "buy_in_cents": 0,
            "fail_days": 0,
            "fails": len(states),
            "actions": 0,
            "partials": 0,
            "bought_in": 0,
            "unsettled": 0,
            "worst_fail_days": 0,
        }

    for day in range(1, horizon):
        active = [s for s in states if s.settle is None and s.isd < day]
        if not active:
            continue

        # Buy-in first: it ends the fail on the day it executes.
        if policy.buy_in:
            for s in active:
                if day < s.isd + BUY_IN_DELAY_DAYS or s.outstanding <= 0:
                    continue
                s.buy_in_cents += s.outstanding * spread_bps // 10_000 + BUY_IN_FEE_CENTS
                s.outstanding = 0
                s.settle = day
                s.bought_in = True
            active = [s for s in active if s.settle is None]

        # Day one: borrow the shortfall, release the portion already held.
        for s in active:
            if day != s.isd + 1:
                continue
            if policy.recall and s.fail.cause == "stock_short" and not s.recalled:
                s.recalled = True
                s.remaining = min(s.remaining, 1)
            if policy.partial and not s.partial_done:
                portion = s.outstanding * s.fail.deliverable_bps // 10_000
                s.outstanding -= portion
                s.released = portion
                s.partial_done = True
                s.ops_cents += PARTIAL_COST_CENTS

        for s in active:
            if s.outstanding <= 0:
                s.settle = day
                continue
            group = s.fail.instruction.group
            s.penalty_units += s.outstanding * GROUP_PENALTY_HALF_BPS[group]
            s.funding_units += s.outstanding * FUNDING_BPS_ANNUAL
            if s.recalled:
                s.borrow_units += s.outstanding * BORROW_BPS_ANNUAL
            s.fail_days += 1
            s.remaining -= 1

        if policy.chase:
            queue = [s for s in active if s.settle is None and s.remaining > 0]
            queue.sort(
                key=lambda s: priority_key(
                    policy, s.isd, s.fail.instruction.id, s.outstanding,
                    s.fail.instruction.group,
                )
            )
            for s in queue[: policy.chase]:
                s.remaining = max(0, s.remaining - 1)
                s.actions += 1
                s.ops_cents += CHASE_COST_CENTS

        for s in active:
            if s.settle is None and s.remaining <= 0:
                s.settle = day

    unsettled = [s for s in states if s.settle is None]
    for s in unsettled:
        s.settle = horizon

    rows = [
        {
            "id": s.fail.instruction.id,
            "isd": s.isd,
            "settle_day": s.settle,
            "fail_days": s.fail_days,
            "cause": s.fail.cause,
            "group": s.fail.instruction.group,
            "bought_in": s.bought_in,
        }
        for s in states
    ]
    return {
        "rows": rows,
        "penalty_cents": half_bps_to_cents(sum(s.penalty_units for s in states)),
        "funding_cents": annual_bps_to_cents(sum(s.funding_units for s in states)),
        "borrow_cents": annual_bps_to_cents(sum(s.borrow_units for s in states)),
        "ops_cents": sum(s.ops_cents for s in states),
        "buy_in_cents": sum(s.buy_in_cents for s in states),
        "fail_days": sum(s.fail_days for s in states),
        "fails": len(states),
        "actions": sum(s.actions for s in states),
        "partials": sum(1 for s in states if s.partial_done),
        "bought_in": sum(1 for s in states if s.bought_in),
        "unsettled": len(unsettled),
        "worst_fail_days": max((s.fail_days for s in states), default=0),
    }


def totals(result: dict) -> dict:
    total = (
        result["penalty_cents"]
        + result["funding_cents"]
        + result["borrow_cents"]
        + result["ops_cents"]
        + result["buy_in_cents"]
    )
    return {
        "penalty_cents": result["penalty_cents"],
        "funding_cents": result["funding_cents"],
        "borrow_cents": result["borrow_cents"],
        "ops_cents": result["ops_cents"],
        "buy_in_cents": result["buy_in_cents"],
        "total_cents": total,
    }
