"""The rules: penalty rates, the funding clock, and one instruction.

Money is integer cents. Penalties accrue in half basis point days and funding in
basis point days, converted once at the end, so no float enters a total and the
committed JSON is byte identical on every machine.
"""

from __future__ import annotations

from dataclasses import dataclass

# CSDR cash penalty rates, half basis points per business day of delay.
# Liquid shares 1.0 bp (2 half bps), illiquid and SME growth 0.5 bp (1 half bp).
GROUP_PENALTY_HALF_BPS = {"liquid": 2, "illiquid": 1, "sme": 1}

FUNDING_BPS_ANNUAL = 420      # cost of carrying the unsettled consideration
BORROW_BPS_ANNUAL = 45        # stock loan on a short position, general collateral
BUY_IN_DELAY_DAYS = 11        # 4 business days plus the 7 day extension
BUY_IN_SPREAD_BPS = 25        # execution at the offer, plus impact
BUY_IN_FEE_CENTS = 15_000
CHASE_CAPACITY = 6            # ops touches a day, one analyst and a queue
CHASE_COST_CENTS = 225        # 2.5 minutes at USD 0.90 a minute, loaded
PARTIAL_COST_CENTS = 360      # 4 minutes to release the available portion
BUSINESS_DAYS = 60
HORIZON = 90                  # covers last arrival plus every downstream window

CAUSES = ("unmatched", "stock_short", "cash_short", "fx_leg", "corporate_action")
CAUSE_WEIGHTS = (30, 38, 14, 12, 6)
CAUSE_FIX_DAYS = {
    "unmatched": (1, 3),
    "stock_short": (2, 9),
    "cash_short": (1, 3),
    "fx_leg": (2, 6),
    "corporate_action": (8, 18),
}


@dataclass(frozen=True)
class Instruction:
    id: int
    isd: int          # intended settlement date, business day index
    cents: int
    group: str
    counterparty: str


@dataclass(frozen=True)
class Fail:
    instruction: Instruction
    cause: str
    fix_days: int     # failing days needed with no intervention
    deliverable_bps: int  # portion available to settle on day one, basis points


def half_bps_to_cents(units: int) -> int:
    """Units are cents times half basis points, one term per failing day."""
    return (units + 10_000) // 20_000


def annual_bps_to_cents(units: int) -> int:
    denominator = 10_000 * 365
    return (units + denominator // 2) // denominator


def daily_cost_half_bps(group: str) -> int:
    """Penalty plus funding, in half bps per day, for priority ordering.

    One basis point is two half basis points, so annual funding divided by 365
    is doubled to land in the same unit as the penalty table.
    """
    return GROUP_PENALTY_HALF_BPS[group] + 2 * FUNDING_BPS_ANNUAL // 365
