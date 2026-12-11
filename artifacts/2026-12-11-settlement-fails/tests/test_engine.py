"""One fail, hand built, so every lever has an exact expected cost."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from settlefail.engine import simulate, totals
from settlefail.model import (
    BUY_IN_DELAY_DAYS,
    BUY_IN_FEE_CENTS,
    CHASE_COST_CENTS,
    PARTIAL_COST_CENTS,
    Fail,
    Instruction,
)
from settlefail.policies import Policy

CENTS = 1_000_000  # USD 10,000


def fail(cause="unmatched", fix_days=2, isd=5, deliverable_bps=7_500, cents=CENTS):
    ins = Instruction(id=1, isd=isd, cents=cents, group="liquid", counterparty="CP-01")
    return Fail(instruction=ins, cause=cause, fix_days=fix_days, deliverable_bps=deliverable_bps)


def row(result):
    return result["rows"][0]


def test_passive_fails_for_the_exogenous_window_then_settles():
    result = simulate([fail(fix_days=2)], Policy("passive", "passive"))
    assert row(result)["fail_days"] == 2
    assert row(result)["settle_day"] == 7          # isd 5, two failing days
    assert result["unsettled"] == 0


def test_passive_penalty_is_the_rate_times_the_days():
    result = simulate([fail(fix_days=2)], Policy("passive", "passive"))
    # USD 10,000 at 1.0 bp a day for two days.
    assert result["penalty_cents"] == 200


def test_passive_funding_is_the_annual_rate_prorated():
    result = simulate([fail(fix_days=2)], Policy("passive", "passive"))
    assert result["funding_cents"] == 230         # 2 days at 1.1507 USD a day


def test_partial_release_cuts_the_base_and_charges_one_action():
    result = simulate([fail(fix_days=2)], Policy("partial", "partial", partial=True))
    # 75 percent released, so the penalty falls to a quarter.
    assert result["penalty_cents"] == 50
    assert result["ops_cents"] == PARTIAL_COST_CENTS
    assert result["partials"] == 1


def test_chase_halves_the_failing_days_on_a_single_trade():
    result = simulate([fail(fix_days=4)], Policy("chase", "chase", chase=6))
    assert row(result)["fail_days"] == 2
    assert result["actions"] == 2
    assert result["ops_cents"] == 2 * CHASE_COST_CENTS


def test_chase_without_capacity_changes_nothing():
    result = simulate([fail(fix_days=4)], Policy("chase", "chase", chase=0))
    assert row(result)["fail_days"] == 4
    assert result["actions"] == 0


def test_chase_cannot_spend_more_than_the_daily_capacity():
    fails = [fail(fix_days=6) for _ in range(20)]
    result = simulate(fails, Policy("chase", "chase", chase=3))
    assert result["actions"] <= 3 * 89


def test_buy_in_runs_on_the_deadline_not_before():
    result = simulate([fail(fix_days=20)], Policy("buyin", "buyin", buy_in=True))
    state = row(result)
    assert state["bought_in"] is True
    assert state["settle_day"] == 5 + BUY_IN_DELAY_DAYS
    assert state["fail_days"] == BUY_IN_DELAY_DAYS - 1


def test_buy_in_pays_the_spread_plus_the_fee():
    result = simulate([fail(fix_days=20)], Policy("buyin", "buyin", buy_in=True))
    # 25 bp of USD 10,000 is USD 25, plus the USD 150 fee.
    assert result["buy_in_cents"] == 2_500 + BUY_IN_FEE_CENTS


def test_a_fail_that_clears_early_never_buys_in():
    result = simulate([fail(fix_days=3)], Policy("buyin", "buyin", buy_in=True))
    assert result["bought_in"] == 0
    assert result["buy_in_cents"] == 0


def test_recall_only_pays_borrow_on_a_stock_short():
    short = simulate([fail(cause="stock_short", fix_days=9)], Policy("r", "r", recall=True))
    other = simulate([fail(cause="unmatched", fix_days=9)], Policy("r", "r", recall=True))
    assert short["borrow_cents"] > 0
    assert other["borrow_cents"] == 0


def test_recall_clears_a_short_on_the_first_failing_day():
    result = simulate([fail(cause="stock_short", fix_days=9)], Policy("r", "r", recall=True))
    assert row(result)["fail_days"] == 1
    assert result["borrow_cents"] > 0


def test_oracle_settles_on_the_intended_date_for_free():
    result = simulate([fail(fix_days=18)], Policy("o", "o", priority="instant"))
    assert row(result)["settle_day"] == 5
    assert totals(result)["total_cents"] == 0


def test_a_fail_that_cannot_settle_is_reported_not_hidden():
    result = simulate([fail(isd=88, fix_days=5)], Policy("passive", "passive"))
    assert result["unsettled"] == 1
    assert row(result)["settle_day"] == 90


def test_the_total_is_the_sum_of_its_parts():
    result = simulate([fail(fix_days=5)], Policy("partial", "partial", partial=True, chase=2))
    total = totals(result)
    assert total["total_cents"] == sum(
        total[key] for key in ("penalty_cents", "funding_cents", "borrow_cents",
                               "ops_cents", "buy_in_cents")
    )
