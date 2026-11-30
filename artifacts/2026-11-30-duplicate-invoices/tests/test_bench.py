"""The bench, the budget and the committed results."""

from pathlib import Path

from duppay.bench import HEADLINE_THRESHOLD, REVIEW_PER_DAY, evaluate, run
from duppay.cli import write_results
from duppay.rules import flags_for


def test_every_check_passes(summary):
    failed = [c["name"] for c in summary["checks"] if not c["ok"]]
    assert not failed, failed


def test_the_review_budget_binds(summary):
    amount = next(row for row in summary["budget_queue"] if row["policy"] == "amount_30d")
    assert amount["turned_away"] > 0
    assert amount["binding_days"] > 0
    assert amount["reviewed"] < amount["flagged"]


def test_the_composite_catches_more_money_at_the_same_budget(summary):
    amount = next(row for row in summary["budget_queue"] if row["policy"] == "amount_30d")
    composite = next(row for row in summary["budget_queue"] if row["policy"].startswith("composite"))
    assert composite["caught_cents"] > amount["caught_cents"]
    assert composite["precision_bps"] > amount["precision_bps"]


def test_ordering_by_score_times_amount_beats_arrival_order(summary):
    row = summary["order_test"]["composite"]
    assert row["chosen_order_cents"] > row["arrival_order_cents"]
    assert row["chosen_order_cents"] >= row["score_order_cents"]


def test_recall_can_never_exceed_the_duplicate_book(summary):
    for row in summary["full_queue"] + summary["budget_queue"]:
        assert row["caught_cents"] <= summary["book"]["duplicate_cents"]
        assert 0 <= row["precision_bps"] <= 10_000
        assert 0 <= row["recall_bps"] <= 10_000


def test_write_results_is_deterministic_and_honours_its_argument(tmp_path, summary):
    """A default argument bound at import silently writes to committed results."""
    first = tmp_path / "one"
    second = tmp_path / "two"
    write_results(summary, first)
    write_results(summary, second)
    for name in ("summary.json", "summary.md"):
        assert (first / name).read_bytes() == (second / name).read_bytes()
    assert (Path(__file__).resolve().parents[1] / "results" / "summary.json").exists()


def test_composite_threshold_and_capacity_are_reported(summary, book, scored):
    """The two controls the README quotes must be in the payload, not derived in prose."""
    assert summary["headline_threshold_bps"] == HEADLINE_THRESHOLD
    assert summary["review_per_day"] == REVIEW_PER_DAY
    capacities = [row["per_day"] for row in summary["capacity_sweep"]]
    assert capacities == sorted(capacities)
    assert summary["capacity_sweep"][-1]["composite"]["turned_away"] == 0
    flags = flags_for(book, "composite", scored, HEADLINE_THRESHOLD)
    at_budget = evaluate(book, flags, REVIEW_PER_DAY, "value")
    assert at_budget.reviewed < at_budget.flagged
    assert at_budget.turned_away > 0
