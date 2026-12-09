"""Trade and leg builders shared by the tests."""

from __future__ import annotations

from fxsettle.book import Trade
from fxsettle.engine import Leg
from fxsettle.windows import closing, opening


def mk(tid=0, day=0, cp="CP-01", buy="JPY", sell="USD", cents=100, pay=100, recv=200):
    return Trade(
        id=tid,
        day=day,
        counterparty=cp,
        buy=buy,
        sell=sell,
        cents=cents,
        pay_min=pay,
        recv_min=recv,
        open_buy=opening(buy),
        close_buy=closing(buy),
        open_sell=opening(sell),
        close_sell=closing(sell),
    )


def leg(tid=0, day=0, cp="CP-01", buy="JPY", sell="USD", cents=100, pay=100, recv=200, pvp=False):
    return Leg(
        trade=mk(tid, day, cp, buy, sell, cents, pay, recv),
        pay_min=pay,
        recv_min=recv,
        pvp=pvp,
    )
