"""Benchmark invariants, binding controls, reconciliation and markdown."""

from __future__ import annotations

from avails.bench import money, render_markdown, run_bench
from avails.book import build_book
from avails.policies import POLICY_NAMES, base_requirements
from avails.rules import CHECK_TYPES, NEXT_DAY_CHECK_TYPES


def test_bench_shape_scale_and_shared_book(summary):
    assert [row["name"] for row in summary["policies"]] == list(POLICY_NAMES)
    book = summary["book"]
    assert (book["accounts"], book["deposits"]) == (1200, 18000)
    assert 30_000_000_00 < book["deposit_cents"] < 60_000_000_00
    assert 7_000 < book["check_deposits"] < 12_000
    assert 50 <= book["returned_checks"] <= 200
    assert 5_000_000 < book["returned_cents"] < 40_000_000
    assert book["groups_over_6725"] > 0 and book["new_account_groups"] > 0
    assert book["base_required_cents_days"] > 0
    checks = {(r["returned_checks"], r["returned_cents"]) for r in summary["policies"]}
    assert checks == {(book["returned_checks"], book["returned_cents"])}
    assert all(r["notice_violations"] == 0 for r in summary["policies"])


def test_legal_floor_is_the_reference(summary):
    row = {r["name"]: r for r in summary["policies"]}["legal_floor"]
    assert (row["breach_deposits"], row["late_cents_days"], row["excess_over_base_cents_days"]) == (0, 0, 0)
    assert row["held_cents_days"] == summary["book"]["base_required_cents_days"]
    assert row["return_loss_cents"] > 0 and row["notices"] == 0


def test_blanket_five_binds_on_every_check_deposit(summary):
    rows = {r["name"]: r for r in summary["policies"]}
    row = rows["blanket_five"]
    assert row["breach_deposits"] == summary["book"]["check_deposits"] > 0
    assert row["breach_pct_of_check_deposits"] == 100.0
    assert row["breach_amount_cents"] > 0 and row["late_cents_days"] > 0
    assert row["held_cents_days"] > summary["book"]["base_required_cents_days"]
    assert row["return_loss_cents"] < rows["legal_floor"]["return_loss_cents"]
    assert (row["large_deposit_groups"], row["overdraft_groups"]) == (0, 0)


def test_schedule_days_only_breach_reconciles_from_the_book(summary):
    row = {r["name"]: r for r in summary["policies"]}["schedule_days_only"]
    book = build_book()
    base = base_requirements(book)
    expected = sum(
        sum(a for day, a in base[d.id] if day == 1)
        for d in book.deposits if d.kind in {"local_check", "nonlocal_check"}
    )
    assert expected > 0
    assert row["breach_amount_cents"] == expected
    assert 0 < row["breach_deposits"] < sum(1 for d in book.deposits if d.kind in CHECK_TYPES)


def test_exception_controls_bind_and_stay_ordered(summary):
    rows = {r["name"]: r for r in summary["policies"]}
    floor, maxed = rows["legal_floor"], rows["exceptions_max"]
    screened, oracle = rows["exceptions_screened"], rows["exceptions_oracle"]
    for name in ("exceptions_max", "exceptions_screened", "exceptions_oracle"):
        assert rows[name]["breach_deposits"] == 0
        assert rows[name]["excess_over_base_cents_days"] > 0
    assert floor["return_loss_cents"] > maxed["return_loss_cents"]
    assert maxed["notices"] > 0 and maxed["excess_over_base_cents_days"] > 0
    assert maxed["return_loss_cents"] <= screened["return_loss_cents"] <= floor["return_loss_cents"]
    assert 0 < screened["excess_over_base_cents_days"] <= maxed["excess_over_base_cents_days"]
    assert 0 < screened["notices"] <= maxed["notices"]
    assert oracle["return_loss_cents"] <= screened["return_loss_cents"]
    assert oracle["excess_over_base_cents_days"] <= screened["excess_over_base_cents_days"]
    assert oracle["notices"] <= screened["notices"]


def test_derived_columns_reconcile(summary):
    rows = {r["name"]: r for r in summary["policies"]}
    d, floor = summary["derived"], rows["legal_floor"]
    assert d["blanket_loss_saving_vs_floor_cents"] == floor["return_loss_cents"] - rows["blanket_five"]["return_loss_cents"]
    assert d["blanket_extra_excess_cents_days"] == rows["blanket_five"]["excess_over_base_cents_days"] - floor["excess_over_base_cents_days"]
    assert d["max_loss_saving_vs_floor_cents"] == floor["return_loss_cents"] - rows["exceptions_max"]["return_loss_cents"]
    assert d["screened_loss_saving_vs_floor_cents"] == floor["return_loss_cents"] - rows["exceptions_screened"]["return_loss_cents"]
    assert d["next_day_all_loss_increase_vs_floor_cents"] == (
        rows["next_day_all"]["return_loss_cents"] - floor["return_loss_cents"]
    ) > 0
    assert d["next_day_all_released_early_cents_days"] == floor["held_cents_days"] - rows["next_day_all"]["held_cents_days"]
    assert 0 < d["screened_share_of_max_saving_pct"] <= 100.0
    assert 0 < d["screened_excess_share_of_max_pct"] <= 100.0
    assert d["oracle_excess_share_of_max_pct"] <= d["screened_excess_share_of_max_pct"]


def test_markdown_quotes_committed_policy_numbers(summary):
    text = render_markdown(summary)
    rows = {r["name"]: r for r in summary["policies"]}
    assert all(r["title"] in text for r in summary["policies"])
    assert money(rows["legal_floor"]["return_loss_cents"]) in text
    assert money(rows["blanket_five"]["breach_amount_cents"]) in text
    assert "Regulation CC" in text and "\u2014" not in text and "\u2013" not in text
    assert text.endswith("\n")


def test_small_bench_is_deterministic():
    first = run_bench(seed=7, n_accounts=40, n_deposits=240, days=20)
    assert first == run_bench(seed=7, n_accounts=40, n_deposits=240, days=20)
    assert first["book"]["deposits"] == 240 and len(first["policies"]) == len(POLICY_NAMES)
