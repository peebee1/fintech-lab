"""One ACH debit book, one ratio, and the levers that move each side of it.

Every number in this artifact is an integer: cents, basis points, cycles. The book is
drawn once and every policy replays the same debits, so a policy difference is never a
difference in the book.
"""

from __future__ import annotations

from dataclasses import dataclass

CUSTOMERS = 6_000
CYCLES = 6
DAYS_PER_MONTH = 30

SEED = 20261207

# Cost of a submitted debit and of an item that comes back. Both are billed whether or
# not the debit eventually collects, which is why a blocked debit is not free revenue.
FEE_CENTS = 32
RETURN_FEE_CENTS = 350

# The reference ceiling every origination agreement carries in some form: unauthorized
# returns as a share of debits initiated. It is a parameter here, not a citation.
CEILING_BPS = 50

# A customer whose mandate is this young has not had time to revoke it.
NEW_PAYER_DAYS = 120

# Re-verification channels: cents per account reached, share that confirms.
CAMPAIGNS = {
    "email": (35, 0.12),
    "phone": (450, 0.55),
}

RETURN_LABEL = {
    "r01": "Insufficient funds",
    "r02": "Closed account",
    "r05": "Unauthorized",
}

SETTLED = "settled"
RETURNS = ("r01", "r02", "r05")


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    return f"{sign}USD {cents // 100:,}.{cents % 100:02d}"


def pct(bps: int) -> str:
    sign = "-" if bps < 0 else ""
    bps = abs(int(bps))
    return f"{sign}{bps // 100}.{bps % 100:02d}%"


def bps(part: int, whole: int) -> int:
    if whole == 0:
        return 0
    return int(round(10_000 * part / whole))


@dataclass(frozen=True)
class Customer:
    """A payer, with the ground truth about their mandate drawn once."""

    cid: int
    segment: str
    plan_cents: int
    mandate_age_days: int
    stale: bool
    never_authorized: bool
    revoke_cycle: int | None
    tightness: float
    closed_cycle: int | None
    reconsent_score: float
    ever_r05: bool = False

    @property
    def new_payer(self) -> bool:
        return self.mandate_age_days < NEW_PAYER_DAYS


@dataclass(frozen=True)
class Debit:
    """One monthly attempt. `outcome` is what the bank would have said."""

    cid: int
    cycle: int
    cents: int
    outcome: str
    clears_on: int | None  # which retry attempt settles an r01, 1 to 3, or None
    # The outcome if the mandate had been reconfirmed before the debit. Same draws,
    # so a re-verification campaign does not hand the book a second, easier one.
    confirmed_outcome: str = "settled"

    @property
    def unauthorized(self) -> bool:
        return self.outcome == "r05"


@dataclass(frozen=True)
class Book:
    seed: int
    customers: tuple[Customer, ...]
    debits: tuple[Debit, ...]
    by_cycle: tuple[tuple[Debit, ...], ...]

    @property
    def by_id(self) -> dict[int, Customer]:
        return {c.cid: c for c in self.customers}

    def totals(self) -> dict[str, int]:
        out = {SETTLED: 0, **{key: 0 for key in RETURNS}}
        for debit in self.debits:
            out[debit.outcome] += 1
        return out

    def unauthorized_cents(self) -> int:
        return sum(d.cents for d in self.debits if d.unauthorized)

    def billed_cents(self) -> int:
        return sum(d.cents for d in self.debits)
