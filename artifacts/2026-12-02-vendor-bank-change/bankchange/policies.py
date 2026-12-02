"""Controls as pure functions over one payment request.

A decision names the rule that fired, so a test can pin which signal caught a row
rather than only that something was caught.
"""

from __future__ import annotations

from typing import Callable

from .book import Book, legal_name
from .model import BLOCK, CALLBACK, RELEASE, Decision, Payment


class Context:
    """Everything a control may know about the vendor master."""

    def __init__(self, book: Book) -> None:
        self.book = book
        self.suppliers = book.supplier_by_id
        self.domains = {
            s.sid: frozenset(d for d in (s.domain, s.subsidiary_domain) if d)
            for s in book.suppliers
        }

    def known(self, p: Payment) -> bool:
        return p.supplier_id in self.suppliers

    def name(self, p: Payment) -> str:
        s = self.suppliers.get(p.supplier_id)
        return legal_name(s.name) if s else ""

    def known_domains(self, p: Payment) -> frozenset[str]:
        return self.domains.get(p.supplier_id, frozenset())


def release_all(p: Payment, ctx: Context) -> Decision:
    return Decision(RELEASE, "no_control")


def sender_name(p: Payment, ctx: Context) -> Decision:
    if not ctx.known(p):
        return Decision(BLOCK, "unknown_payee")
    if legal_name(p.payee_name) != ctx.name(p):
        return Decision(CALLBACK, "name_mismatch")
    return Decision(RELEASE, "name_matches")


def domain_exact(p: Payment, ctx: Context) -> Decision:
    if not ctx.known(p):
        return Decision(BLOCK, "unknown_payee")
    if p.sender_domain not in ctx.known_domains(p):
        return Decision(BLOCK, "unknown_domain")
    return Decision(RELEASE, "domain_matches")


def bank_change_threshold_factory(limit_cents: int) -> Callable[[Payment, Context], Decision]:
    def policy(p: Payment, ctx: Context) -> Decision:
        if (p.bank_changed or p.first_payment) and p.amount_cents >= limit_cents:
            return Decision(CALLBACK, "over_amount_limit")
        return Decision(RELEASE, "under_amount_limit")

    return policy


def bank_change_all(p: Payment, ctx: Context) -> Decision:
    if p.bank_changed:
        return Decision(CALLBACK, "bank_change")
    return Decision(RELEASE, "no_change")


def dual_approval(p: Payment, ctx: Context) -> Decision:
    if p.amount_cents >= 10_000_000:
        return Decision(CALLBACK, "second_approver")
    return Decision(RELEASE, "single_approver")


def composite(p: Payment, ctx: Context) -> Decision:
    """Verify the event, not the amount: every new fact needs a second channel."""

    if not ctx.known(p):
        return Decision(CALLBACK, "unknown_payee")
    if p.sender_domain not in ctx.known_domains(p):
        return Decision(CALLBACK, "unknown_domain")
    if p.bank_changed:
        return Decision(CALLBACK, "bank_change")
    if p.first_payment:
        return Decision(CALLBACK, "first_payment")
    return Decision(RELEASE, "verified")


POLICIES = (
    ("release_all", "Release everything", release_all),
    ("sender_name", "Name matches the vendor record", sender_name),
    ("domain_exact", "Sender domain must match the vendor record", domain_exact),
    ("threshold_50k", "Call back only above USD 50,000", bank_change_threshold_factory(5_000_000)),
    ("threshold_25k", "Call back only above USD 25,000", bank_change_threshold_factory(2_500_000)),
    ("bank_change_all", "Call back on every bank change", bank_change_all),
    ("dual_approval", "Second approver above USD 100,000", dual_approval),
    ("composite", "Callback on change, unknown domain, or new payee", composite),
)
