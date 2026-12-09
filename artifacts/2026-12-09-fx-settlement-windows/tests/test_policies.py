"""Policy timing: hold, cover, and the exact set a hold cannot fix."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fxsettle.book import build_book
from fxsettle.policies import (
    early_run,
    fee_for,
    hold_fails,
    hold_short,
    hybrid_forced,
    pvp_minute,
    receive_aware,
    settle,
)
from fxsettle.windows import closing, opening

from helpers import mk


def test_pvp_minute_is_inside_both_windows():
    trade = mk(buy="USD", sell="INR")
    at = pvp_minute(trade)
    assert opening("USD") <= at <= closing("USD")
    assert opening("INR") <= at <= closing("INR")


def test_waiting_removes_the_exposure_when_the_window_allows():
    trade = mk(buy="JPY", sell="USD", pay=100, recv=140)
    held = receive_aware(trade, 0)
    assert held.pay_min == 155
    assert held.recv_min == 140
    assert held.exposure_min == 0


def test_a_late_receipt_is_paid_at_the_close_and_stays_exposed():
    trade = mk(buy="USD", sell="INR", pay=300, recv=700)
    held = receive_aware(trade, 0)
    assert held.pay_min == closing("INR")
    assert held.exposure_min == 700 - closing("INR")
    assert hold_short(trade)
    assert hold_fails(trade)


def test_the_hold_never_pays_before_the_batch_it_replaces():
    trade = mk(buy="JPY", sell="USD", pay=200, recv=100)
    assert receive_aware(trade, 0).pay_min == 200


def test_cover_is_bought_only_for_the_trades_a_hold_cannot_fix():
    impossible = mk(buy="USD", sell="INR", cents=200_000_000, pay=300, recv=700)
    fixable = mk(buy="JPY", sell="USD", cents=200_000_000, pay=100, recv=140)
    covered = hybrid_forced(impossible, 50)
    held = hybrid_forced(fixable, 50)
    assert covered.is_pvp and covered.fee_cents > 0
    assert not held.is_pvp and held.fee_cents == 0
    assert covered.exposure_min == 0


def test_fee_is_basis_points_of_notional():
    assert fee_for(mk(cents=100_000_000), 50) == 5_000
    assert fee_for(mk(cents=100_000_000), 0) == 0


def test_settle_moves_every_leg_onto_the_book_timeline():
    book = build_book(days=2, per_day=3)
    legs = settle(book, early_run, 0)
    assert len(legs) == 6
    for leg, trade in zip(legs, book.trades):
        assert leg.pay_min == trade.pay_min + trade.day * 1440
        assert leg.recv_min == trade.recv_min + trade.day * 1440
