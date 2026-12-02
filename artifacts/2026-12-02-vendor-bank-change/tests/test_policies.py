"""Controls are pinned on hand built rows, including the blind spots."""

from dataclasses import replace

from bankchange.book import Book
from bankchange.model import BLOCK, CALLBACK, RELEASE, Payment, Supplier
from bankchange.policies import (
    Context,
    bank_change_all,
    bank_change_threshold_factory,
    composite,
    domain_exact,
    dual_approval,
    release_all,
    sender_name,
)

SUP = Supplier(
    sid="S0001",
    name="Acme Components",
    domain="acme-components.com",
    subsidiary_domain="acme-components-eu.com",
    portal_domain="acme-components-ap.com",
    account="ACCT-1",
    discount=False,
    onboard_day=0,
    stale_phone=False,
)

BASE = Payment(
    pid="P1",
    supplier_id="S0001",
    payee_name="Acme Components",
    sender_domain="acme-components.com",
    account="ACCT-9",
    amount_cents=1_000_000,
    issue_day=10,
    scheduled_day=38,
    due_day=40,
    discount_deadline=None,
    bank_changed=False,
    days_since_bank_change=None,
    first_payment=False,
    urgent=False,
    in_thread=True,
    is_fraud=False,
    fraud_class=None,
    theft_id=None,
    callback_catches=True,
)


def ctx() -> Context:
    return Context(Book(1, 1, (SUP,), (), ()))


def pay(**kw) -> Payment:
    return replace(BASE, **kw)


def test_release_all_never_holds():
    assert release_all(pay(bank_changed=True), ctx()).verdict == RELEASE


def test_amount_threshold_holds_above_and_releases_below():
    policy = bank_change_threshold_factory(5_000_000)
    assert policy(pay(bank_changed=True, amount_cents=4_000_000), ctx()).verdict == RELEASE
    assert policy(pay(bank_changed=True, amount_cents=6_000_000), ctx()).verdict == CALLBACK
    assert policy(pay(bank_changed=False, amount_cents=6_000_000), ctx()).verdict == RELEASE


def test_splitting_defeats_the_amount_threshold():
    """Three 16.6k rows are the same theft as one 50k row, and the threshold sees none."""

    policy = bank_change_threshold_factory(5_000_000)
    rows = [pay(bank_changed=True, amount_cents=1_666_600) for _ in range(3)]
    assert [policy(p, ctx()).verdict for p in rows] == [RELEASE, RELEASE, RELEASE]
    single = pay(bank_changed=True, amount_cents=4_999_800)
    assert policy(single, ctx()).verdict == RELEASE
    assert [composite(p, ctx()).verdict for p in rows] == [CALLBACK] * 3


def test_domain_check_misses_the_compromised_mailbox():
    """Same domain, same name, new account: the cheap control releases it."""

    spoofed = pay(sender_domain="acme-components.co", bank_changed=True)
    assert domain_exact(spoofed, ctx()).verdict == BLOCK
    compromised = pay(sender_domain="acme-components.com", bank_changed=True)
    assert domain_exact(compromised, ctx()).verdict == RELEASE
    assert composite(compromised, ctx()).verdict == CALLBACK


def test_domain_check_false_blocks_a_legitimate_subsidiary_domain():
    subsidiary = pay(sender_domain="acme-components-eu.com")
    assert domain_exact(subsidiary, ctx()).verdict == RELEASE
    stranger = pay(sender_domain="acme-components-billing.co")
    assert domain_exact(stranger, ctx()).verdict == BLOCK


def test_sender_name_holds_the_accounts_payable_variant():
    assert sender_name(pay(payee_name="Acme Components Accounts Payable"), ctx()).verdict == CALLBACK
    assert sender_name(pay(payee_name="Acme Components Inc."), ctx()).verdict == RELEASE


def test_composite_names_the_rule_that_fired():
    assert composite(pay(supplier_id="", first_payment=True), ctx()).rule == "unknown_payee"
    assert composite(pay(sender_domain="acme-components.co"), ctx()).rule == "unknown_domain"
    assert composite(pay(bank_changed=True), ctx()).rule == "bank_change"
    assert composite(pay(first_payment=True), ctx()).rule == "first_payment"
    assert composite(pay(), ctx()).verdict == RELEASE


def test_bank_change_all_ignores_the_amount():
    small = pay(bank_changed=True, amount_cents=5_000)
    assert bank_change_all(small, ctx()).verdict == CALLBACK


def test_the_bank_change_rule_misses_a_first_payment():
    """A new payee has no change to detect, so the change-only rule stays silent."""

    first = pay(first_payment=True, bank_changed=False)
    assert bank_change_all(first, ctx()).verdict == RELEASE
    assert composite(first, ctx()).rule == "first_payment"


def test_portal_domain_is_not_a_known_vendor_domain():
    portal = pay(sender_domain="acme-components-ap.com")
    assert domain_exact(portal, ctx()).verdict == BLOCK
    assert composite(portal, ctx()).rule == "unknown_domain"


def test_dual_approval_only_reads_the_amount():
    assert dual_approval(pay(amount_cents=9_999_999, bank_changed=True), ctx()).verdict == RELEASE
    assert dual_approval(pay(amount_cents=10_000_000, bank_changed=True), ctx()).rule == "second_approver"
