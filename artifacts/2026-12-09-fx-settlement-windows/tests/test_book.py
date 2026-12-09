"""The generated book: internal consistency and determinism."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fxsettle.book import COUNTERPARTIES, DAYS, SEED, TRADES_PER_DAY, build_book
from fxsettle.windows import closing, opening


def test_book_shape():
    book = build_book()
    assert len(book.trades) == DAYS * TRADES_PER_DAY
    assert len(book.pd_bps) == COUNTERPARTIES
    assert book.notional_cents > 0
    assert book.notional_cents - book.daily_notional_cents * DAYS < DAYS


def test_every_leg_sits_inside_its_own_window():
    book = build_book()
    for trade in book.trades:
        assert opening(trade.sell) <= trade.pay_min <= closing(trade.sell)
        assert opening(trade.buy) <= trade.recv_min <= closing(trade.buy)
        assert trade.gap_min >= 0
        assert trade.buy != trade.sell


def test_trade_ids_are_a_dense_sequence():
    book = build_book()
    assert [t.id for t in book.trades] == list(range(len(book.trades)))


def test_the_book_is_identical_on_a_second_build():
    first = build_book()
    second = build_book()
    assert first == second
    assert [(t.pay_min, t.recv_min) for t in first.trades] == [
        (t.pay_min, t.recv_min) for t in second.trades
    ]


def test_a_different_seed_moves_the_book():
    assert build_book(seed=SEED + 1).trades != build_book().trades
