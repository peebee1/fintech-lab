"""Build the subscriber book and the charge ledger that every policy replays.

The generator draws a fixed number of uniforms per subscriber per cycle, in a fixed
order, so the book is byte identical across runs and across the two reissue scenarios.
Changing one modelled parameter (the reissue multiplier) moves a derived value, not the
draw sequence, which is what makes the sensitivity comparison honest.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .model import CYCLES, DAYS_PER_MONTH, Charge, Subscriber, next_payday

SEED = 20261204
SUBSCRIBERS = 6000

# share_bps, reissue_multiplier_bps, participates_in_updater, fix_rate_bps
ISSUERS: dict[str, tuple[int, int, bool, int]] = {
    "northbank": (2200, 10000, True, 9400),
    "cortal": (1800, 10800, True, 9100),
    "meridian": (1400, 9600, True, 9600),
    "harborline": (1600, 11500, False, 9300),
    "fieldstone": (1800, 12000, False, 9000),
    "unity": (1200, 9200, False, 9500),
}

COVERAGE_MODES = ("model", "swap")

TIERS = ((3000, 1900), (7000, 2900), (9200, 4900), (10000, 9900))

IF_BPS = 140
DNH_BPS = 50
CLOSED_BPS = 25
DOUBLE_SHORT_BPS = 700
TRANSIENT_MIN = 2
TRANSIENT_SPAN = 8

DAY_LIFE = 36
HARD_FAILURE_CYCLES = 2


def _pick_issuer(u: int) -> str:
    """u in 0..9999, deterministic from the share table."""

    floor = 0
    for name, (share, *_rest) in ISSUERS.items():
        floor += share
        if u < floor:
            return name
    return next(reversed(ISSUERS))


def _pick_tier(u: int) -> int:
    for ceiling, cents in TIERS:
        if u < ceiling:
            return cents
    return TIERS[-1][1]


def _pick_payday(u: float) -> int:
    if u < 0.35:
        return 1
    if u < 0.55:
        return 15
    if u < 0.65:
        return 25
    if u < 0.73:
        return 28
    return 2 + int((u - 0.73) / 0.27 * 25)


@dataclass
class Book:
    subscribers: list[Subscriber]
    charges: list[Charge]
    coverage: str

    @property
    def failed(self) -> list[Charge]:
        return [c for c in self.charges if c.cause != "none"]

    def failed_cents(self) -> int:
        return sum(c.amount_cents for c in self.charges if c.cause != "none")

    def by_id(self) -> dict[int, Subscriber]:
        return {s.id: s for s in self.subscribers}


def build_book(seed: int = SEED, subscribers: int = SUBSCRIBERS, coverage: str = "model") -> Book:
    """coverage 'model' follows the declared issuer flags, 'swap' inverts them.

    The swap keeps every draw, every expiry date and every charge identical, and only
    changes which issuers the update channel reaches. That is the whole point: the
    channel's value depends on the overlap between coverage and need, not on its size.
    """

    if coverage not in COVERAGE_MODES:
        raise ValueError(f"unknown coverage: {coverage}")

    rng = random.Random(seed)
    subs: list[Subscriber] = []
    charges: list[Charge] = []
    charge_id = 0
    hard_streak: dict[int, int] = {}

    for sid in range(subscribers):
        tier = _pick_tier(rng.randrange(10000))
        billing_dom = rng.randrange(1, 29)
        payday_dom = _pick_payday(rng.random())
        issuer = _pick_issuer(rng.randrange(10000))
        _share, multiplier, participates, fix_rate = ISSUERS[issuer]
        if coverage == "swap":
            participates = not participates
        expiry_u = rng.random()
        updater_u = rng.randrange(10000)
        known_share = rng.random() < 0.38

        life_months = int(round(DAY_LIFE * 10000 / multiplier))
        expiry_month = int(expiry_u * life_months) - 1
        expiry_day = (expiry_month + 1) * DAYS_PER_MONTH
        sub = Subscriber(
            id=sid,
            tier_cents=tier,
            billing_dom=billing_dom,
            payday_dom=payday_dom,
            issuer=issuer,
            expiry_day=expiry_day,
            updater_fix=participates and updater_u < fix_rate,
            known_share=known_share,
        )
        subs.append(sub)

        for cycle in range(CYCLES):
            if_u = rng.randrange(10000)
            dnh_u = rng.randrange(10000)
            closed_u = rng.randrange(10000)
            transient_u = rng.random()
            double_u = rng.randrange(10000)

            abs_day = cycle * DAYS_PER_MONTH + (billing_dom - 1)
            cause = "none"
            success_day: int | None = abs_day

            if closed_u < CLOSED_BPS:
                cause, success_day = "closed", None
            elif abs_day >= expiry_day:
                cause, success_day = "expired", None
            elif if_u < IF_BPS:
                cause = "insufficient_funds"
                success_day = next_payday(abs_day, payday_dom)
                if double_u < DOUBLE_SHORT_BPS:
                    success_day += DAYS_PER_MONTH
            elif dnh_u < DNH_BPS:
                cause = "do_not_honor"
                success_day = abs_day + TRANSIENT_MIN + int(transient_u * TRANSIENT_SPAN)

            # A biller stops billing a dead card after a short dunning window. Without
            # this the book charges a dead card every month to the end of the horizon,
            # which inflates the expiry class to 95 percent of all failures.
            if cause in {"expired", "closed"}:
                streak = hard_streak.get(sid, 0) + 1
                hard_streak[sid] = streak
                if streak > HARD_FAILURE_CYCLES:
                    continue
            else:
                hard_streak[sid] = 0

            charges.append(
                Charge(
                    id=charge_id,
                    sub=sid,
                    cycle=cycle,
                    amount_cents=tier,
                    abs_day=abs_day,
                    cause=cause,
                    success_day=success_day,
                    card_dead=abs_day >= expiry_day,
                )
            )
            charge_id += 1

    return Book(subscribers=subs, charges=charges, coverage=coverage)


def cause_totals(book: Book) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for cause in ("none", "insufficient_funds", "do_not_honor", "expired", "closed"):
        rows = [c for c in book.charges if c.cause == cause]
        out[cause] = {
            "charges": len(rows),
            "cents": sum(c.amount_cents for c in rows),
        }
    return out


def expiry_totals(book: Book) -> dict[str, int]:
    """Expired card charges: how many, how much, and how many cards.

    A retry cannot move any of these. Only a card refresh can, which is why the
    update channel is measured separately from every ladder.
    """

    rows = [c for c in book.charges if c.cause == "expired"]
    return {
        "charges": len(rows),
        "cents": sum(c.amount_cents for c in rows),
        "cards": len({c.sub for c in rows}),
    }
