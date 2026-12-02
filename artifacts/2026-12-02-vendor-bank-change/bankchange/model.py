"""Domain types for a synthetic accounts payable book."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

RELEASE = "release"
CALLBACK = "callback"
BLOCK = "block"


@dataclass(frozen=True)
class Supplier:
    sid: str
    name: str
    domain: str
    subsidiary_domain: Optional[str]
    portal_domain: Optional[str]
    account: str
    discount: bool
    onboard_day: int
    stale_phone: bool


@dataclass(frozen=True)
class Payment:
    """One payment request as it reaches the AP inbox."""

    pid: str
    supplier_id: str
    payee_name: str
    sender_domain: str
    account: str
    amount_cents: int
    issue_day: int
    scheduled_day: int
    due_day: int
    discount_deadline: Optional[int]
    bank_changed: bool
    days_since_bank_change: Optional[int]
    first_payment: bool
    urgent: bool
    in_thread: bool
    is_fraud: bool
    fraud_class: Optional[str]
    theft_id: Optional[str]
    callback_catches: bool


@dataclass(frozen=True)
class Theft:
    """One attempted diversion, possibly split across several payment rows."""

    theft_id: str
    fraud_class: str
    intended_cents: int
    rows: int


@dataclass(frozen=True)
class Decision:
    verdict: str
    rule: str


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    whole, part = divmod(abs(int(cents)), 100)
    return f"{sign}USD {whole:,}.{part:02d}"


def pct(bps: int) -> str:
    return f"{bps / 100:.2f}%"
