"""The bench has to be reproducible, integer only, and honest about its own invariants."""

import json
from pathlib import Path

from dunning.bench import GAP_BUCKETS, WINDOW_OFFSETS, run, single_retry
from dunning.cli import render_markdown, write_results
from dunning.model import bps


def test_run_is_deterministic():
    a = run(seed=20261204, subscribers=600)
    b = run(seed=20261204, subscribers=600)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_every_invariant_holds(summary):
    failed = [name for name, ok in summary["invariants"].items() if not ok]
    assert failed == []


def test_summary_holds_no_floats(summary):
    def walk(value, path="root"):
        if isinstance(value, float):
            raise AssertionError(f"float at {path}")
        if isinstance(value, dict):
            for key, child in value.items():
                walk(child, f"{path}.{key}")
        if isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, f"{path}[{index}]")

    walk(summary)


def test_write_results_can_be_redirected_and_is_byte_identical(tmp_path):
    data = run(seed=20261204, subscribers=300)
    first = write_results(data, tmp_path / "one")
    second = write_results(data, tmp_path / "two")
    assert (first / "summary.json").read_bytes() == (second / "summary.json").read_bytes()
    assert (first / "summary.md").read_bytes() == (second / "summary.md").read_bytes()


def test_write_results_does_not_touch_the_committed_tree(tmp_path):
    results = Path(__file__).resolve().parents[1] / "results"
    before = {p.name: p.read_bytes() for p in results.glob("summary.*")} if results.exists() else {}
    write_results(run(seed=20261204, subscribers=120), tmp_path / "scratch")
    after = {p.name: p.read_bytes() for p in results.glob("summary.*")} if results.exists() else {}
    assert before == after
    assert (tmp_path / "scratch" / "summary.json").exists()


def test_window_sweep_is_monotone(book):
    sweeps = [single_retry(book, offset) for offset in WINDOW_OFFSETS]
    recovered = [row["recovered_cents"] for row in sweeps]
    assert recovered == sorted(recovered)
    assert sweeps[0]["recovered_cents"] == 0


def test_the_window_is_the_binding_control(book):
    two_days = single_retry(book, 2)
    three_weeks = single_retry(book, 21)
    assert two_days["if_recovery_bps"] < 1000
    assert three_weeks["if_recovery_bps"] > 4 * two_days["if_recovery_bps"]


def test_the_ladder_and_the_late_retry_are_not_the_same_policy(summary):
    rows = {p["key"]: p for p in summary["policies"]}
    ladder = rows["ladder_6"]
    late = rows["window_14"]
    assert late["attempts"] < ladder["attempts"]
    assert late["recovered_cents"] > ladder["recovered_cents"]


def test_the_update_channel_dominates_every_ladder(summary):
    rows = {p["key"]: p for p in summary["policies"]}
    assert rows["updater_only"]["recovered_cents"] > 4 * rows["ladder_6"]["recovered_cents"]
    assert rows["updater_code_38"]["recovered_cents"] > rows["updater_only"]["recovered_cents"]


def test_recovery_rates_match_their_totals(summary):
    for policy in summary["policies"]:
        assert policy["recovery_bps"] == bps(policy["recovered_cents"], policy["failed_cents"])
        assert policy["net_cents"] == policy["recovered_cents"] - policy["cost_cents"]


def test_payday_gap_covers_the_whole_insufficient_funds_class(summary):
    gap_total = sum(row["charges"] for row in summary["payday_gap"])
    class_row = next(c for c in summary["book"]["causes"] if c["cause"] == "insufficient_funds")
    assert gap_total == class_row["charges"]
    assert len(summary["payday_gap"]) == len(GAP_BUCKETS)


def test_policy_keys_are_unique(summary):
    keys = [p["key"] for p in summary["policies"]]
    assert len(keys) == len(set(keys))


def test_markdown_carries_the_required_sections(summary):
    text = render_markdown(summary)
    for heading in ("## Decline classes", "## Policies", "## One retry, moved later", "## Invariants"):
        assert heading in text
    assert "FAILED" not in text


def test_markdown_quotes_the_same_headline_as_the_json(summary):
    text = render_markdown(summary)
    rows = {p["key"]: p for p in summary["policies"]}
    ladder = f"{rows['ladder_6']['recovered_cents'] // 100:,}"
    assert ladder in text


def test_the_smallest_book_still_produces_a_bench():
    data = run(seed=7, subscribers=40)
    assert data["book"]["failed_charges"] > 0
    assert data["policies"]
    assert all(data["invariants"].values())
