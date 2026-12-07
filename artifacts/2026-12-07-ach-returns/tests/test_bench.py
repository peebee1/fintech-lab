"""The bench has to be deterministic, redirectable, and honest about its own tables."""

import json

from achreturns.bench import run
from achreturns.cli import render_markdown, write_results
from achreturns.model import CEILING_BPS, bps


def test_every_invariant_holds(summary):
    failed = [key for key, value in summary["invariants"].items() if not value]
    assert not failed, f"invariants failed: {failed}"


def test_the_bench_is_deterministic():
    assert run() == run()


def test_cheapest_compliant_policy_is_under_the_ceiling(summary):
    by_key = {p["key"]: p for p in summary["policies"]}
    chosen = by_key[summary["cheapest_compliant"]]
    assert chosen["key"] != "oracle"
    assert chosen["rate_bps"] <= CEILING_BPS
    compliant = [
        p for p in summary["policies"]
        if p["rate_bps"] <= CEILING_BPS and p["key"] != "oracle"
    ]
    assert all(chosen["net_cents"] >= p["net_cents"] for p in compliant)


def test_the_nearest_failing_rung_is_over_the_ceiling(summary):
    by_key = {p["key"]: p for p in summary["policies"]}
    assert by_key[summary["nearest_failing"]]["rate_bps"] > CEILING_BPS


def test_the_ladder_has_both_directions(summary):
    against = [row for row in summary["cohorts"] if row["moves_against"]]
    with_it = [row for row in summary["cohorts"] if not row["moves_against"]]
    assert against and with_it
    assert {row["key"] for row in against} == {"new_payer_screen", "amount_cap"}


def test_a_screen_tightened_never_helps_the_ratio(summary):
    base = next(p for p in summary["policies"] if p["key"] == "submit_all")
    for row in summary["screen_sweep"]:
        assert row["rate_bps"] >= base["rate_bps"]
        assert row["r01_removed"] >= row["r05_removed"]


def test_tolerating_more_returns_costs_more_of_the_ratio(summary):
    rows = summary["cap_sweep"]
    assert [r["cap"] for r in rows] == sorted(r["cap"] for r in rows)
    assert all(b["rate_bps"] >= a["rate_bps"] for a, b in zip(rows, rows[1:]))
    assert rows[0]["forgone_cents"] > 0


def test_the_cycle_table_adds_to_the_policy_total(summary):
    for policy in summary["policies"]:
        assert sum(row["submitted"] for row in policy["by_cycle"]) == policy["submitted"]
        assert sum(row["r05"] for row in policy["by_cycle"]) == policy["r05"]


def test_a_retry_improvement_is_partly_denominator(summary):
    for row in summary["retry_split"]:
        assert row["rate_without_failed_bps"] > row["rate_bps"]
        assert row["denominator_bps"] > 0
        assert row["failed_retries"] > 0


def test_net_matches_its_parts(summary):
    for policy in summary["policies"]:
        assert policy["net_cents"] == (
            policy["settled_cents"]
            - policy["fees_cents"]
            - policy["return_fees_cents"]
            - policy["campaign_cents"]
        )


def test_rates_are_reported_from_counts(summary):
    for policy in summary["policies"]:
        assert policy["rate_bps"] == bps(policy["r05"], policy["submitted"])


def test_write_results_can_be_redirected_twice(tmp_path):
    data = run()
    first = tmp_path / "one"
    second = tmp_path / "two"
    write_results(data, first)
    write_results(data, second)
    for name in ("summary.json", "summary.md"):
        assert (first / name).read_bytes() == (second / name).read_bytes()
    payload = json.loads((first / "summary.json").read_text(encoding="utf-8"))
    assert payload["seed"] == data["seed"]


def test_rendered_markdown_carries_its_sections(summary):
    text = render_markdown(summary)
    for heading in (
        "## Return classes",
        "## Policies",
        "## What each pre-emptive rule removes",
        "## Mandate age sweep",
        "## How many returns to tolerate",
        "## New payer screen sweep",
        "## The rate by cycle",
        "## What a retry counts as",
        "## Invariants",
    ):
        assert heading in text


def test_no_dash_punctuation_in_the_rendered_tables(summary):
    text = render_markdown(summary)
    assert "\u2014" not in text
    assert "\u2013" not in text


def test_a_negative_or_missing_reduction_has_no_cost_per_bp(summary):
    for policy in summary["policies"]:
        if policy["reduction_bps"] <= 0:
            assert policy["cost_per_bp_cents"] is None
        else:
            assert policy["cost_per_bp_cents"] is not None


def test_the_oracle_is_the_cheapest_rate_and_not_the_cheapest_policy(summary):
    by_key = {p["key"]: p for p in summary["policies"]}
    assert min(p["rate_bps"] for p in summary["policies"]) == by_key["oracle"]["rate_bps"]
    assert by_key["oracle"]["net_cents"] < by_key["submit_all"]["net_cents"]
