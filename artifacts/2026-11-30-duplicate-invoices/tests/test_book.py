"""The book is the ground truth, so its shape is pinned first."""

from duppay.book import DUPLICATE_CLASSES, HORIZON_DAYS, generate_book


def test_scale_and_value_are_plausible_for_an_ap_book(book):
    assert 30_000 <= len(book.invoices) <= 36_000
    assert 800 <= len(book.suppliers) <= 1_100
    assert 100_000_000_00 <= book.total_cents <= 150_000_000_00
    mean = book.total_cents // len(book.invoices)
    assert 300_000 <= mean <= 500_000, f"mean invoice {mean} cents is not a supplier invoice"


def test_every_duplicate_has_an_earlier_original(book):
    for dup_id, (original_id, _klass) in book.duplicates.items():
        dup = book.invoices[dup_id]
        original = book.invoices[original_id]
        assert original.received_day < dup.received_day
        if _klass == "cross_supplier":
            assert original.bank_account == dup.bank_account
            assert original.supplier_id != dup.supplier_id
        else:
            assert original.supplier_id == dup.supplier_id
        assert original.amount_cents == dup.amount_cents


def test_every_class_is_present_and_the_fraud_class_carries_real_money(book):
    totals = book.class_totals()
    for klass in DUPLICATE_CLASSES:
        assert totals[klass] > 0, klass
    assert totals["cross_supplier"] * 100 // book.duplicate_cents >= 10


def test_class_partition_sums_to_the_injected_total(book):
    assert sum(book.class_totals().values()) == book.duplicate_cents


def test_duplicates_exist_on_both_sides_of_the_30_day_window(book):
    lags = [
        book.invoices[dup].received_day - book.invoices[orig].received_day
        for dup, (orig, _k) in book.duplicates.items()
    ]
    assert any(lag <= 30 for lag in lags)
    assert any(lag > 30 for lag in lags)
    assert max(lags) <= HORIZON_DAYS


def test_ids_carry_no_information_about_the_label(book):
    """Ids are assigned after a shuffle, so a tie break must not know the answer."""
    dup_ids = list(book.duplicates)
    other_ids = [inv.id for inv in book.invoices if inv.id not in book.duplicates]
    mean_dup = sum(dup_ids) / len(dup_ids)
    mean_other = sum(other_ids) / len(other_ids)
    assert abs(mean_dup - mean_other) < len(book.invoices) * 0.05


def test_generator_is_deterministic():
    first = generate_book(seed=7, supplier_count=120)
    second = generate_book(seed=7, supplier_count=120)
    assert [(i.id, i.amount_cents, i.received_day) for i in first.invoices] == [
        (i.id, i.amount_cents, i.received_day) for i in second.invoices
    ]
    assert first.duplicates == second.duplicates
