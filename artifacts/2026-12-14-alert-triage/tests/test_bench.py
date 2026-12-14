"""Bench output: shape, reproducibility, and no writes into committed results."""

from __future__ import annotations

import json

from alerttriage.bench import ANALYST_SWEEP, render_markdown, run, write_results


def test_every_policy_runs_at_every_capacity(bench):
    assert len(bench["rows"]) == 4 * len(ANALYST_SWEEP)
    seen = {(row["policy"], row["analysts"]) for row in bench["rows"]}
    assert len(seen) == 4 * len(ANALYST_SWEEP)


def test_headline_names_the_defect(bench):
    head = bench["headline"]
    assert head["alerts"] > 0
    assert head["breaches"]["deadline"] == 0
    assert head["breaches"]["fifo"] > 0
    assert head["breaches"]["score"] > 0
    assert head["catch_rate"]["tiered"] < head["catch_rate"]["deadline"]
    assert head["screened_suspicious"]["tiered"] > 0


def test_sweep_starts_under_capacity_and_ends_above_it(bench):
    fifo = [row for row in bench["rows"] if row["policy"] == "fifo"]
    assert fifo[0]["breaches"] > 0
    assert fifo[-1]["breaches"] == 0
    assert fifo[0]["utilization"] > fifo[-1]["utilization"]


def test_markdown_has_the_sections_a_reader_needs(bench):
    text = render_markdown(bench)
    assert "Full sweep" in text
    assert "Zero breach capacity" in text
    assert "Truly suspicious alerts" in text
    assert "Breach mix for every policy" in text


def test_write_results_is_byte_stable_in_a_temp_directory(tmp_path):
    """A default argument bound at import time would ignore tmp_path.

    Two writes in the same directory must produce identical bytes, and neither
    write may touch the committed results directory.
    """
    first = write_results(directory=tmp_path)
    a_json = (tmp_path / "summary.json").read_bytes()
    a_md = (tmp_path / "summary.md").read_bytes()
    second = write_results(directory=tmp_path)
    assert (tmp_path / "summary.json").read_bytes() == a_json
    assert (tmp_path / "summary.md").read_bytes() == a_md
    assert first == second
    assert json.loads(a_json)["headline"]["alerts"] == first["headline"]["alerts"]
