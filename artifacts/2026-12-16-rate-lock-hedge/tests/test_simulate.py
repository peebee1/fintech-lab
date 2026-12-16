"""Exits, the static hedge identity, the delta model and the analytic option."""

from __future__ import annotations

import pytest

from ratelock.model import (
    DURATION,
    HEDGE_RATIOS,
    LOCK_DAYS,
    ORIGINATION_MARGIN,
    Lock,
)
from ratelock.simulate import (
    DeltaModel,
    affine_components,
    analytic_option_value,
    daily_pnl,
    exit_totals,
    expected_pull_through,
    make_path,
    resolve_exits,
    static_margin,
    static_rate_pnl,
    threshold_quantiles,
)

FLAT = [4.0] * (30 + LOCK_DAYS)


def test_flat_path_closes_everything_but_the_life_events(small_book):
    exits = resolve_exits(small_book, FLAT)
    life = sum(1 for lock in small_book if lock.baseline_exit is not None)
    totals = exit_totals(exits)
    assert totals["closed"] == len(small_book) - life
    assert totals["fell_rate"] == 0
    assert totals["fell_life"] == life
    assert totals["closed"] + totals["fell_rate"] + totals["fell_life"] == len(small_book)
    assert all(ex.delta_pp == 0.0 for ex in exits)
    assert all(ex.closed == (ex.cause == "closed") for ex in exits)
    for ratio in HEDGE_RATIOS:
        assert static_rate_pnl(exits, ratio) == pytest.approx(0.0, abs=1e-6)
    closed_volume = sum(ex.lock.amount for ex in exits if ex.closed)
    assert totals["margin"] == pytest.approx(ORIGINATION_MARGIN * closed_volume)


def test_a_rate_rally_triggers_fallout_on_the_first_breach():
    lock = Lock(day=0, amount=100_000.0, threshold=0.3, baseline_exit=None)
    path = [4.0] + [3.6] * LOCK_DAYS
    exits = resolve_exits([lock], path)
    ex = exits[0]
    assert ex.exit_day == 1
    assert ex.closed is False
    assert ex.cause == "rate"
    assert ex.delta_pp == pytest.approx(-0.4)
    scale = 100_000.0 * DURATION * 0.4 / 100.0
    assert static_rate_pnl(exits, 1.0) == pytest.approx(-scale)
    assert static_rate_pnl(exits, 0.0) == pytest.approx(0.0)
    assert static_rate_pnl(exits, 0.5) == pytest.approx(-0.5 * scale)


def test_a_selloff_closes_the_loan_and_the_full_hedge_offsets_it():
    lock = Lock(day=0, amount=100_000.0, threshold=0.3, baseline_exit=None)
    path = [4.0] + [4.5] * LOCK_DAYS
    exits = resolve_exits([lock], path)
    ex = exits[0]
    assert ex.exit_day == LOCK_DAYS
    assert ex.closed is True
    assert ex.cause == "closed"
    assert ex.delta_pp == pytest.approx(0.5)
    assert static_rate_pnl(exits, 1.0) == pytest.approx(0.0, abs=1e-9)
    assert static_rate_pnl(exits, 0.0) == pytest.approx(-100_000.0 * DURATION * 0.5 / 100.0)
    assert static_margin(exits) == pytest.approx(ORIGINATION_MARGIN * 100_000.0)


def test_life_event_exits_on_its_day_even_when_rates_are_flat():
    lock = Lock(day=0, amount=50_000.0, threshold=0.9, baseline_exit=10)
    exits = resolve_exits([lock], FLAT)
    ex = exits[0]
    assert ex.exit_day == 10
    assert ex.closed is False
    assert ex.cause == "life"
    assert ex.delta_pp == 0.0


def test_affine_identity_holds_for_every_ratio(small_exits):
    base, unit = affine_components(small_exits)
    for ratio in HEDGE_RATIOS:
        assert static_rate_pnl(small_exits, ratio) == pytest.approx(
            base + ratio * unit, rel=1e-9, abs=1e-6)


def test_unhedged_rate_pnl_is_zero_for_a_fallen_lock():
    lock = Lock(day=0, amount=250_000.0, threshold=0.3, baseline_exit=None)
    rally = [4.0] + [3.5] * LOCK_DAYS
    selloff = [4.0] + [4.8] * LOCK_DAYS
    fallen = resolve_exits([lock], rally)
    closed = resolve_exits([lock], selloff)
    assert static_rate_pnl(fallen, 0.0) == pytest.approx(0.0)
    assert static_rate_pnl(closed, 0.0) == pytest.approx(
        -250_000.0 * DURATION * 0.8 / 100.0)


def test_make_path_is_deterministic_and_long_enough():
    a = make_path(42, 120)
    b = make_path(42, 120)
    assert a == b
    assert len(a) == 120
    assert a != make_path(43, 120)


def test_threshold_prior_quantiles_are_ordered_and_inside_bounds():
    quantiles = threshold_quantiles()
    assert list(quantiles) == sorted(quantiles)
    assert quantiles[0] >= 0.10
    assert quantiles[-1] <= 3.0
    assert quantiles[0] < 0.25 < quantiles[-1]


def test_delta_survival_starts_at_the_expected_pull_through():
    model = DeltaModel()
    h0 = expected_pull_through(model)
    assert model.survival(0.0, 0.0, LOCK_DAYS) == pytest.approx(h0)
    assert 0.6 < h0 < 0.9
    assert model.baseline_stay(LOCK_DAYS) == pytest.approx(1.0 - 0.10)


def test_delta_survival_moves_the_right_way_with_rates_and_time():
    model = DeltaModel()
    assert model.survival(0.0, -0.5, 20) > model.survival(0.0, 0.0, 20)
    assert model.survival(0.0, 0.0, 20) > model.survival(0.0, 0.0, LOCK_DAYS)
    assert model.survival(0.8, 0.8, 20) < model.survival(0.0, 0.0, 20)
    assert model.survival(0.0, 0.0, 1) > 0.0
    assert model.survival(5.0, 0.0, 20) == 0.0
    assert model.cache


def test_daily_series_sum_to_the_static_pnl(small_book, small_path, small_exits):
    margin = static_margin(small_exits)
    static_h = expected_pull_through()
    for policy, ratio in (("unhedged", 0.0), ("full", 1.0),
                          ("static_pull_through", static_h)):
        series = daily_pnl(small_book, small_path, policy, static_h=static_h,
                           exits=small_exits)
        assert sum(series) == pytest.approx(static_rate_pnl(small_exits, ratio) + margin,
                                            rel=1e-9, abs=1e-6)


def test_delta_hedge_starts_from_expected_pull_through_on_a_selloff():
    lock = Lock(day=0, amount=100_000.0, threshold=3.0, baseline_exit=None)
    path = [4.0] + [4.5] * LOCK_DAYS
    exits = resolve_exits([lock], path)
    h0 = expected_pull_through()
    series = daily_pnl([lock], path, "delta", exits=exits)
    expected = (h0 - 1.0) * 100_000.0 * DURATION * 0.5 / 100.0 + ORIGINATION_MARGIN * 100_000.0
    assert sum(series) == pytest.approx(expected, rel=1e-6, abs=1e-2)


def test_analytic_option_value_converges_at_the_two_limits():
    cheap = [Lock(day=0, amount=200_000.0, threshold=0.001, baseline_exit=None)]
    value = analytic_option_value(cheap)
    ceiling = 0.001 / 100.0 * DURATION * 200_000.0
    assert 0.99 < value / ceiling <= 1.0

    hopeless = [Lock(day=0, amount=200_000.0, threshold=3.0, baseline_exit=None)]
    assert analytic_option_value(hopeless) < 1e-6


def test_analytic_option_value_peaks_near_one_standard_deviation():
    thresholds = (0.05, 0.10, 0.25, 0.50, 1.00, 2.00)
    values = [
        analytic_option_value([Lock(day=0, amount=200_000.0, threshold=t,
                                    baseline_exit=None)])
        for t in thresholds
    ]
    peak = values.index(max(values))
    assert thresholds[peak] == 0.25
    assert values[peak] > values[0] > 0
    assert all(a > b for a, b in zip(values[2:], values[3:]))
