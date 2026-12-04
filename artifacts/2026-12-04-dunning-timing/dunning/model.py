"""One failed charge, one sufficient-funds day, many retry policies.

Every number in this artifact is an integer: cents, basis points, days. Nothing
reads the clock, nothing touches the network, and the book is drawn once so every
policy is scored on exactly the same failures.
"""

from __future__ import annotations

from dataclasses import dataclass

DAYS_PER_MONTH = 30
CYCLES = 12

# A decline code is the only thing the biller sees. The cause is the ground truth
# behind it, and the two are the same here because a code maps to one cause.
CAUSES = ("none", "insufficient_funds", "do_not_honor", "expired", "closed")
SOFT_CAUSES = ("insufficient_funds", "do_not_honor")
HARD_CAUSES = ("expired", "closed")

# Cost of a decline: the acquirer still bills the authorisation attempt. A successful
# authorisation is not a cost of the policy, because it happens under every policy.
ATTEMPT_CENTS = 15
UPDATER_CENTS = 4


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    return f"{sign}USD {cents // 100:,}.{cents % 100:02d}"


def pct(bps: int) -> str:
    """Basis points to a two decimal percentage, integer arithmetic only."""

    sign = "-" if bps < 0 else ""
    bps = abs(int(bps))
    return f"{sign}{bps // 100}.{bps % 100:02d}%"


def bps(part: int, whole: int) -> int:
    if whole == 0:
        return 0
    return int(round(10000 * part / whole))


def next_payday(abs_day: int, payday_dom: int) -> int:
    """First payday strictly after abs_day, on a 30 day month."""

    candidate = (abs_day // DAYS_PER_MONTH) * DAYS_PER_MONTH + (payday_dom - 1)
    while candidate <= abs_day:
        candidate += DAYS_PER_MONTH
    return candidate


@dataclass(frozen=True)
class Subscriber:
    id: int
    tier_cents: int
    billing_dom: int
    payday_dom: int
    issuer: str
    expiry_day: int
    updater_fix: bool
    known_share: bool


@dataclass(frozen=True)
class Charge:
    """A dated attempt to collect one month's price from one subscriber."""

    id: int
    sub: int
    cycle: int
    amount_cents: int
    abs_day: int
    cause: str
    success_day: int | None
    card_dead: bool

    @property
    def soft(self) -> bool:
        return self.cause in SOFT_CAUSES

    def first_success(self, updater: bool, sub: Subscriber) -> int | None:
        """Earliest day a plain attempt can settle this charge.

        The updater only changes one class: an expired card on an issuer that
        participates is refreshed before the attempt, so that charge never fails.
        """

        if self.cause == "expired" and updater and sub.updater_fix:
            return self.abs_day
        return self.success_day
