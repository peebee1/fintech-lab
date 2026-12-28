"""The statutory rule, pinned against DOL figures and hand cases."""

from __future__ import annotations

import pytest

from garnish.rules import (
    CREDITOR_CAP_BP,
    Policy,
    annual_income_tax_for_weekly,
    apply_policy,
    creditor_headroom,
    floor_cents,
    payroll,
    support_cap_bp,
)

CREDITOR = {
    "as_served": Policy("as_served", "as served", base="gross", cap_bps=10000,
                        use_floor=False, support_separate=False, aggregate="all"),
    "gross": Policy("gross", "gross", base="gross", use_floor=False, support_separate=True),
    "takehome": Policy("takehome", "takehome", base="net", use_floor=False, support_separate=True),
    "no_floor": Policy("no_floor", "no floor", use_floor=False, support_separate=True),
    "per_order": Policy("per_order", "per order", use_floor=True, support_separate=True,
                        aggregate="per_order"),
    "single_floor": Policy("single_floor", "single floor", use_floor=True,
                           support_separate=False, aggregate="all"),
    "statutory": Policy("statutory", "statutory"),
}


def view(gross=0, disposable=0, net=0):
    return {"gross_cents": gross, "disposable_cents": disposable, "net_cents": net}


def order(seq, kind, requested, supports_other=False, arrears=False):
    return {"seq": seq, "kind": kind, "requested": requested,
            "supports_other": supports_other, "arrears": arrears}


def test_floor_is_thirty_times_the_minimum_wage():
    assert floor_cents() == 21750
    assert floor_cents(1500) == 45000


def test_fact_sheet_thirty_bands():
    """No garnishment at or below 217.50, excess to 290, 25 percent from 290."""
    assert creditor_headroom(10000) == 0
    assert creditor_headroom(21750) == 0
    assert creditor_headroom(25000) == 3250
    assert creditor_headroom(28999) == 7249
    assert creditor_headroom(29000) == 7250
    assert creditor_headroom(37000) == 9250


def test_no_floor_is_a_flat_25_percent():
    assert 25000 * CREDITOR_CAP_BP // 10000 == 6250
    assert creditor_headroom(25000) == 3250


@pytest.mark.parametrize(
    "supports_other,arrears,expected",
    [(True, False, 5000), (True, True, 5500), (False, False, 6000), (False, True, 6500)],
)
def test_support_cap_tiers(supports_other, arrears, expected):
    assert support_cap_bp(supports_other, arrears) == expected


def test_tax_and_disposable_earnings():
    assert annual_income_tax_for_weekly(40000) == 1115
    plain = payroll(40000)
    assert plain == {"fica_cents": 3060, "fit_cents": 1115,
                     "disposable_cents": 35825, "net_cents": 35825}
    with_deductions = payroll(60000, 3000, 5000)
    assert with_deductions == {"fica_cents": 4590, "fit_cents": 2319,
                               "disposable_cents": 53091, "net_cents": 45091}
    assert with_deductions["disposable_cents"] - with_deductions["net_cents"] == 8000


def test_policy_validation():
    with pytest.raises(ValueError):
        Policy("bad", "bad", base="gross", use_floor=True)
    with pytest.raises(ValueError):
        Policy("bad", "bad", base="cash")
    with pytest.raises(ValueError):
        Policy("bad", "bad", aggregate="some")


def test_statutory_caps_one_order_and_keeps_support_separate():
    creditor = [order(0, "creditor", 10000)]
    assert apply_policy(CREDITOR["statutory"], view(36000, 30000, 28000), creditor, 21750) == {0: 7500}
    both = [order(0, "creditor", 10000), order(1, "support", 20000, supports_other=True)]
    out = apply_policy(CREDITOR["statutory"], view(36000, 30000, 28000), both, 21750)
    assert out == {0: 7500, 1: 15000}


def test_a_single_cap_cuts_support_and_the_floor_does_not_protect_it():
    both = [order(0, "creditor", 10000), order(1, "support", 20000, supports_other=True)]
    check = view(36000, 30000, 28000)
    single = apply_policy(CREDITOR["single_floor"], check, both, 21750)
    assert sum(single.values()) == 7500 and single[1] < 15000
    low = [order(0, "creditor", 5000), order(1, "support", 10000)]
    assert apply_policy(CREDITOR["statutory"], view(24000, 20000, 19000), low, 21750) == {0: 0, 1: 10000}


def test_competing_creditor_orders_share_one_headroom():
    both = [order(0, "creditor", 6000), order(1, "creditor", 6000)]
    check = view(42000, 36000, 33000)
    assert apply_policy(CREDITOR["statutory"], check, both, 21750) == {0: 6000, 1: 3000}
    assert apply_policy(CREDITOR["per_order"], check, both, 21750) == {0: 6000, 1: 6000}


@pytest.mark.parametrize(
    "supports_other,arrears,expected",
    [(True, False, 20000), (True, True, 22000), (False, False, 24000), (False, True, 26000)],
)
def test_support_tier_caps_are_pinned(supports_other, arrears, expected):
    active = [order(0, "support", 30000, supports_other=supports_other, arrears=arrears)]
    out = apply_policy(CREDITOR["statutory"], view(48000, 40000, 37000), active, 21750)
    assert out == {0: expected}


def test_base_and_floor_errors_go_in_different_directions():
    check = view(36000, 30000, 26000)
    active = [order(0, "creditor", 10000)]
    assert apply_policy(CREDITOR["statutory"], check, active, 21750) == {0: 7500}
    assert apply_policy(CREDITOR["gross"], check, active, 21750) == {0: 9000}
    assert apply_policy(CREDITOR["takehome"], check, active, 21750) == {0: 6500}
    low = view(27000, 24000, 22000)
    assert apply_policy(CREDITOR["no_floor"], low, active, 21750) == {0: 6000}
    assert apply_policy(CREDITOR["statutory"], low, active, 21750) == {0: 2250}
    assert apply_policy(CREDITOR["as_served"], view(40000, 30000, 27000),
                        [order(0, "creditor", 12000), order(1, "support", 25000, supports_other=True)],
                        21750) == {0: 12000, 1: 25000}


@pytest.mark.parametrize("name", list(CREDITOR))
def test_no_policy_ever_withholds_more_than_ordered(name):
    active = [order(0, "creditor", 4000), order(1, "creditor", 4000),
              order(2, "support", 9000, supports_other=True)]
    out = apply_policy(CREDITOR[name], view(30000, 24000, 21000), active, 21750)
    assert set(out) == {0, 1, 2}
    for item in active:
        assert 0 <= out[item["seq"]] <= item["requested"]
