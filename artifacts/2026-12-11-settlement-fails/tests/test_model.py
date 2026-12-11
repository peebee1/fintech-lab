"""The rate table and the money conversion. No simulation here."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from settlefail.model import (
    BUY_IN_DELAY_DAYS,
    CAUSES,
    CAUSE_FIX_DAYS,
    FUNDING_BPS_ANNUAL,
    GROUP_PENALTY_HALF_BPS,
    HORIZON,
    annual_bps_to_cents,
    daily_cost_half_bps,
    half_bps_to_cents,
)


def test_penalty_table_is_the_regulatory_rate():
    assert GROUP_PENALTY_HALF_BPS["liquid"] == 2     # 1.0 bp a day
    assert GROUP_PENALTY_HALF_BPS["illiquid"] == 1   # 0.5 bp a day
    assert GROUP_PENALTY_HALF_BPS["sme"] == 1


def test_one_basis_point_of_ten_thousand_dollars_is_one_dollar():
    # USD 10,000 is 1,000,000 cents. One basis point is USD 1.00, 100 cents.
    assert half_bps_to_cents(1_000_000 * 2) == 100


def test_half_a_basis_point_rounds_half_up():
    assert half_bps_to_cents(1_000_000 * 1) == 50


def test_funding_is_the_annual_rate_over_three_sixty_five_days():
    # USD 10,000 at 4.20 percent for a day: 420 / 365 = USD 1.1507.
    assert annual_bps_to_cents(1_000_000 * FUNDING_BPS_ANNUAL) == 115


def test_carry_costs_more_per_day_than_the_liquid_penalty():
    # The headline claim, pinned at the constant: 1.15 bp against 1.00 bp.
    assert 2 * FUNDING_BPS_ANNUAL > 365 * GROUP_PENALTY_HALF_BPS["liquid"]


def test_daily_cost_ordering_adds_penalty_and_carry():
    assert daily_cost_half_bps("liquid") == 2 + 2 * FUNDING_BPS_ANNUAL // 365
    assert daily_cost_half_bps("liquid") > daily_cost_half_bps("illiquid")


def test_every_cause_has_a_positive_fix_window():
    assert set(CAUSE_FIX_DAYS) == set(CAUSES)
    for lo, hi in CAUSE_FIX_DAYS.values():
        assert 0 < lo <= hi


def test_the_horizon_covers_a_fail_that_buys_in_and_one_that_does_not():
    longest_fix = max(hi for _lo, hi in CAUSE_FIX_DAYS.values())
    assert longest_fix < HORIZON
    assert BUY_IN_DELAY_DAYS + 1 < HORIZON
