"""Exposure, liquidity and default arithmetic, including the two bugs that bit."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fxsettle.engine import (
    Leg,
    exposure_at,
    funding,
    funding_cost,
    peak_exposure,
    realized_loss,
    total_exposure,
    worst_instant,
)
from fxsettle.windows import closing, opening

from helpers import leg, mk


def test_exposure_is_amount_times_the_gap():
    assert total_exposure([leg(cents=500, pay=100, recv=160)]) == 500 * 60


def test_a_receipt_before_the_payment_contributes_zero_not_a_credit():
    assert total_exposure([leg(pay=300, recv=200)]) == 0
    assert leg(pay=300, recv=200).exposure_min == 0


def test_peak_exposure_counts_overlapping_trades_only():
    a = leg(tid=0, cents=100, pay=100, recv=200)
    b = leg(tid=1, cents=50, pay=150, recv=250)
    assert peak_exposure([a, b]) == 150


def test_two_value_dates_at_the_same_hour_are_not_one_position():
    # The first version stacked every day on the same 24 hour clock, so sixty
    # days of the same morning run looked like one enormous exposure.
    a = leg(tid=0, day=0, cents=100, pay=100 + 0, recv=200 + 0)
    b = leg(tid=1, day=1, cents=100, pay=100 + 1440, recv=200 + 1440)
    assert peak_exposure([a, b]) == 100


def test_funding_is_the_largest_single_currency_shortfall():
    pays = [leg(tid=i, cents=100, pay=100, recv=300) for i in range(3)]
    peak, weighted = funding(pays)
    assert peak == 300
    assert weighted == 300 * 200


def test_funding_does_not_accrue_overnight():
    # Day 0 ends short in USD. The next event is day 1. A shortfall that is
    # carried across the gap would charge a night of overdraft that never
    # happened, which multiplied the funding cost by two orders of magnitude.
    day0 = [
        leg(tid=0, day=0, cents=100, pay=10, recv=60),
        leg(tid=1, day=0, cents=0, pay=60, recv=60),
    ]
    day1 = [leg(tid=2, day=1, cents=100, pay=1500, recv=1560)]
    peak, weighted = funding(day0 + day1)
    assert peak == 100
    # Fifty minutes short inside day 0, sixty inside day 1. The 1,440 minutes
    # between the two value dates contribute nothing.
    assert weighted == 100 * 50 + 100 * 60


def test_an_atomic_leg_removes_exposure_but_not_the_currency_debit():
    # This is the whole argument for reading the two columns separately: PvP
    # settles the pair at one instant, so there is no exposure, and the currency
    # being delivered is still a debit that has to be funded.
    a = leg(cents=500, pay=400, recv=400, pvp=True)
    assert a.exposure_min == 0
    assert funding([a]) == (500, 0)


def test_funding_cost_is_annualised_on_time_not_on_the_peak():
    # One dollar short for a full year at 4 percent costs 4 cents.
    one_dollar_year = 100 * (8760 * 60)
    assert funding_cost(one_dollar_year, 400) == 4


def test_exposure_at_and_the_realized_loss_use_the_same_instant():
    absolute = 2 * 1440
    a = leg(tid=0, day=2, cp="CP-09", cents=1000, pay=absolute + 300, recv=absolute + 360)
    assert exposure_at([a], "CP-09", absolute + 330) == 1000
    assert exposure_at([a], "CP-09", absolute + 370) == 0
    assert realized_loss([a], (("CP-09", 2, 330),), 60) == 600


def test_worst_instant_is_the_minute_the_name_owes_most():
    a = leg(tid=0, cp="CP-09", cents=100, pay=100, recv=200)
    b = leg(tid=1, cp="CP-09", cents=400, pay=150, recv=250)
    assert worst_instant([a, b], "CP-09") == 150
