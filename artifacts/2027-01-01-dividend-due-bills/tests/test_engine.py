"""Engine rules, pinned on handcrafted books and on the full book."""

from __future__ import annotations

from duebill.book import START, Book, Dividend, Trade, business_days
from duebill.engine import (
    POLICIES,
    crossing_trades,
    entitled_positions,
    event_report,
    mismatch,
    owned_positions,
    run_all,
    settled_positions,
)

RECORD = 20


def make_book(trades, opening=(600, 400, 0), dps=50, record=RECORD, n_days=60):
    return Book(
        holders=len(opening),
        shares=sum(opening),
        opening=list(opening),
        trades=list(trades),
        dividends=[Dividend(0, record, record, record + 20, dps)],
        fail_rate=0.0,
        n_days=n_days,
        calendar=business_days(START, n_days),
    )


def report(trades, **kwargs):
    book = make_book(trades, **kwargs)
    return book, event_report(book, book.dividends[0])


def test_cum_trade_settling_on_record_date_is_on_the_register():
    # last cum day is record - 1; a normal trade settles on the record date
    book, r = report([Trade(0, 19, 0, 2, 100, 20, False)])
    ent = entitled_positions(book, book.dividends[0])
    assert ent == [500, 400, 100]
    assert settled_positions(book, 20) == ent
    assert r["due_bill_count"] == 0
    assert r["policies"]["register_only"]["misallocated_cents"] == 0
    assert r["policies"]["due_bill_register"]["misallocated_cents"] == 0
    # the T+2 night-before snapshot drops it and pays the seller instead
    assert r["policies"]["night_before"]["misallocated_cents"] == 50 * 100


def test_ex_date_trade_grants_no_entitlement_and_is_off_the_register():
    book, r = report([Trade(0, 20, 0, 2, 100, 21, False)])
    assert entitled_positions(book, book.dividends[0]) == [600, 400, 0]
    assert settled_positions(book, 20) == [600, 400, 0]
    for name in POLICIES:
        assert r["policies"][name]["misallocated_cents"] == 0
    assert r["due_bill_count"] == 0


def test_failed_cum_delivery_crossing_the_record_date_is_a_due_bill():
    book, r = report([Trade(0, 10, 0, 1, 100, 24, True)])
    assert r["policies"]["register_only"]["misallocated_cents"] == 50 * 100
    assert r["policies"]["register_only"]["over_holders"] == 1
    assert r["policies"]["register_only"]["under_holders"] == 1
    assert r["policies"]["night_before"]["misallocated_cents"] == 50 * 100
    assert r["policies"]["t2_entitlement"]["misallocated_cents"] == 0
    assert r["policies"]["trade_date"]["misallocated_cents"] == 0
    assert r["policies"]["due_bill_register"]["misallocated_cents"] == 0
    assert r["due_bill_count"] == 1
    assert r["due_bill_cents"] == 5000
    assert r["due_bill_shares"] == 100
    # paying the contract directly needs the broker to front the due bill
    assert r["policies"]["trade_date"]["paid_cents"] == r["declared_cents"]
    assert r["identity_breaks"] == 0
    for name in POLICIES:
        assert r["policies"][name]["paid_cents"] == 5000 * 10


def test_fail_that_settles_on_the_record_date_is_on_the_register():
    book, r = report([Trade(0, 15, 0, 1, 100, 20, True)])
    assert r["due_bill_count"] == 0
    assert r["policies"]["register_only"]["misallocated_cents"] == 0
    # night_before misses it because it settles on the record date
    assert r["policies"]["night_before"]["misallocated_cents"] == 5000
    assert r["policies"]["t2_entitlement"]["misallocated_cents"] == 0


def test_opposite_due_bills_net_and_the_register_error_is_the_net():
    trades = [
        Trade(0, 10, 0, 1, 100, 24, True),
        Trade(1, 11, 1, 0, 40, 25, True),
    ]
    book, r = report(trades)
    assert r["due_bill_count"] == 2
    assert r["due_bill_cents"] == 50 * 140
    assert r["netting_payments"] == 1
    assert r["netting_cents"] == 50 * 60
    assert r["netting_saving_cents"] == 50 * 80
    # the register paid A for 60 shares it had sold, and B for 60 it had bought
    assert r["policies"]["register_only"]["misallocated_cents"] == 50 * 60
    assert r["policies"]["due_bill_register"]["misallocated_cents"] == 0
    assert r["identity_breaks"] == 0


def test_entitlement_uses_trade_date_and_register_uses_settlement():
    trades = [
        Trade(0, 19, 0, 1, 100, 20, False),  # cum, settles record day
        Trade(1, 19, 1, 2, 50, 22, True),    # cum, fails past record day
    ]
    book, r = report(trades)
    assert owned_positions(book, 19) == [500, 450, 50]
    assert settled_positions(book, 20) == [500, 500, 0]
    assert r["identity_breaks"] == 0
    # register_only underpays holder 2 by 50 shares, holder 1 overpaid by 50
    assert r["policies"]["register_only"]["misallocated_cents"] == 2500


def test_mismatch_is_symmetric_and_reports_worst_recipient():
    m = mismatch([100, 0, 50], [80, 20, 50], 10)
    assert m["over_cents"] == m["under_cents"] == 200
    assert m["over_holders"] == m["under_holders"] == 1
    assert m["worst_recipient_cents"] == 200


def test_full_book_invariants_hold_and_policies_close(book):
    result = run_all(book)
    assert all(v == 0 for v in result["invariants"].values())
    assert result["policy_totals"]["register_only"]["misallocated_cents"] > 0
    assert result["policy_totals"]["due_bill_register"]["misallocated_cents"] == 0
    assert result["policy_totals"]["trade_date"]["misallocated_cents"] == 0
    bills = result["due_bills"]
    assert bills["gross_cents"] > bills["net_cents"] > 0
    assert bills["net_cents"] == result["policy_totals"]["register_only"]["misallocated_cents"]
    assert bills["net_payments"] <= bills["obligations"]
    assert result["policy_totals"]["trade_date"]["cash_advanced_cents"] == bills["gross_cents"]
    for event in result["events"]:
        assert event["entitled_sum"] == book.shares
        assert event["register_sum"] == book.shares
        assert sum(
            1 for t in crossing_trades(book, book.dividends[event["event"]])
        ) == event["due_bill_count"]


def test_zero_fail_book_has_no_register_only_error_but_keeps_the_t2_error():
    clean = make_book(
        [Trade(0, 19, 0, 2, 100, 20, False)], opening=(600, 400, 0)
    )
    r = event_report(clean, clean.dividends[0])
    assert r["policies"]["register_only"]["misallocated_cents"] == 0
    assert r["policies"]["night_before"]["misallocated_cents"] == 100 * 50
    assert r["policies"]["t2_entitlement"]["misallocated_cents"] == 100 * 50
    assert r["policies"]["due_bill_register"]["misallocated_cents"] == 0
