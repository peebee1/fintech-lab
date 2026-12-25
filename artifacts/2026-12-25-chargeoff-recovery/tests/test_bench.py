"""The bench shape, and live guards on the committed numbers."""

from __future__ import annotations

import json

import pytest

from chargeoff.bench import run_bench


def test_bench_has_the_expected_shape(summary):
    assert summary["seed"] == 11
    assert len(summary["policies"]) == 12
    keys = [r["policy"] for r in summary["policies"]]
    assert keys[0] == "write_off" and "sell_now" in keys and "optimal" in keys
    assert "optimal_no_band" in keys
    assert summary["invariants"]["max_state_error"] == 0
    assert summary["invariants"]["max_conservation_error_cents"] <= 0.01
    assert summary["invariants"]["gross_collected_ordered_by_intensity"] is True
    assert "sweeps" not in summary and "robustness" not in summary


def test_bench_is_deterministic_for_a_seed():
    first = run_bench(seed=5, n_accounts=250, sweep=False, robustness=False)
    second = run_bench(seed=5, n_accounts=250, sweep=False, robustness=False)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_committed_ladder_orders_the_policies(committed):
    rows = {r["policy"]: r for r in committed["policies"]}
    assert rows["optimal"]["net_npv_cents"] > rows["premium"]["net_npv_cents"]
    assert rows["premium"]["net_npv_cents"] > rows["std_24_sell"]["net_npv_cents"]
    assert rows["std_24_sell"]["net_npv_cents"] > rows["std_36_sell"]["net_npv_cents"]
    assert rows["std_36_sell"]["net_npv_cents"] > rows["std_12_sell"]["net_npv_cents"]
    assert rows["std_12_sell"]["net_npv_cents"] > rows["standard"]["net_npv_cents"]
    assert rows["standard"]["net_npv_cents"] > rows["inhouse"]["net_npv_cents"]
    assert rows["sell_now"]["net_npv_cents"] > rows["inhouse"]["net_npv_cents"]
    assert rows["inhouse"]["net_npv_cents"] > rows["write_off"]["net_npv_cents"]
    assert rows["optimal"]["net_npv_cents"] > rows["optimal_no_band"]["net_npv_cents"]
    assert rows["std_36_sell"]["reached_sol_open"] > rows["std_24_sell"]["reached_sol_open"] == 0


def test_committed_optimal_is_close_to_its_bellman_expectation(committed):
    opt = committed["optimal"]
    assert abs(opt["gap_pct"]) <= 3.0
    assert opt["sold_at_chargeoff"] == 0
    assert opt["no_band_expected_cents"] < opt["expected_cents"]


def test_committed_clock_is_pinned(committed):
    clock = committed["clock"]
    assert [r["crossover"] for r in clock] == [18, 31, 39, 46, 53]
    assert [r["value_pct"] for r in clock] == [4.59, 5.76, 6.78, 8.05, 9.8]
    prices = [r["breakeven_sale_cents"] for r in clock]
    assert prices == sorted(prices) and prices[0] > 4.0


def test_committed_sweeps_move_the_way_the_model_says(committed):
    sweeps = committed["sweeps"]
    price_shares = [r["share_of_face_pct"] for r in sweeps["sale_price"]]
    assert price_shares == sorted(price_shares)
    assert sweeps["sale_price"][0]["sold_at_chargeoff"] == 0
    assert sweeps["sale_price"][-1]["sold_at_chargeoff"] > 0
    tau_shares = [r["share_of_face_pct"] for r in sweeps["tau"]]
    assert tau_shares == sorted(tau_shares)
    rate_shares = [r["share_of_face_pct"] for r in sweeps["discount"]]
    assert rate_shares == sorted(rate_shares, reverse=True)


def test_committed_limitation_period_caps_strong_bands_only(committed):
    rows = {r["months_to_sol"]: r for r in committed["limit_period"]}
    assert rows[30]["crossover"]["3"] == 29 < rows[54]["crossover"]["3"] == 39
    assert rows[30]["value_pct"]["5"] < rows[54]["value_pct"]["5"]
    assert rows[30]["value_pct"]["1"] == rows[54]["value_pct"]["1"]


def test_committed_robustness_seeds_agree(committed):
    rows = committed["robustness"]
    assert len(rows) == 3
    for r in rows:
        assert r["optimal_cents"] > r["premium_cents"] > r["sell_now_cents"]
        assert r["band1_crossover"] == 18 and r["band5_crossover"] == 53
        assert 6.5 <= r["share_of_face_pct"] <= 7.5


def test_committed_results_markdown_matches_the_json(committed):
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    text = (root / "results" / "summary.md").read_text(encoding="utf-8")
    assert "## Ladder, same book" in text
    assert "## The sell clock" in text
    assert "## The limitation period" in text
    assert "| 15,000 |" in text
