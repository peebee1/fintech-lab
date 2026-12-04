"""Retry ladders, replayed on the same book.

A policy is a function from one charge plus the subscriber record to a list of absolute
days it will attempt. The replay walks that list and settles on the first attempt at or
after the charge's sufficient-funds day. Nothing here knows the cause unless a real
biller would: the decline code is returned by the issuer, so a code aware policy may
branch on it, which is exactly what production dunning does.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import (
    ATTEMPT_CENTS,
    DAYS_PER_MONTH,
    UPDATER_CENTS,
    Charge,
    Subscriber,
    bps,
    next_payday,
)

PAYDAY_WINDOW = 21
UNKNOWN_FALLBACK = 10


@dataclass
class PolicyResult:
    key: str
    label: str
    recovery_model: str
    charges: int = 0
    attempts: int = 0
    failed_attempts: int = 0
    updater_lookups: int = 0
    recovered_charges: int = 0
    recovered_cents: int = 0
    written_off_charges: int = 0
    written_off_cents: int = 0
    failed_cents: int = 0
    ceiling_bps: int = 0
    signals_learned: int = 0
    by_cause: dict[str, dict[str, int]] = field(default_factory=dict)

    @property
    def attempt_cents(self) -> int:
        return self.failed_attempts * ATTEMPT_CENTS

    @property
    def updater_cents(self) -> int:
        return self.updater_lookups * UPDATER_CENTS

    @property
    def cost_cents(self) -> int:
        return self.attempt_cents + self.updater_cents

    @property
    def net_cents(self) -> int:
        return self.recovered_cents - self.cost_cents

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "recovery_model": self.recovery_model,
            "charges": self.charges,
            "attempts": self.attempts,
            "failed_attempts": self.failed_attempts,
            "updater_lookups": self.updater_lookups,
            "recovered_charges": self.recovered_charges,
            "recovered_cents": self.recovered_cents,
            "written_off_charges": self.written_off_charges,
            "written_off_cents": self.written_off_cents,
            "failed_cents": self.failed_cents,
            "attempt_cents": self.attempt_cents,
            "updater_cents": self.updater_cents,
            "cost_cents": self.cost_cents,
            "net_cents": self.net_cents,
            "recovery_bps": bps(self.recovered_cents, self.failed_cents),
            "ceiling_bps": self.ceiling_bps,
            "signals_learned": self.signals_learned,
            "by_cause": self.by_cause,
        }


def _dedup(days: list[int]) -> list[int]:
    out: list[int] = []
    for day in sorted(days):
        if not out or day != out[-1]:
            out.append(day)
    return out


def _attempts_only(charge: Charge, sub: Subscriber, key: str, known_dom: int | None) -> list[int]:
    d0 = charge.abs_day
    if key == "one_shot":
        return [d0]
    if key == "ladder_3":
        return _dedup([d0, d0 + 2, d0 + 5])
    if key == "ladder_6":
        return _dedup([d0, d0 + 1, d0 + 2, d0 + 3, d0 + 5, d0 + 7])
    if key == "window_14":
        return _dedup([d0, d0 + 14])
    if key == "payday_2":
        days = [d0]
        payday = next_payday(d0, sub.payday_dom)
        if payday <= d0 + PAYDAY_WINDOW:
            days.append(payday)
        return _dedup(days)
    if key == "payday_3":
        days = [d0]
        payday = next_payday(d0, sub.payday_dom)
        if payday <= d0 + PAYDAY_WINDOW:
            days += [payday, payday + 2]
        return _dedup([day for day in days if day <= d0 + PAYDAY_WINDOW + 2])
    if key.startswith("code_aware"):
        return _code_aware(charge, sub, key)
    if key == "learned":
        if known_dom is None:
            return _dedup([d0, d0 + 2, d0 + 5])
        candidate = (d0 // DAYS_PER_MONTH) * DAYS_PER_MONTH + (known_dom - 1)
        while candidate <= d0:
            candidate += DAYS_PER_MONTH
        if candidate > d0 + PAYDAY_WINDOW:
            return _dedup([d0, d0 + 2, d0 + 5])
        return _dedup([d0, candidate, candidate + 2])
    if key == "updater_only":
        return [d0]
    if key.startswith("updater_code"):
        return _code_aware(charge, sub, "code_aware_" + key.rsplit("_", 1)[-1])
    raise ValueError(f"unknown policy: {key}")


def _code_aware(charge: Charge, sub: Subscriber, key: str) -> list[int]:
    """Branch on the decline code, which is the thing the issuer actually returns."""

    d0 = charge.abs_day
    if charge.cause == "closed" or charge.cause == "expired":
        return [d0]
    if charge.cause == "do_not_honor":
        return _dedup([d0, d0 + 3, d0 + 9])
    share = int(key.rsplit("_", 1)[-1])
    knows = (sub.id % 100) < share and charge.cause == "insufficient_funds"
    target = next_payday(d0, sub.payday_dom) if knows else d0 + UNKNOWN_FALLBACK
    if target > d0 + PAYDAY_WINDOW:
        return [d0]
    return _dedup([d0, target, target + 2])


UPDATER_POLICIES = {"updater_only", "updater_code_38", "updater_code_100"}

POLICIES: tuple[tuple[str, str, str], ...] = (
    ("one_shot", "Charge once, no retry", "attempt once on the billing day"),
    ("ladder_3", "Standard ladder: d0, +2, +5", "three attempts inside a week"),
    ("ladder_6", "Aggressive ladder: d0 to +7, six attempts", "six attempts inside a week"),
    ("window_14", "One retry, fourteen days later", "a single late attempt"),
    ("payday_2", "Payday: d0 and the next payday", "calendar known, code ignored"),
    ("payday_3", "Payday: d0, payday and payday + 2", "calendar known, code ignored"),
    ("code_aware_0", "Code aware, payday unknown", "soft code branches, payday guess + 5"),
    ("code_aware_38", "Code aware, payday known for 38pct", "the modelled signal coverage"),
    ("code_aware_100", "Code aware, payday known for 100pct", "the signal ceiling"),
    ("learned", "Learned payday", "no prior signal, learns from the day a retry clears"),
    ("updater_only", "Account updater, no retry", "expiry only"),
    ("updater_code_38", "Updater plus code aware at 38pct", "both channels"),
    ("updater_code_100", "Updater plus code aware at 100pct", "both channels, signal ceiling"),
    ("oracle", "Oracle: retry on the exact clearing day", "retry only, perfect timing"),
    ("oracle_all", "Oracle with both channels", "updater plus perfect timing, the ceiling"),
)


def attempt_days(charge: Charge, sub: Subscriber, key: str, known_dom: int | None = None) -> list[int]:
    if key == "oracle_all":
        settle = charge.first_success(True, sub)
        if settle is None or settle <= charge.abs_day:
            return [charge.abs_day]
        return [charge.abs_day, settle]
    if key == "oracle":
        if charge.success_day is None or charge.success_day <= charge.abs_day:
            return [charge.abs_day]
        return [charge.abs_day, charge.success_day]
    return _attempts_only(charge, sub, key, known_dom)


def replay(book, key: str) -> PolicyResult:
    label = next(label for k, label, _ in POLICIES if k == key)
    model = next(note for k, _, note in POLICIES if k == key)
    updater = key in UPDATER_POLICIES or key == "oracle_all"
    subs = book.by_id()
    result = PolicyResult(key=key, label=label, recovery_model=model)
    known: dict[int, int] = {}

    for charge in book.charges:
        sub = subs[charge.sub]
        result.charges += 1
        if charge.cause == "none":
            continue

        result.failed_cents += charge.amount_cents
        bucket = result.by_cause.setdefault(
            charge.cause, {"charges": 0, "cents": 0, "recovered_charges": 0, "recovered_cents": 0}
        )
        bucket["charges"] += 1
        bucket["cents"] += charge.amount_cents

        days = attempt_days(charge, sub, key, known.get(sub.id))
        settle = charge.first_success(updater, sub)
        if updater:
            result.updater_lookups += 1

        recovered_at = None
        for index, day in enumerate(days):
            result.attempts += 1
            if settle is not None and day >= settle:
                recovered_at = index
                break
            result.failed_attempts += 1

        if recovered_at is None:
            result.written_off_charges += 1
            result.written_off_cents += charge.amount_cents
            continue

        result.recovered_charges += 1
        result.recovered_cents += charge.amount_cents
        bucket["recovered_charges"] += 1
        bucket["recovered_cents"] += charge.amount_cents

        if key == "learned" and recovered_at > 0 and sub.id not in known:
            known[sub.id] = (days[recovered_at] % DAYS_PER_MONTH) + 1

    if key == "learned":
        result.signals_learned = len(known)
    return result


def run_all(book) -> list[PolicyResult]:
    results = [replay(book, key) for key, _, _ in POLICIES]
    ceiling = next(r.recovered_cents for r in results if r.key == "oracle_all")
    for r in results:
        r.ceiling_bps = bps(r.recovered_cents, ceiling)
    return results
