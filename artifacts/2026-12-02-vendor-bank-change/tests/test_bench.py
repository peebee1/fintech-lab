"""Bench invariants, the split cliff, and byte identical result writing."""

import json

from bankchange.bench import evaluate, run, threshold_side_step
from bankchange.cli import write_results
from bankchange.policies import POLICIES


def test_invariants_hold(summary):
    assert all(summary["invariants"].values())


def test_release_all_loses_the_whole_fraud_book(book, summary):
    row = next(p for p in summary["policies"] if p["id"] == "release_all")
    assert row["fraud_lost_cents"] == book.fraud_value_cents
    assert row["fraud_caught_cents"] == 0
    assert row["total_cost_cents"] == book.fraud_value_cents


def test_composite_beats_the_amount_threshold_at_the_same_staff_cost(summary):
    by_id = {p["id"]: p for p in summary["policies"]}
    composite, threshold = by_id["composite"], by_id["threshold_50k"]
    assert composite["fraud_lost_cents"] < threshold["fraud_lost_cents"]
    assert composite["recall_bps"] >= 9000
    assert composite["fraud_lost_cents"] > 0  # the callback itself leaks


def test_every_policy_conserves_fraud_value(book, summary):
    for row in summary["policies"]:
        assert row["fraud_caught_cents"] + row["fraud_lost_cents"] == book.fraud_value_cents


def test_threshold_sweep_is_monotone_in_recall(summary):
    recalls = [r["recall_bps"] for r in summary["threshold_sweep"]]
    assert recalls == sorted(recalls, reverse=True)
    assert recalls[0] > recalls[-1]


def test_split_sweep_falls_to_zero(book, summary):
    rows = {r["splits"]: r for r in summary["split_sweep"]}
    assert rows[1]["caught_50k_cents"] > 0
    assert rows[6]["caught_50k_cents"] == 0
    caught = [r["caught_50k_cents"] for r in summary["split_sweep"]]
    assert caught == sorted(caught, reverse=True)
    for splits, row in rows.items():
        assert row["caught_50k_cents"] == threshold_side_step(book.thefts, 5_000_000, splits)


def test_class_shares_add_up(summary):
    assert abs(sum(c["share_bps"] for c in summary["classes"]) - 10_000) <= 40
    assert sum(c["thefts"] for c in summary["classes"]) == 120


def test_run_is_deterministic():
    assert run() == run()


def test_write_results_is_redirectable_and_byte_identical(summary, tmp_path):
    first = write_results(summary, tmp_path / "one")
    second = write_results(summary, tmp_path / "two")
    for name in ("summary.json", "summary.md"):
        assert (first / name).read_bytes() == (second / name).read_bytes()
    parsed = json.loads((first / "summary.json").read_text(encoding="utf-8"))
    assert parsed["policies"] == summary["policies"]


def test_dual_approval_earns_nothing(book, summary):
    row = next(p for p in summary["policies"] if p["id"] == "dual_approval")
    assert row["fraud_caught_cents"] == 0
    assert row["holds"] > 0


def test_policy_rows_have_one_decision_per_payment(book, summary):
    for row in summary["policies"]:
        assert sum(row["actions"].values()) == len(book.payments)
    assert len(summary["policies"]) == len(POLICIES)


def test_holding_every_change_stays_staffable(book, summary):
    row = next(p for p in summary["policies"] if p["id"] == "bank_change_all")
    assert row["callback_calls_per_day_x100"] < 1200  # under 12 calls a day
    assert row["staff_minutes"] > 0
