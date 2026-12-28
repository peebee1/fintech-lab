"""The synthetic payroll book: identities, orders, determinism."""

from __future__ import annotations

from garnish.book import build_book, book_stats


def test_book_is_deterministic():
    first = build_book(seed=9, n_workers=40, weeks=6)
    second = build_book(seed=9, n_workers=40, weeks=6)
    assert first == second
    assert first != build_book(seed=10, n_workers=40, weeks=6)


def test_every_paycheck_balances(book):
    assert len(book.workers) == 120
    for worker in book.workers:
        assert len(worker.checks) == 12
        for check in worker.checks:
            assert check.gross_cents == worker.wage_cents * check.hours
            assert check.fica_cents == check.gross_cents * 765 // 10000
            assert check.disposable_cents == check.gross_cents - check.fica_cents - check.fit_cents
            assert (
                check.net_cents
                == check.disposable_cents - check.pretax_401k_cents - check.health_cents
            )
            assert 0 < check.net_cents <= check.disposable_cents <= check.gross_cents


def test_every_order_is_well_formed(book):
    for worker in book.workers:
        assert [o.seq for o in worker.orders] == list(range(len(worker.orders)))
        for order in worker.orders:
            assert order.kind in ("creditor", "support")
            assert 0 <= order.start_week < 12
            assert (order.weekly_bps == 0) != (order.weekly_cents == 0)
            if order.kind == "creditor":
                assert order.balance_cents > 0
            else:
                assert order.balance_cents == -1


def test_median_shares_are_inside_the_range():
    stats = book_stats(build_book(seed=1, n_workers=200, weeks=10))
    assert 0 < stats["median_disposable_share_bp"] < 10000
    assert 0 < stats["median_net_share_bp"] < 10000
    assert stats["net_cents"] < stats["disposable_cents"] < stats["gross_cents"]


def test_the_default_book_contains_every_order_class():
    stats = book_stats(build_book())
    assert stats["workers"] == 2500
    assert stats["checks"] == 130000
    assert stats["creditor_workers"] == 173
    assert stats["support_workers"] == 103
    assert stats["both_workers"] == 46
    assert stats["creditor_orders"] == 201
    assert stats["support_orders"] == 103
    assert stats["multi_creditor_workers"] == 28
    assert stats["floor_cents"] == 21750
