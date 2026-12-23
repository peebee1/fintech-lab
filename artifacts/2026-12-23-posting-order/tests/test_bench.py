"""The bench aggregates add up, the sweeps move monotonically, and the invariants hold."""

from __future__ import annotations

from posting.bench import run_bench
from posting.render import render_markdown


def test_run_bench_is_deterministic():
    one = run_bench(seed=3, n_accounts=25, days=60)
    two = run_bench(seed=3, n_accounts=25, days=60)
    assert one == two


def test_invariants_hold_on_the_bench(summary):
    inv = summary["invariants"]
    assert inv["max_ledger_imbalance_cents"] == 0
    assert inv["item_identity_breaks"] == 0
    assert inv["credits_identical_across_policies"] is True
    assert inv["posted_plus_returned_match_presented"] is True
    assert inv["cap_binds"] is True


def test_ordering_buckets_add_up(summary):
    ordering = summary["ordering"]
    assert sum(b["h2l_count"] for b in ordering["buckets"]) == ordering["h2l_fee_count"]
    assert sum(b["chrono_count"] for b in ordering["buckets"]) == ordering["chrono_fee_count"]
    assert sum(b["delta_count"] for b in ordering["buckets"]) == (
        ordering["h2l_fee_count"] - ordering["chrono_fee_count"]
    )
    assert ordering["delta_cents"] == ordering["h2l_fees_cents"] - ordering["chrono_fees_cents"]
    assert sum(b["h2l_cents"] for b in ordering["buckets"]) == ordering["h2l_fees_cents"]
    assert sum(b["chrono_cents"] for b in ordering["buckets"]) == ordering["chrono_fees_cents"]


def test_incidence_covers_every_account_and_fee_dollar(summary):
    rows = summary["incidence"]
    ordering = summary["ordering"]
    assert sum(r["accounts"] for r in rows) == summary["book"]["accounts"]
    assert sum(r["h2l_fees_cents"] for r in rows) == ordering["h2l_fees_cents"]
    assert sum(r["chrono_fees_cents"] for r in rows) == ordering["chrono_fees_cents"]
    assert abs(sum(r["share_of_h2l_pct"] for r in rows) - 100.0) < 0.5
    openings = [r["mean_opening_cents"] for r in rows]
    assert openings == sorted(openings)


def test_buffer_non_increasing_and_cap_non_decreasing(summary):
    buffer_rows = summary["buffer_sweep"]["buffer"]
    assert [r["value"] for r in buffer_rows] == sorted(r["value"] for r in buffer_rows)
    assert [r["fees_cents"] for r in buffer_rows] == sorted(
        (r["fees_cents"] for r in buffer_rows), reverse=True
    )
    cap_rows = summary["cap_sweep"]["chronological"]
    assert [r["value"] for r in cap_rows] == sorted(r["value"] for r in cap_rows)
    assert [r["fees_cents"] for r in cap_rows] == sorted(r["fees_cents"] for r in cap_rows)


def test_buffer_sweep_stays_below_the_limit(summary):
    assert max(r["value"] for r in summary["buffer_sweep"]["buffer"]) < summary["book"]["limit_cents"]


def test_episode_stats_are_sane(summary):
    for key in ("high_to_low", "chronological"):
        ep = summary["episodes"][key]
        assert ep["episodes"] > 0
        assert ep["with_fee"] <= ep["episodes"]
        assert ep["censored"] >= 0
        assert ep["median_days"] >= 1
        assert ep["median_apr_pct"] > 0
        assert ep["p90_apr_pct"] >= ep["median_apr_pct"]


def test_credit_line_costs_a_fraction_of_the_fees(summary):
    line = summary["credit_line"]
    assert line["interest_cents"] > 0
    assert line["chrono_times_interest"] > 1
    chrono = next(p for p in summary["policies"] if p["policy"] == "chrono")
    assert chrono["fees_cents"] == line["chrono_fees_cents"]
    assert line["h2l_fees_cents"] == summary["ordering"]["h2l_fees_cents"]


def test_render_markdown_carries_the_sections_and_numbers(summary):
    text = render_markdown(summary)
    for heading in ("## Book", "## Policies", "## Ordering, same book", "## Buffer sweep", "## Invariants"):
        assert heading in text
    assert "$" in text
    assert f"{summary['ordering']['delta_pct']:.1f} percent" in text
    assert "0 cents" in text
