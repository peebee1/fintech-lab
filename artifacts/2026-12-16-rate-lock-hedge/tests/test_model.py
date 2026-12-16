"""The shock ladder: signs, identities and the option's asymmetry."""

from __future__ import annotations

import pytest

from ratelock.model import (
    DURATION,
    HEDGE_RATIOS,
    ORIGINATION_MARGIN,
    SHOCK_BPS,
    Lock,
    rate_pnl,
    shock_pnl,
)


def test_zero_shock_leaves_only_the_origination_margin():
    book = [
        Lock(day=0, amount=300_000.0, threshold=0.4, baseline_exit=None),
        Lock(day=0, amount=200_000.0, threshold=0.6, baseline_exit=12),
    ]
    for ratio in HEDGE_RATIOS:
        row = shock_pnl(book, 0, ratio)
        assert row["rate_pnl"] == pytest.approx(0.0, abs=1e-9)
        assert row["margin"] == pytest.approx(ORIGINATION_MARGIN * 300_000.0)
        assert row["total"] == pytest.approx(row["margin"], abs=1e-9)
        assert row["closed"] == 1
        assert row["fell_life"] == 1
        assert row["fell_rate"] == 0


def test_closed_and_fallen_legs_have_opposite_hedge_signs():
    amount = 400_000.0
    scale = amount * DURATION * 0.5 / 100.0
    assert rate_pnl(amount, 0.5, 0.0, True) == pytest.approx(-scale)
    assert rate_pnl(amount, 0.5, 1.0, True) == pytest.approx(0.0)
    assert rate_pnl(amount, 0.5, 0.25, True) == pytest.approx(-0.75 * scale)
    assert rate_pnl(amount, 0.5, 0.0, False) == pytest.approx(0.0)
    assert rate_pnl(amount, 0.5, 0.25, False) == pytest.approx(0.25 * scale)


def test_selloff_hurts_the_unhedged_book_more_than_the_hedged_one(small_book):
    unhedged = shock_pnl(small_book, 100, 0.0)
    hedged = shock_pnl(small_book, 100, 1.0)
    assert unhedged["total"] < 0
    assert hedged["total"] > unhedged["total"]
    assert hedged["fell_rate"] == 0
    assert hedged["pull_through"] == pytest.approx(unhedged["pull_through"])


def test_rally_costs_the_full_hedge_and_pays_the_unhedged_book(small_book):
    unhedged = shock_pnl(small_book, -100, 0.0)
    hedged = shock_pnl(small_book, -100, 1.0)
    assert hedged["total"] < 0
    assert unhedged["total"] > hedged["total"]
    assert unhedged["total"] > 0
    assert hedged["fell_rate"] > 0


def test_pull_through_falls_as_the_rally_deepens(small_book):
    values = [shock_pnl(small_book, shock, 0.0)["pull_through"]
              for shock in (-100, -50, -25, 0, 50, 100)]
    assert values[0] < values[1] < values[2] < values[3]
    assert values[3] == values[4] == values[5]


def test_every_shock_row_accounts_for_every_lock(small_book):
    for shock in SHOCK_BPS:
        for ratio in HEDGE_RATIOS:
            row = shock_pnl(small_book, shock, ratio)
            assert row["closed"] + row["fell_rate"] + row["fell_life"] == len(small_book)
            assert 0.0 <= row["pull_through"] <= 1.0
            assert row["total"] == pytest.approx(row["rate_pnl"] + row["margin"])


def test_no_single_ratio_dominates_both_tails(small_book):
    full_hedge_worst = min(
        shock_pnl(small_book, shock, 1.0)["total"] for shock in (-100, 0, 100))
    no_hedge_worst = min(
        shock_pnl(small_book, shock, 0.0)["total"] for shock in (-100, 0, 100))
    mid_worst = min(
        shock_pnl(small_book, shock, 0.5)["total"] for shock in (-100, 0, 100))
    assert mid_worst > full_hedge_worst
    assert mid_worst > no_hedge_worst
