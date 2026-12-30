"""The generated book: deterministic, priced from the market, labels exact."""

from __future__ import annotations

from wash.book import build_book, book_stats


def test_the_book_is_deterministic(book):
    again = build_book(seed=20261230, n_taxpayers=60, n_days=520)
    assert again.trades == book.trades
    assert again.sales == book.sales


def test_every_sale_is_priced_from_the_market(book):
    for sale in book.sales:
        assert sale.price == book.market.prices[sale.sec][sale.day]


def test_window_buy_shares_equal_the_label_from_the_flat_trade_list(book):
    buys = {}
    for t in book.trades:
        if t.side == "buy":
            buys.setdefault((t.taxpayer, t.sec), []).append(t)
    for sale in book.sales:
        rows = buys.get((sale.taxpayer, sale.sec), [])
        total = sum(t.shares for t in rows if sale.day - 30 <= t.day <= sale.day + 30)
        assert total == sale.window_shares, (sale.seq, total, sale.window_shares)


def test_sale_windows_never_overlap_for_one_taxpayer_and_security(book):
    by = {}
    for sale in book.sales:
        by.setdefault((sale.taxpayer, sale.sec), []).append(sale.day)
    for days in by.values():
        days.sort()
        for a, b in zip(days, days[1:]):
            assert b - a > 60


def test_class_counts_and_sizes():
    stats = book_stats(build_book(seed=20261230, n_taxpayers=60, n_days=520))
    assert stats["sells"] == sum(c["sales"] for c in stats["classes"].values())
    assert stats["securities"] == 24
    assert set(stats["classes"]) == {"wait", "same_day", "partial", "late", "ira", "prior", "drip"}
    assert stats["shares_sold"] == sum(s.shares for s in build_book(
        seed=20261230, n_taxpayers=60, n_days=520).sales)
