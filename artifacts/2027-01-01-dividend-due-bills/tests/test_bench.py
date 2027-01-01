"""Bench summary: invariants, sweep controls, determinism, render."""

from __future__ import annotations

from duebill.bench import run_bench
from duebill.render import dollars, render_markdown, pct


def test_summary_shape_and_every_invariant_zero(summary):
    assert summary["book"]["holders"] == 60
    assert summary["declared_cents"] > 0
    assert len(summary["events"]) == summary["book"]["dividends"]
    assert all(value == 0 for value in summary["invariants"].values())
    names = [row["policy"] for row in summary["policies"]]
    assert names == [
        "register_only", "night_before", "t2_entitlement",
        "trade_date", "due_bill_register",
    ]
    assert all("misallocated_bp" in row for row in summary["policies"])


def test_due_bill_register_has_no_residual_in_every_row(summary):
    rows = {r["policy"]: r for r in summary["policies"]}
    assert rows["due_bill_register"]["misallocated_cents"] == 0
    assert rows["due_bill_register"]["wrong_recipients"] == 0
    assert rows["trade_date"]["misallocated_cents"] == 0
    assert rows["trade_date"]["cash_advanced_cents"] == summary["due_bills"]["gross_cents"]
    assert summary["due_bills"]["gross_cents"] >= summary["due_bills"]["net_cents"]
    assert (
        summary["due_bills"]["net_cents"]
        == rows["register_only"]["misallocated_cents"]
    )


def test_zero_fail_sweep_clears_register_only_and_leaves_the_t2_error(summary):
    zero = summary["sweep"][0]
    assert zero["fail_rate"] == 0.0
    assert zero["failed_trades"] == 0
    assert zero["due_bill_count"] == 0
    assert zero["due_bill_cents"] == 0
    assert zero["register_only_cents"] == 0
    assert zero["due_bill_register_cents"] == 0
    assert zero["night_before_cents"] == zero["t2_entitlement_cents"] > 0
    assert zero["identity_breaks"] == 0


def test_register_only_scales_with_the_fail_rate(summary):
    sweep = summary["sweep"]
    leaks = [row["register_only_cents"] for row in sweep]
    assert leaks[0] == 0
    assert leaks == sorted(leaks)
    assert leaks[-1] > 0
    assert all(row["due_bill_register_cents"] == 0 for row in sweep)
    assert all(row["identity_breaks"] == 0 for row in sweep)


def test_each_event_row_keeps_the_books_closed(summary):
    for e in summary["events"]:
        assert e["declared_cents"] > 0
        assert e["due_bill_cents"] >= 0
        assert e["due_bill_register_cents"] == 0
        assert e["due_bill_cents"] <= e["declared_cents"]
        assert e["ex_date"] == e["record_date"]


def test_full_book_headline_numbers_are_live(full_summary):
    book = full_summary["book"]
    assert book["holders"] == 400
    assert book["trades"] > 40_000
    assert book["failed_trades"] > 1_000
    bills = full_summary["due_bills"]
    assert bills["obligations"] > 100
    assert bills["gross_cents"] > 0
    assert full_summary["declared_cents"] > bills["gross_cents"]
    rows = {r["policy"]: r for r in full_summary["policies"]}
    assert rows["register_only"]["misallocated_cents"] == bills["net_cents"]
    assert rows["night_before"]["misallocated_cents"] > rows["register_only"]["misallocated_cents"]


def test_bench_is_deterministic():
    kwargs = dict(seed=11, n_holders=20, n_days=150, shares=1_000_000)
    first = run_bench(**kwargs)
    second = run_bench(**kwargs)
    assert first == second
    assert first["invariants"] == second["invariants"]


def test_render_markdown_is_stable_and_names_every_policy(summary):
    text = render_markdown(summary)
    for policy in ("register_only", "night_before", "t2_entitlement",
                   "trade_date", "due_bill_register"):
        assert policy in text
    assert render_markdown(summary) == text
    assert dollars(123456) == "$1,234.56"
    assert dollars(5) == "$0.05"
    assert pct(1, 4) == "25.00"
    assert pct(1, 0) == "0.00"
