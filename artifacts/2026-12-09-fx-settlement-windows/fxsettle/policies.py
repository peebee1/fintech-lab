"""Five settlement policies over the same trade book.

Every policy consumes the same trades and the same exogenous receipt times and
only chooses when our leg leaves, so a difference between two rows is the
policy and never a different book.
"""

from __future__ import annotations

from .book import Book, Trade
from .engine import Leg
from .windows import closing, overlap

HOLD_LAG_MIN = 15
PVP_ENTRY_MIN = 30
MINUTES_PER_DAY = 24 * 60


def pvp_minute(trade: Trade) -> int:
    """When both legs can exchange inside the shared window."""
    lo, hi = overlap(trade.buy, trade.sell)
    return min(lo + PVP_ENTRY_MIN, max(lo, hi - 1))


def fee_for(trade: Trade, fee_bps: int) -> int:
    return trade.cents * fee_bps // 1_000_000


def _pvp(trade: Trade, fee_bps: int) -> Leg:
    at = pvp_minute(trade)
    return Leg(
        trade=trade,
        pay_min=at,
        recv_min=at,
        fee_cents=fee_for(trade, fee_bps),
        pvp=True,
    )


def early_run(trade: Trade, fee_bps: int) -> Leg:
    return Leg(trade=trade, pay_min=trade.pay_min, recv_min=trade.recv_min)


def hold_deadline(trade: Trade) -> int:
    """Latest minute we can hold our leg and still settle same value date."""
    return trade.close_sell


def hold_fails(trade: Trade) -> bool:
    """True when waiting for the receipt would push our leg past its window."""
    return trade.recv_min + HOLD_LAG_MIN > closing(trade.sell)


def hold_short(trade: Trade) -> bool:
    """True when the receipt lands after our own window closes.

    No payment timing can help here: the money must leave the value date before
    the counter leg can arrive, which is settlement risk no desk can hold away.
    """
    return trade.recv_min > closing(trade.sell)


def receive_aware(trade: Trade, fee_bps: int) -> Leg:
    pay = min(hold_deadline(trade), max(trade.pay_min, trade.recv_min + HOLD_LAG_MIN))
    return Leg(trade=trade, pay_min=pay, recv_min=trade.recv_min)


def hybrid_forced(trade: Trade, fee_bps: int) -> Leg:
    if hold_fails(trade):
        return _pvp(trade, fee_bps)
    return receive_aware(trade, fee_bps)


def gap_threshold(minutes: int):
    """Factory: PvP only when the raw schedule already leaves a long gap."""

    def policy(trade: Trade, fee_bps: int) -> Leg:
        if trade.gap_min >= minutes:
            return _pvp(trade, fee_bps)
        return early_run(trade, fee_bps)

    return policy


gap_ge_180 = gap_threshold(180)

POLICIES: tuple[tuple[str, str, object], ...] = (
    ("early_run", "Pay at the desk batch, no cover", early_run),
    ("receive_aware", "Hold the payment until the receipt lands", receive_aware),
    ("pvp_forced_only", "Hold where the window allows, PvP only where it cannot", hybrid_forced),
    ("pvp_gap_180", "PvP where the raw gap is three hours or more", gap_ge_180),
    ("pvp_all", "PvP every trade", _pvp),
)


def settle(book: Book, policy, fee_bps: int) -> list[Leg]:
    """Apply a policy and move its intra-day times onto the book timeline."""
    legs = []
    for trade in book.trades:
        leg = policy(trade, fee_bps)
        offset = trade.day * MINUTES_PER_DAY
        legs.append(
            Leg(
                trade=trade,
                pay_min=leg.pay_min + offset,
                recv_min=leg.recv_min + offset,
                fee_cents=leg.fee_cents,
                pvp=leg.pvp,
            )
        )
    return legs


def offset_legs(book: Book, offset_pct: int) -> list[Leg]:
    """Sensitivity only: pay the whole batch `offset_pct` into each window.

    Used by the run time sweep. Not a policy, because paying after the receipt
    lands is holding someone else's money, which a desk can do for an afternoon
    and cannot do as a settlement commitment.
    """
    legs = []
    for trade in book.trades:
        span = trade.close_sell - trade.open_sell
        pay = trade.open_sell + span * offset_pct // 100
        offset = trade.day * MINUTES_PER_DAY
        legs.append(
            Leg(
                trade=trade,
                pay_min=pay + offset,
                recv_min=trade.recv_min + offset,
            )
        )
    return legs
