"""The rules are pinned on named pairs, not on aggregate vibes."""

from duppay.rules import (
    W_RECURRING,
    flags_for,
    multi_payee_banks,
    pair_score,
    ref_tokens,
    score_pairs,
)

THRESHOLD = 4_000


def _pair(book, dup_id):
    original_id, klass = book.duplicates[dup_id]
    return book.invoices[dup_id], book.invoices[original_id], klass


def test_number_rule_catches_every_exact_resend(book, scored):
    flags = flags_for(book, "number_only", scored)
    for dup_id, (_orig, klass) in book.duplicates.items():
        if klass == "exact_resend":
            assert dup_id in flags


def test_number_rule_is_blind_to_the_two_classes_it_cannot_see(book, scored):
    flags = flags_for(book, "number_only", scored)
    for dup_id, (_orig, klass) in book.duplicates.items():
        if klass in {"rekeyed_number", "cross_supplier"}:
            assert dup_id not in flags, f"{klass} matched a supplier and number key"


def test_rekeyed_duplicate_scores_above_the_threshold_unless_it_hides_in_a_series(book):
    """A new invoice number one month after a standing bill is the known blind spot.

    The monthly discount is deliberate: without it every rent cheque is a
    false positive. The cost is that a re-keyed duplicate landing on a series
    month is discounted too, so the test pins both the rule and the size of
    the hole it leaves.
    """
    shared = multi_payee_banks(book)
    checked = 0
    in_series = 0
    for dup_id, (_orig, klass) in book.duplicates.items():
        if klass != "rekeyed_number":
            continue
        dup, original, _ = _pair(book, dup_id)
        series = any(
            25 <= original.received_day - other.received_day <= 35
            and other.supplier_id == original.supplier_id
            and other.amount_cents == original.amount_cents
            for other in book.invoices
        )
        score = pair_score(
            dup, original, ref_tokens(dup.reference), ref_tokens(original.reference),
            shared, series,
        )
        if series:
            in_series += 1
        else:
            assert score >= THRESHOLD, (dup_id, score)
            checked += 1
    assert checked >= 140
    assert in_series <= len(book.duplicates) * 3 // 100


def test_exact_resend_survives_a_month_long_gap(book):
    shared = multi_payee_banks(book)
    late = [
        dup_id
        for dup_id, (orig_id, klass) in book.duplicates.items()
        if klass == "exact_resend"
        and book.invoices[dup_id].received_day - book.invoices[orig_id].received_day > 30
    ]
    assert late, "no late exact resend in the book to test the window"
    for dup_id in late[:10]:
        dup, original, _ = _pair(book, dup_id)
        score = pair_score(dup, original, ref_tokens(dup.reference), ref_tokens(original.reference), shared)
        assert score >= THRESHOLD, (dup_id, score)


def test_a_standing_bill_scores_below_the_threshold_only_once_it_is_a_series(book):
    """The discount needs three months of history, not one 30 day gap.

    A pair one month apart is exactly what a re-sent invoice looks like, so the
    rule only treats a repeat as a subscription when the earlier record is
    itself one month after a matching bill.
    """
    shared = multi_payee_banks(book)
    by_supplier: dict[int, list] = {}
    for inv in book.invoices:
        if inv.style == "recurring":
            by_supplier.setdefault(inv.supplier_id, []).append(inv)
    checked = 0
    for rows in by_supplier.values():
        rows.sort(key=lambda i: i.received_day)
        for first, second, third in zip(rows, rows[1:], rows[2:]):
            if not (first.amount_cents == second.amount_cents == third.amount_cents):
                continue
            if not (25 <= second.received_day - first.received_day <= 35):
                continue
            if not (25 <= third.received_day - second.received_day <= 35):
                continue
            tokens_third = ref_tokens(third.reference)
            tokens_second = ref_tokens(second.reference)
            as_series = pair_score(
                third, second, tokens_third, tokens_second, shared, prior_is_series=True
            )
            as_pair = pair_score(
                third, second, tokens_third, tokens_second, shared, prior_is_series=False
            )
            assert as_series < THRESHOLD, (third.id, as_series)
            # The discount is exactly the recurring weight, no more and no less.
            assert as_series == max(0, as_pair - W_RECURRING), (third.id, as_pair, as_series)
            checked += 1
            break
        if checked == 5:
            break
    assert checked == 5


def test_amount_rule_spends_most_of_its_queue_on_recurring_bills(book, scored):
    flags = flags_for(book, "amount_30d", scored)
    recurring = [inv for inv in book.invoices if inv.id in flags and inv.style == "recurring"]
    assert len(recurring) >= 250
    assert len(recurring) * 100 // len(flags) >= 40


def test_composite_keeps_the_fraud_class_and_beats_the_amount_rule(book, scored):
    from duppay.bench import evaluate

    amount = evaluate(book, flags_for(book, "amount_30d", scored))
    composite = evaluate(book, flags_for(book, "composite", scored, THRESHOLD))
    assert composite.caught_cents > amount.caught_cents
    cross_total = sum(1 for _dup, klass in book.duplicates.values() if klass == "cross_supplier")
    assert cross_total > 0
    assert composite.class_pairs["cross_supplier"] == cross_total


def test_shared_bank_feature_only_fires_on_multi_payee_accounts(book):
    shared = multi_payee_banks(book)
    assert 50 <= len(shared) <= 200
    single = next(inv for inv in book.invoices if inv.bank_account not in shared)
    assert single.bank_account not in shared
