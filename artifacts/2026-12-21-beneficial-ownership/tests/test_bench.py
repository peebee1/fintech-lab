"""The bench: conservation, determinism, and the shape of the tables."""

from __future__ import annotations

import json

from ownergraph.bench import render_markdown, run_bench
from ownergraph.book import SEED
from ownergraph.rules import POLICIES


def test_closure_error_is_rounding_noise(summary):
    closure = summary["closure"]
    assert closure["max_sum_error"] < 1e-12
    assert closure["max_float_exact_gap"] < 1e-12
    assert summary["book"]["truth_owners"] > summary["book"]["customers"]


def test_rules_appear_in_policy_order_and_end_at_full_look_through(summary):
    labels = [row["policy"] for row in summary["rules"]]
    assert labels == [label for label, _ in POLICIES]
    steps = [row["steps"] for row in summary["rules"]]
    assert steps == [-1 if s is None else s for _, s in POLICIES]
    direct, full = summary["rules"][0], summary["rules"][-1]
    assert direct["extra_documents_pct"] == 0.0
    assert full["extra_documents_pct"] > 0
    assert direct["documents"] == direct["entity_records"] + direct["pairs_found"]
    assert direct["customers_no_owner"] > 0
    assert full["customers_no_owner"] == 0 and full["customers_missing"] == 0


def test_threshold_sweep_meets_the_legal_line_at_twenty_five(summary):
    rows = summary["threshold_sweep"]
    assert [row["threshold_pct"] for row in rows] == sorted(row["threshold_pct"] for row in rows)
    at_legal = [row for row in rows if row["threshold_pct"] == 25.0][0]
    assert at_legal["names_beyond_legal_line"] == 0
    assert at_legal["persons_flagged"] == summary["book"]["truth_owners"]
    assert at_legal["extra_documents_pct"] == 0.0
    lower = [row for row in rows if row["threshold_pct"] == 10.0][0]
    assert lower["names_beyond_legal_line"] > 0
    assert lower["documents"] > at_legal["documents"]
    higher = [row for row in rows if row["threshold_pct"] == 50.0][0]
    assert higher["names_beyond_legal_line"] < 0


def test_near_line_count_matches_the_lower_threshold_increase(summary):
    at_ten = [row for row in summary["threshold_sweep"] if row["threshold_pct"] == 10.0][0]
    assert summary["near_line"]["pairs_10_to_25_pct"] == at_ten["names_beyond_legal_line"]
    assert 0 < summary["near_line"]["equity_held_pct_of_book"] < 100


def test_same_seed_gives_identical_bench_and_a_new_seed_moves_it(summary):
    again = run_bench(SEED)
    assert json.dumps(again, sort_keys=True) == json.dumps(summary, sort_keys=True)
    moved = run_bench(SEED + 1)
    assert moved["book"]["truth_owners"] != summary["book"]["truth_owners"] or (
        moved["rules"][0]["pairs_found"] != summary["rules"][0]["pairs_found"]
    )


def test_markdown_carries_every_table(summary):
    text = render_markdown(summary)
    for heading in ("## Book", "## Rules", "## First layer", "## Risk based lower lines", "## What the line leaves off"):
        assert heading in text
    assert "100.00%" in text
    assert "Synthetic" in text
    assert "—" not in text and "–" not in text
