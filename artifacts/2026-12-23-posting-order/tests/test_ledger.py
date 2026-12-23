"""Posting rules, fee mechanics, and the ledger identity on small hand built books."""

from __future__ import annotations

import pytest

from posting.book import Account, Book, Item
from posting.ledger import FEE_CENTS, Policy, bucket_of, ordered_debits, prepare, run_policy


def mk_account(opening, debits, credit=0, credit_day=0):
    items = []
    seq = 0
    if credit:
        seq += 1
        items.append(Item(credit_day, seq, "credit", credit, "paycheck"))
    for cents in debits:
        seq += 1
        items.append(Item(0, seq, "debit", cents, "card"))
    return Account("A1", opening, 100000, items)


def run_single(opening, debits, days=1, credit=0, credit_day=0, **kwargs):
    book = Book(seed=0, days=days, accounts=[mk_account(opening, debits, credit, credit_day)])
    return run_policy(prepare(book), days, Policy("p", **kwargs))


def test_ordered_debits_respects_each_rule():
    items = [
        Item(0, 1, "debit", 300, "card"),
        Item(0, 2, "debit", 5000, "card"),
        Item(0, 3, "debit", 4000, "card"),
        Item(0, 4, "debit", 4000, "card"),
    ]
    assert [i.seq for i in ordered_debits(items, "chronological")] == [1, 2, 3, 4]
    # Ties keep arrival order, so seq 3 comes before seq 4 at equal amount.
    assert [i.seq for i in ordered_debits(items, "high_to_low")] == [2, 3, 4, 1]
    assert [i.seq for i in ordered_debits(items, "low_to_high")] == [1, 3, 4, 2]


def test_unknown_order_raises():
    with pytest.raises(ValueError):
        ordered_debits([Item(0, 1, "debit", 100, "card")], "random")


def test_order_changes_the_fee_on_the_same_items():
    # Balance $55, arrival order $3, $40, $50. Chronological pays the small
    # items first and crosses on the last one; high to low crosses on the $40
    # and then charges the $3 as well because the fee pushed it negative.
    chrono = run_single(5500, [300, 4000, 5000], order="chronological")
    in_order = run_single(5500, [300, 4000, 5000], order="high_to_low")
    reverse = run_single(5500, [300, 4000, 5000], order="low_to_high")
    assert chrono["totals"]["fee_count"] == 1
    assert in_order["totals"]["fee_count"] == 2
    assert reverse["totals"]["fee_count"] == 1
    assert chrono["totals"]["fees_cents"] == FEE_CENTS
    assert in_order["totals"]["fees_cents"] == 2 * FEE_CENTS
    assert chrono["accounts"][0]["ending"] == 5500 - 9300 - FEE_CENTS
    assert in_order["accounts"][0]["ending"] == 5500 - 9300 - 2 * FEE_CENTS


def test_cap_stops_the_second_fee():
    capped = run_single(5500, [300, 4000, 5000], order="high_to_low", cap=1)
    assert capped["totals"]["fee_count"] == 1
    assert capped["totals"]["cap_days"] == 1


def test_buffer_absorbs_a_small_overdraft():
    absorbed = run_single(1000, [1500], buffer_cents=1000)
    charged = run_single(1000, [1500], buffer_cents=0)
    assert absorbed["totals"]["fee_count"] == 0
    assert charged["totals"]["fee_count"] == 1
    # The item is still paid inside the limit; only the fee differs.
    assert absorbed["totals"]["posted_debits"] == charged["totals"]["posted_debits"] == 1500


def test_limit_returns_the_item_and_charges_nothing():
    result = run_single(1000, [150000], limit_cents=20000)
    totals = result["totals"]
    assert totals["returned_count"] == 1
    assert totals["returned_cents"] == 150000
    assert totals["posted_debits"] == 0
    assert totals["fee_count"] == 0
    assert result["accounts"][0]["ending"] == 1000


def test_limit_boundary_is_strictly_below():
    at = run_single(0, [20000], limit_cents=20000)
    over = run_single(0, [20001], limit_cents=20000)
    assert at["totals"]["posted_debits"] == 20000
    assert over["totals"]["posted_debits"] == 0


def test_credits_post_before_debits_on_the_same_day():
    result = run_single(0, [9000], credit=9000, credit_day=0)
    assert result["totals"]["fee_count"] == 0
    assert result["accounts"][0]["ending"] == 0


def test_credit_line_charges_interest_instead_of_fees():
    result = run_single(1000, [3000], fee_cents=0, cap=0, credit_apr=0.36)
    assert result["totals"]["fees_cents"] == 0
    assert result["totals"]["fee_count"] == 0
    expected = 2000 * 0.36 / 365.0
    assert result["accounts"][0]["interest_cents"] == pytest.approx(expected, abs=1e-6)


def test_bucket_boundaries():
    assert bucket_of(0) == "under_20"
    assert bucket_of(1999) == "under_20"
    assert bucket_of(2000) == "20_to_100"
    assert bucket_of(9999) == "20_to_100"
    assert bucket_of(10000) == "100_plus"


def test_conservation_holds_per_account_for_every_order(prepared):
    for order in ("high_to_low", "chronological", "low_to_high"):
        result = run_policy(prepared, 60, Policy(order, order=order))
        assert result["max_imbalance"] == 0
        for acct, row in zip(prepared, result["accounts"]):
            assert row["ending"] == acct["opening"] + acct["credit_total"] - row["posted_debits"] - row["fees"]
            assert row["posted_debits"] + row["returned_cents"] == acct["presented_debits"]


def test_credits_are_identical_across_policies(prepared):
    totals = [
        run_policy(prepared, 60, Policy(order, order=order))["totals"]
        for order in ("high_to_low", "chronological", "low_to_high")
    ]
    assert len({t["credit_cents"] for t in totals}) == 1
    assert len({t["presented_debits"] for t in totals}) == 1


def test_same_inputs_give_identical_results(prepared):
    one = run_policy(prepared, 60, Policy("h", order="high_to_low"))["totals"]
    two = run_policy(prepared, 60, Policy("h", order="high_to_low"))["totals"]
    assert one == two
