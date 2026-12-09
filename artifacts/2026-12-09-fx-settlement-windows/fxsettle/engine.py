"""Exposure, liquidity and default arithmetic over a set of settled legs.

All times on a Leg are absolute minutes from the first value date, so exposure
and liquidity are measured on one timeline and two trades on different days can
never be mistaken for a simultaneous position.
"""

from __future__ import annotations

from dataclasses import dataclass

from .book import Trade

MINUTES_PER_YEAR = 8760 * 60


@dataclass(frozen=True, slots=True)
class Leg:
    """One settled trade: when we pay our currency and when their leg lands."""

    trade: Trade
    pay_min: int
    recv_min: int
    fee_cents: int = 0
    pvp: bool = False

    @property
    def cents(self) -> int:
        return self.trade.cents

    @property
    def exposure_min(self) -> int:
        """Minutes we have paid and not been paid. Never negative."""
        return max(0, self.recv_min - self.pay_min)

    @property
    def is_pvp(self) -> bool:
        return self.pvp


def total_exposure(legs: list[Leg]) -> int:
    """USD cents times minutes at risk."""
    return sum(lg.cents * lg.exposure_min for lg in legs)


def exposure_at(legs: list[Leg], counterparty: str, minute: int) -> int:
    """USD cents outstanding with one counterparty at one absolute instant."""
    return sum(
        lg.cents
        for lg in legs
        if lg.trade.counterparty == counterparty
        and lg.pay_min <= minute < lg.recv_min
    )


def worst_instant(legs: list[Leg], counterparty: str) -> int:
    """The absolute minute at which one counterparty owes us the most."""
    events: dict[int, int] = {}
    for lg in legs:
        if lg.trade.counterparty != counterparty or lg.exposure_min == 0:
            continue
        events[lg.pay_min] = events.get(lg.pay_min, 0) + lg.cents
        events[lg.recv_min] = events.get(lg.recv_min, 0) - lg.cents
    live = 0
    best_minute = 0
    best = -1
    for minute in sorted(events):
        live += events[minute]
        if live > best:
            best = live
            best_minute = minute
    return best_minute


def peak_exposure(legs: list[Leg]) -> int:
    """Largest simultaneous unpaid amount, USD cents.

    Receipts are removed before payments at the same minute, so a trade that
    settles atomically never counts as exposure for an instant.
    """
    arrivals: dict[int, int] = {}
    departures: dict[int, int] = {}
    for lg in legs:
        if lg.exposure_min == 0:
            continue
        departures[lg.pay_min] = departures.get(lg.pay_min, 0) + lg.cents
        arrivals[lg.recv_min] = arrivals.get(lg.recv_min, 0) + lg.cents
    live = 0
    best = 0
    for minute in sorted(set(arrivals) | set(departures)):
        live -= arrivals.get(minute, 0)
        live += departures.get(minute, 0)
        best = max(best, live)
    return best


def funding(legs: list[Leg]) -> tuple[int, int]:
    """Peak and time weighted shortfall in USD cents.

    Every value date starts each currency at zero, so the balance is carried per
    (day, currency). A payment out is a debit at its minute, a receipt is a
    credit. The peak is the largest negative balance; the second number is
    shortfall cents times minutes, which is what an intraday overdraft charges.
    """
    events: dict[int, dict[int, list[tuple[str, int]]]] = {}
    for lg in legs:
        day = lg.trade.day
        events.setdefault(day, {}).setdefault(lg.pay_min, []).append((lg.trade.sell, -lg.cents))
        events.setdefault(day, {}).setdefault(lg.recv_min, []).append((lg.trade.buy, +lg.cents))
    if not events:
        return 0, 0

    peak = 0
    weighted = 0
    for day in sorted(events):
        minutes = events[day]
        balances: dict[str, int] = {}
        lowest: dict[str, int] = {}
        prev = min(minutes)
        for minute in sorted(minutes):
            span = minute - prev
            if span:
                for bal in balances.values():
                    if bal < 0:
                        weighted += -bal * span
            for ccy, delta in minutes[minute]:
                balances[ccy] = balances.get(ccy, 0) + delta
            for ccy, bal in balances.items():
                lowest[ccy] = min(lowest.get(ccy, 0), bal)
            prev = minute
        peak = max(peak, max((-v for v in lowest.values()), default=0))
    return peak, weighted


def expected_loss(legs: list[Leg], pd_bps: dict[str, int], lgd_pct: int) -> int:
    """Annual PD apportioned over the minutes a trade is actually at risk."""
    total = 0
    for lg in legs:
        if lg.exposure_min == 0:
            continue
        pd = pd_bps[lg.trade.counterparty]
        total += (
            lg.cents * pd * lg.exposure_min * lgd_pct
            // (10_000 * MINUTES_PER_YEAR * 100)
        )
    return total


def realized_loss(
    legs: list[Leg],
    defaults: tuple[tuple[str, int, int], ...],
    lgd_pct: int,
) -> int:
    """Loss on injected defaults, each a (counterparty, day, intra-day minute)."""
    loss = 0
    for name, day, minute in defaults:
        at_risk = exposure_at(legs, name, day * 24 * 60 + minute)
        loss += at_risk * lgd_pct // 100
    return loss


def funding_cost(shortfall_cents_minutes: int, rate_bps: int) -> int:
    """What an intraday overdraft charges, annualised basis points of time."""
    return shortfall_cents_minutes * rate_bps // (10_000 * MINUTES_PER_YEAR)
