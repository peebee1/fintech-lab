"""The Bellman table: what it plans, when it sells, and what moves it."""

from __future__ import annotations

import pytest

from chargeoff.book import BAND_MULT
from chargeoff.model import (
    ACTIONS,
    BASE,
    CODES,
    FEE,
    INHOUSE,
    PREMIUM,
    SELL,
    STANDARD,
    discount,
    plan_account,
    sale_price,
)

GRID = [(band, sol) for band in range(1, 6) for sol in (30, 42, 54, 66, 114)]


def test_sale_price_is_zero_at_and_after_the_limitation_period():
    assert sale_price(0, 54) == pytest.approx(0.040)
    assert sale_price(54, 54) == 0.0
    assert sale_price(60, 54) == 0.0
    assert sale_price(20, 54) < sale_price(10, 54) < sale_price(0, 54)


def test_discount_falls_with_age():
    assert discount(0) == pytest.approx(1.0)
    assert discount(12) == pytest.approx(1 / 1.08)


def test_sell_clock_by_band_is_pinned():
    crossovers = {
        band: plan_account(150000, BAND_MULT[band - 1], 54).crossover for band in range(1, 6)
    }
    assert crossovers == {1: 18, 2: 31, 3: 39, 4: 46, 5: 53}


def test_the_plan_is_premium_then_sell_everywhere_on_the_grid():
    for band, sol in GRID:
        plan = plan_account(150000, BAND_MULT[band - 1], sol)
        assert plan.crossover is not None
        actions = [ACTIONS[c] for c in plan.actions]
        assert set(actions[: plan.crossover]) == {PREMIUM}
        assert set(actions[plan.crossover:]) == {SELL}
        assert INHOUSE not in actions and STANDARD not in actions


def test_value_at_chargeoff_by_band_is_pinned():
    values = [round(plan_account(150000, m, 54).value0 * 100, 2) for m in BAND_MULT]
    assert values == [4.59, 5.76, 6.78, 8.05, 9.8]


def test_higher_sale_price_raises_value_and_a_weak_band_sells_at_chargeoff():
    weak = plan_account(150000, BAND_MULT[0], 54, sale0=0.10)
    strong = plan_account(150000, BAND_MULT[4], 54, sale0=0.10)
    assert ACTIONS[weak.actions[0]] == SELL
    assert ACTIONS[strong.actions[0]] != SELL
    assert plan_account(150000, 1.0, 54, sale0=0.10).value0 > plan_account(150000, 1.0, 54).value0


def test_faster_decay_lowers_value_and_a_higher_discount_lowers_it_more():
    base = plan_account(150000, 1.0, 54).value0
    assert plan_account(150000, 1.0, 54, tau=12.0).value0 < base
    assert plan_account(150000, 1.0, 54, tau=24.0).value0 > base
    assert plan_account(150000, 1.0, 54, rate=0.15).value0 < base
    assert plan_account(150000, 1.0, 54, rate=0.0).value0 > base


def test_the_limitation_period_caps_the_sell_clock_for_strong_bands():
    near = plan_account(150000, BAND_MULT[2], 30)
    far = plan_account(150000, BAND_MULT[2], 54)
    assert near.crossover == 29 < far.crossover == 39
    assert near.value0 < far.value0
    # A weak band sells before either limitation, so its value is identical.
    assert plan_account(150000, BAND_MULT[0], 30).value0 == plan_account(
        150000, BAND_MULT[0], 54
    ).value0


def test_premium_dominates_standard_and_its_fee_ceiling_is_about_45_percent():
    premium_net = BASE[PREMIUM] * (1.0 - FEE[PREMIUM])
    standard_net = BASE[STANDARD] * (1.0 - FEE[STANDARD])
    assert premium_net > standard_net
    ceiling = 1.0 - standard_net / BASE[PREMIUM]
    assert ceiling == pytest.approx(0.453, abs=0.001)
    assert FEE[PREMIUM] < ceiling


def test_action_codes_round_trip():
    for name, code in CODES.items():
        assert ACTIONS[code] == name
