"""Shared draws, the cash identity, and the engine's end states."""

from __future__ import annotations

import pytest

from chargeoff.engine import fixed, run_policy, switched
from chargeoff.model import INHOUSE, NONE, PREMIUM, SELL, STANDARD


def test_sell_now_equals_four_percent_of_face_and_sells_everyone(small_book):
    out = run_policy(small_book.accounts, fixed(SELL), "sell_now")
    face = sum(a.face_cents for a in small_book.accounts)
    assert out.sold == out.sold_at_chargeoff == len(small_book.accounts)
    assert out.resolved == 0
    assert out.net_cash_cents == pytest.approx(0.040 * face, abs=0.05)
    assert out.net_npv_cents == pytest.approx(0.040 * face, abs=0.05)


def test_write_off_collects_only_voluntary_payments(small_book):
    out = run_policy(small_book.accounts, fixed(NONE), "write_off")
    assert out.sold == 0 and out.commission_cents == 0 and out.cost_cents == 0
    assert out.net_cash_cents == pytest.approx(out.gross_collected_cents, abs=0.01)
    assert out.gross_collected_cents > 0
    assert out.resolved < len(small_book.accounts) * 0.2


@pytest.mark.parametrize("name,decide", [
    ("write_off", fixed(NONE)),
    ("inhouse", fixed(INHOUSE)),
    ("standard", fixed(STANDARD)),
    ("premium", fixed(PREMIUM)),
    ("sell", fixed(SELL)),
    ("std_6_sell", switched(STANDARD, 6, SELL)),
])
def test_cash_identity_and_end_states(small_book, name, decide):
    out = run_policy(small_book.accounts, decide, name)
    cash = out.gross_collected_cents - out.commission_cents - out.cost_cents + out.sale_proceeds_cents
    assert out.net_cash_cents == pytest.approx(cash, abs=0.01)
    assert out.resolved + out.sold + out.open_at_horizon == len(small_book.accounts)


def test_shared_draws_keep_gross_collections_ordered_by_intensity(small_book):
    rows = {
        name: run_policy(small_book.accounts, fixed(action), name)
        for name, action in (
            ("write_off", NONE),
            ("inhouse", INHOUSE),
            ("standard", STANDARD),
            ("premium", PREMIUM),
        )
    }
    assert (
        rows["premium"].gross_collected_cents
        >= rows["standard"].gross_collected_cents
        >= rows["inhouse"].gross_collected_cents
        >= rows["write_off"].gross_collected_cents
    )
    assert rows["premium"].commission_cents > rows["standard"].commission_cents > 0
    assert rows["inhouse"].commission_cents == 0 and rows["inhouse"].cost_cents > 0


def test_nothing_is_sold_after_the_limitation_period(small_book):
    def only_before_sol(acc, age):
        assert age < acc.months_to_sol, "the engine asked for a decision after the limitation period"
        return SELL if age >= 40 else NONE

    out = run_policy(small_book.accounts, only_before_sol, "late_sell")
    could_sell = sum(1 for a in small_book.accounts if a.months_to_sol > 40)
    exposed = sum(1 for a in small_book.accounts if a.months_to_sol <= 40)
    assert out.sold <= could_sell
    assert out.sold >= could_sell - out.resolved
    assert 0 < out.reached_sol_open <= exposed


def test_the_engine_is_deterministic(small_book):
    first = run_policy(small_book.accounts, fixed(PREMIUM), "premium")
    second = run_policy(small_book.accounts, fixed(PREMIUM), "premium")
    assert first.as_dict() == second.as_dict()
