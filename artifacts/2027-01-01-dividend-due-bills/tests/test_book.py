"""Book generation: sums, calendar, determinism, the T+1 schedule."""

from __future__ import annotations

from duebill.book import (
    START,
    Trade,
    book_stats,
    build_book,
    business_days,
    dividend_schedule,
)
from duebill.engine import owned_positions, settled_positions


def test_calendar_has_no_weekends():
    days = business_days(START, 30)
    assert len(days) == 30
    assert all(d.weekday() < 5 for d in days)
    assert all((b - a).days >= 1 for a, b in zip(days, days[1:]))


def test_dividend_ex_date_is_the_record_date():
    events = dividend_schedule(780)
    assert len(events) == 12
    assert all(e.ex_day == e.record_day for e in events)
    assert all(e.payable_day > e.record_day for e in events)
    assert [e.dps_cents for e in events] == [
        44, 44, 46, 46, 48, 48, 50, 50, 52, 52, 54, 56,
    ]


def test_schedule_trims_events_whose_payable_date_is_past_the_horizon():
    short = dividend_schedule(200)
    assert short and all(e.payable_day < 200 for e in short)
    assert len(short) < len(dividend_schedule(780))


def test_opening_holdings_sum_to_shares_outstanding(book):
    assert sum(book.opening) == book.shares
    assert all(h > 0 for h in book.opening)


def test_trades_settle_on_t_plus_one_or_fail_later(book):
    for t in book.trades:
        if t.failed:
            assert 2 <= t.settle_day - t.day <= 12
        else:
            assert t.settle_day == t.day + 1


def test_all_legs_settled_conserve_shares(book):
    # cutoff far past the horizon applies every leg, including aged fails
    pos = settled_positions(book, 10**6)
    assert sum(pos) == book.shares
    assert min(pos) >= 0
    owned = owned_positions(book, 10**6)
    assert sum(owned) == book.shares
    assert owned == pos


def test_generation_is_deterministic():
    a = build_book(seed=7, n_holders=20, n_days=200, shares=2_000_000)
    b = build_book(seed=7, n_holders=20, n_days=200, shares=2_000_000)
    assert [t for t in a.trades] == [t for t in b.trades]
    assert a.opening == b.opening


def test_zero_fail_rate_produces_no_failed_trades():
    clean = build_book(seed=7, n_holders=20, n_days=200, shares=2_000_000, fail_rate=0.0)
    assert not any(t.failed for t in clean.trades)
    assert all(t.settle_day == t.day + 1 for t in clean.trades)


def test_stats_counts_what_the_book_holds(book):
    stats = book_stats(book)
    assert stats["holders"] == book.holders
    assert stats["trades"] == len(book.trades)
    assert stats["failed_trades"] == sum(1 for t in book.trades if t.failed)
    assert stats["dividends"] == len(book.dividends)
    assert stats["shares_outstanding"] == book.shares


def test_trades_carry_cum_dividend_run_up():
    small = build_book(seed=7, n_holders=40, n_days=200, shares=4_000_000)
    ex_day = small.dividends[0].record_day
    runup = sum(1 for t in small.trades if ex_day - 4 <= t.day < ex_day)
    ordinary = sum(1 for t in small.trades if t.day == ex_day - 10)
    assert runup > ordinary


def test_trade_fields_are_read_only():
    trade = Trade(1, 5, 0, 1, 100, 6, False)
    try:
        trade.qty = 200
    except Exception:
        pass
    else:  # pragma: no cover
        raise AssertionError("Trade should be frozen")
