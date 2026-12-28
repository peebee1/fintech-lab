"""The audit ladder: pinned numbers, invariants, controls that bind, sweeps."""

from __future__ import annotations

import json

from garnish.bench import run_bench


def by_name(summary):
    return {row["policy"]: row for row in summary["policies"]}


def test_book_numbers_are_pinned(summary):
    book = summary["book"]
    assert (book["workers"], book["weeks"], book["checks"]) == (2500, 52, 130000)
    assert book["gross_cents"] == 9_124_301_105
    assert book["disposable_cents"] == 7_819_850_769
    assert book["net_cents"] == 7_065_713_524
    assert (book["median_gross_cents"], book["median_disposable_cents"]) == (57200, 50683)
    assert (book["median_disposable_share_bp"], book["median_net_share_bp"]) == (8837, 9078)
    assert book["floor_cents"] == 21750


def test_all_invariants_hold_and_every_control_bites(summary):
    inv = summary["invariants"]
    assert inv["policy_runs"] == len(summary["policies"]) == 8
    assert all(value == 0 for key, value in inv.items() if key != "policy_runs"), inv
    binds = summary["binds"]
    for key in ("floor_exempt_checks", "floor_partial_checks", "creditor_cap_binding_checks",
                "support_cap_binding_checks", "multi_creditor_headroom_binding_checks",
                "stacked_support_creditor_checks"):
        assert binds[key] > 0, key
    assert binds["creditor_cap_binding_checks"] == 1334
    assert binds["support_cap_binding_checks"] == 895


def test_ladder_pins(summary):
    rows = by_name(summary)
    stat = rows["statutory"]
    assert stat["audit"] is None
    assert (stat["withheld_cents"], stat["support_cents"], stat["creditor_cents"]) == (
        104_620_046, 84_772_446, 19_847_600)

    gross = rows["creditor_gross"]["audit"]
    assert (gross["creditor_over_cents"], gross["creditor_over_checks"]) == (3_176_000, 1334)
    assert gross["support_over_cents"] == 0 and gross["support_under_cents"] == 0
    assert gross["workers_creditor_over"] == 105

    no_floor = rows["creditor_no_floor"]["audit"]
    assert (no_floor["creditor_over_cents"], no_floor["creditor_over_checks"]) == (1_751_532, 577)
    assert no_floor["workers_creditor_over"] == 32

    take_home = rows["creditor_takehome"]["audit"]
    assert (take_home["creditor_over_cents"], take_home["creditor_under_cents"]) == (1_401_228, 1_418_180)
    assert take_home["support_under_cents"] == 0

    per_order = rows["creditor_per_order"]["audit"]
    assert (per_order["creditor_over_cents"], per_order["creditor_over_checks"]) == (701_740, 109)
    assert per_order["support_under_cents"] == 0

    single_floor = rows["single_cap_floor"]["audit"]
    assert (single_floor["support_under_cents"], single_floor["support_under_checks"]) == (
        31_893_992, 3372)
    assert single_floor["workers_support_under"] == 88
    assert single_floor["creditor_over_cents"] == 0

    single = rows["single_cap"]["audit"]
    assert (single["support_under_cents"], single["creditor_over_cents"]) == (30_363_936, 1_397_862)
    served = rows["as_served"]["audit"]
    assert (served["support_over_cents"], served["creditor_over_cents"]) == (10_797_420, 11_441_958)


def test_every_policy_is_scored_on_the_same_schedule_and_reconciles(summary):
    rows = by_name(summary)
    assert len({p["active_checks"] for p in summary["policies"]}) == 1
    statutory = rows["statutory"]["withheld_cents"]
    for row in summary["policies"]:
        audit = row["audit"]
        if audit is None:
            continue
        assert audit["net_difference_cents"] == (
            audit["support_over_cents"] - audit["support_under_cents"]
            + audit["creditor_over_cents"] - audit["creditor_under_cents"])
        assert audit["net_difference_cents"] == row["withheld_cents"] - statutory


def test_statutory_blocks_are_pinned(summary):
    floor = summary["floor"]
    assert (floor["exempt"]["checks"], floor["exempt"]["withheld_cents"]) == (272, 0)
    assert (floor["partial"]["withheld_cents"], floor["partial"]["no_floor_cents"]) == (1_280_896, 2_017_865)
    assert (floor["floor_cents"], floor["partial_upper_cents"]) == (21750, 29000)

    support = summary["support"]
    assert (support["workers"], support["withheld_cents"]) == (103, 84_772_446)
    assert support["cap_binds"]["checks"] == 895
    assert support["cap_binds"]["short_cents"] == 16_420_036
    assert support["max_share_bp"] == 6499
    assert set(support["cap_workers"]) == {"50", "55", "60", "65"}
    assert sum(support["cap_workers"].values()) == 103

    stacking = summary["stacking"]
    assert (stacking["checks"], stacking["workers"]) == (436, 36)
    assert (stacking["max_share_bp"], stacking["mean_share_bp"]) == (8499, 6530)
    assert (stacking["over_50_checks"], stacking["over_65_checks"]) == (372, 202)

    cap = summary["creditor_cap"]
    assert (cap["requested_cents"], cap["withheld_cents"], cap["blocked_cents"]) == (
        34_421_285, 19_847_600, 14_573_685)
    assert cap["binding_checks"] == 1334
    multi = summary["multi_creditor"]
    assert (multi["checks"], multi["headroom_binding_checks"]) == (121, 118)
    assert multi["per_order_extra_cents"] == 701_740


def test_floor_sweep_holds_the_schedule_and_is_monotone(summary):
    rows = summary["floor_sweep"]
    assert [r["min_wage_cents"] for r in rows] == [725, 1000, 1200, 1500]
    assert (rows[0]["creditor_withheld_cents"], rows[0]["exempt_checks"]) == (19_847_600, 272)
    assert (rows[0]["partial_checks"], rows[0]["creditor_requested_cents"]) == (330, 34_421_285)
    assert rows[-1]["floor_cents"] == 45000
    assert (rows[-1]["exempt_checks"], rows[-1]["creditor_withheld_cents"]) == (1469, 9_762_493)
    assert all(r["creditor_no_floor_cents"] == 21_599_132 for r in rows)
    for earlier, later in zip(rows, rows[1:]):
        assert earlier["creditor_withheld_cents"] >= later["creditor_withheld_cents"]
        assert earlier["exempt_checks"] <= later["exempt_checks"]


def test_cap_sweep_binds_and_saturates(summary):
    rows = summary["cap_sweep"]
    assert [r["cap_bps"] for r in rows] == [1500, 2000, 2500, 3000, 3500]
    assert rows[2]["creditor_withheld_cents"] == 19_847_600
    assert (rows[0]["creditor_withheld_cents"], rows[-1]["creditor_withheld_cents"]) == (
        13_680_702, 22_396_562)
    assert [r["max_share_bp"] for r in rows] == [7499, 7999, 8499, 8999, 8999]
    assert all(r["support_cents"] == 84_772_446 for r in rows)
    for earlier, later in zip(rows, rows[1:]):
        assert earlier["creditor_withheld_cents"] <= later["creditor_withheld_cents"]
    assert rows[-1]["creditor_withheld_cents"] - rows[-2]["creditor_withheld_cents"] < (
        rows[1]["creditor_withheld_cents"] - rows[0]["creditor_withheld_cents"])
    assert rows[0]["over_50_checks"] == 794 and rows[-1]["max_share_bp"] == 8999


def test_bench_is_deterministic():
    assert json.dumps(run_bench(), sort_keys=True) == json.dumps(run_bench(), sort_keys=True)
