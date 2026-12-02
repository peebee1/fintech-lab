"""The book has to be internally consistent before any policy is scored on it."""

from collections import Counter

from bankchange.book import build_book, legal_name


def test_book_shape(book):
    assert len(book.suppliers) == 1100
    assert len(book.payments) == 18000 + sum(t.rows for t in book.thefts)
    assert len(book.thefts) == 120
    assert sum(1 for p in book.payments if p.is_fraud) == sum(t.rows for t in book.thefts)


def test_every_theft_splits_to_its_intended_value(book):
    totals = Counter()
    rows = Counter()
    for p in book.payments:
        if p.is_fraud:
            totals[p.theft_id] += p.amount_cents
            rows[p.theft_id] += 1
    for theft in book.thefts:
        assert totals[theft.theft_id] == theft.intended_cents
        assert rows[theft.theft_id] == theft.rows


def test_class_counts_and_shares(book):
    counts = Counter(t.fraud_class for t in book.thefts)
    assert counts["lookalike_domain"] == 42
    assert counts["display_spoof"] == 24
    assert counts["compromised_mailbox"] == 36
    assert counts["new_payee"] == 18
    assert sum(1 for p in book.payments if not p.is_fraud and p.fraud_class) == 0


def test_book_value_is_plausible_for_mid_market_ap(book):
    legit = book.legit_value_cents / 100
    fraud = book.fraud_value_cents / 100
    assert 80_000_000 < legit < 300_000_000
    assert 1_000_000 < fraud < 5_000_000
    median = sorted(p.amount_cents for p in book.payments if not p.is_fraud)[9000]
    assert 300_000 < median < 800_000


def test_book_is_deterministic(book):
    again = build_book()
    assert [p.pid for p in again.payments] == [p.pid for p in book.payments]
    assert [p.amount_cents for p in again.payments] == [p.amount_cents for p in book.payments]
    assert [t.intended_cents for t in again.thefts] == [t.intended_cents for t in book.thefts]


def test_legit_bank_changes_carry_the_vendor_domain(book):
    changes = [
        p
        for p in book.payments
        if not p.is_fraud and p.bank_changed and p.days_since_bank_change == 0
    ]
    assert changes
    for p in changes:
        supplier = next(s for s in book.suppliers if s.sid == p.supplier_id)
        assert p.sender_domain in {supplier.domain, supplier.subsidiary_domain, supplier.portal_domain}


def test_compromised_mailbox_is_indistinguishable_from_a_real_change(book):
    """The class that matters most looks exactly like a legitimate bank change."""

    compromised = [p for p in book.payments if p.fraud_class == "compromised_mailbox"]
    assert compromised
    for p in compromised:
        supplier = next(s for s in book.suppliers if s.sid == p.supplier_id)
        assert p.sender_domain == supplier.domain
        assert p.payee_name == supplier.name
        assert p.bank_changed is True


def test_legal_name_drops_suffixes():
    assert legal_name("Northwind Components, Inc.") == "northwind components"
    assert legal_name("Northwind Components Ltd") == legal_name("northwind components")
    assert legal_name("Northwind Components Accounts Payable") != "northwind components"
