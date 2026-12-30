"""Rule fixtures: one rule per case, hand built lot ledgers."""

from __future__ import annotations

import pytest

from wash.book import Book, Sale, Trade
from wash.engine import POLICIES, run

BY = {p.name: p for p in POLICIES}


def book_from(rows):
    """rows: (taxpayer, sec, account, day, shares, price, side)."""
    trades, sales = [], []
    seq = 0
    for i, (tax, sec, account, day, shares, price, side) in enumerate(rows):
        trades.append(Trade(i, tax, sec, account, day, shares, price, side))
    return trades


def run_rows(rows, sales, policy="statutory"):
    trades = book_from(rows)
    out = []
    for i, (tax, sec, day, shares, price, cls, window) in enumerate(sales):
        out.append(Sale(i, tax, sec, day, shares, price, cls, window, "", 0))
    book = Book(seed=0, market=None, trades=trades, sales=out)
    return run(book, BY[policy])


def test_full_replacement_same_day_adds_basis_and_recovers():
    rows = [
        (0, "A", "tax", 0, 100, 10000, "buy"),
        (0, "A", "tax", 60, 100, 8000, "sell"),
        (0, "A", "tax", 61, 100, 8100, "buy"),
        (0, "A", "tax", 300, 100, 9000, "sell"),
    ]
    sales = [(0, "A", 60, 100, 8000, "same_day", 100), (0, "A", 300, 100, 9000, "wait", 0)]
    stat = run_rows(rows, sales)
    ignore = run_rows(rows, sales, "ignore")
    assert stat["disallowed"] == 200_000
    assert stat["disallowed_shares"] == 100
    assert stat["basis_added"] == 200_000
    assert stat["recovered"] == 200_000
    assert stat["open_bump"] == 0 and stat["permanent"] == 0
    assert stat["net_taxable"] == -110_000
    assert ignore["net_taxable"] == -110_000
    assert stat["labeled_exact"] == stat["sales"] == 2


@pytest.mark.parametrize("acq_day,expected", [(30, 100_000), (29, 0), (90, 100_000), (91, 0)])
def test_window_edges_are_thirty_days_both_ways(acq_day, expected):
    rows = [
        (0, "A", "tax", 0, 100, 10000, "buy"),
        (0, "A", "tax", acq_day, 50, 9000, "buy"),
        (0, "A", "tax", 60, 100, 8000, "sell"),
    ]
    sales = [(0, "A", 60, 100, 8000, "prior" if acq_day < 60 else "partial", 50)]
    stat = run_rows(rows, sales)
    assert stat["disallowed"] == expected
    assert stat["disallowed_shares"] == min(50, expected // 2000)


def test_partial_replacement_disallows_only_the_replaced_shares():
    rows = [
        (0, "A", "tax", 0, 100, 10000, "buy"),
        (0, "A", "tax", 60, 100, 8000, "sell"),
        (0, "A", "tax", 65, 40, 8200, "buy"),
    ]
    sales = [(0, "A", 60, 100, 8000, "partial", 40)]
    stat = run_rows(rows, sales)
    whole = run_rows(rows, sales, "whole_only")
    assert stat["disallowed"] == 80_000
    assert stat["disallowed_shares"] == 40
    assert stat["labeled_exact"] == 1
    assert whole["disallowed"] == 0


def test_replacement_in_an_ira_is_permanent_and_never_adds_basis():
    rows = [
        (0, "A", "tax", 0, 100, 10000, "buy"),
        (0, "A", "tax", 60, 100, 8000, "sell"),
        (0, "A", "ira", 65, 100, 8200, "buy"),
    ]
    sales = [(0, "A", 60, 100, 8000, "ira", 100)]
    stat = run_rows(rows, sales)
    deferred = run_rows(rows, sales, "ira_as_deferred")
    blind = run_rows(rows, sales, "ira_blind")
    ignore = run_rows(rows, sales, "ignore")
    assert stat["disallowed"] == 200_000 and stat["permanent"] == 200_000
    assert stat["basis_added"] == 0 and stat["open_bump"] == 0
    assert deferred["permanent"] == 0 and deferred["basis_added"] == 200_000
    assert deferred["open_bump"] == 200_000
    assert blind["disallowed"] == 0
    assert stat["net_taxable"] - ignore["net_taxable"] == stat["permanent"] == 200_000


def test_holding_period_tack_reclassifies_the_later_sale():
    rows = [
        (0, "A", "tax", 0, 100, 10000, "buy"),
        (0, "A", "tax", 300, 100, 8000, "sell"),
        (0, "A", "tax", 305, 100, 8200, "buy"),
        (0, "A", "tax", 600, 100, 8500, "sell"),
    ]
    sales = [(0, "A", 300, 100, 8000, "same_day", 100), (0, "A", 600, 100, 8500, "wait", 0)]
    stat = run_rows(rows, sales)
    no_tack = run_rows(rows, sales, "no_tack")
    assert stat["long_term"] == -170_000 and stat["short_term"] == 0
    assert no_tack["short_term"] == -170_000 and no_tack["long_term"] == 0
    assert stat["tack_flips"] == 1 and no_tack["tack_flips"] == 0
    assert stat["net_taxable"] == no_tack["net_taxable"]


def test_no_basis_add_double_taxes_the_deferred_loss():
    rows = [
        (0, "A", "tax", 0, 100, 10000, "buy"),
        (0, "A", "tax", 60, 100, 8000, "sell"),
        (0, "A", "tax", 61, 100, 8100, "buy"),
        (0, "A", "tax", 300, 100, 9000, "sell"),
    ]
    sales = [(0, "A", 60, 100, 8000, "same_day", 100), (0, "A", 300, 100, 9000, "wait", 0)]
    stat = run_rows(rows, sales)
    nob = run_rows(rows, sales, "no_basis_add")
    assert nob["disallowed"] == 200_000
    assert nob["basis_added"] == 0 and nob["dropped"] == 200_000
    assert nob["net_taxable"] - stat["net_taxable"] == stat["recovered"] == 200_000


def test_a_gain_is_never_disallowed_even_with_a_replacement():
    rows = [
        (0, "A", "tax", 0, 100, 10000, "buy"),
        (0, "A", "tax", 60, 100, 12000, "sell"),
        (0, "A", "tax", 61, 100, 11900, "buy"),
    ]
    sales = [(0, "A", 60, 100, 12000, "same_day", 100)]
    stat = run_rows(rows, sales)
    assert stat["disallowed"] == 0
    assert stat["labeled_exact"] == 1


def test_several_replacements_are_capped_at_the_shares_sold():
    rows = [
        (0, "A", "tax", 0, 100, 10000, "buy"),
        (0, "A", "tax", 60, 100, 8000, "sell"),
        (0, "A", "tax", 61, 30, 8200, "buy"),
        (0, "A", "tax", 62, 30, 8300, "buy"),
    ]
    sales = [(0, "A", 60, 100, 8000, "partial", 60)]
    stat = run_rows(rows, sales)
    assert stat["disallowed"] == 120_000
    assert stat["disallowed_shares"] == 60


def test_matching_consumes_loss_lots_first_and_ignores_gain_lots():
    rows = [
        (0, "A", "tax", 0, 50, 10000, "buy"),
        (0, "A", "tax", 10, 50, 6000, "buy"),
        (0, "A", "tax", 60, 100, 7000, "sell"),
        (0, "A", "tax", 65, 100, 7200, "buy"),
    ]
    sales = [(0, "A", 60, 100, 7000, "same_day", 100)]
    stat = run_rows(rows, sales)
    assert stat["disallowed"] == 150_000
    assert stat["disallowed_shares"] == 50
    assert stat["net_taxable"] == 50_000


def test_policies_do_not_change_realized_economics():
    rows = [
        (0, "A", "tax", 0, 100, 10000, "buy"),
        (0, "A", "tax", 60, 100, 8000, "sell"),
        (0, "A", "tax", 61, 100, 8100, "buy"),
        (0, "A", "tax", 300, 100, 9000, "sell"),
    ]
    sales = [(0, "A", 60, 100, 8000, "same_day", 100), (0, "A", 300, 100, 9000, "wait", 0)]
    totals = {run_rows(rows, sales, p)["realized_economic"] for p in BY}
    assert totals == {-110_000}
