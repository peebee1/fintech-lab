"""The book has to be plausible before any policy number on it means anything."""

from pathlib import Path

from achreturns.book import build_book
from achreturns.model import RETURN_LABEL, SETTLED, bps

PACKAGE = Path(__file__).resolve().parents[1] / "achreturns"


def test_totals_account_for_every_debit(book):
    totals = book.totals()
    assert sum(totals.values()) == len(book.debits)
    assert set(totals) == {SETTLED, *RETURN_LABEL}


def test_book_value_is_plausible(book):
    # A median USD 45 subscription across 6,000 payers and six cycles.
    assert 1_500_000_00 < book.billed_cents() < 2_500_000_00
    rate = bps(book.totals()["r05"], len(book.debits))
    assert 100 <= rate <= 300, f"unauthorized rate {rate} bps is not a struggling book"


def test_same_seed_builds_the_same_book():
    assert build_book() == build_book()


def test_a_different_seed_moves_the_numbers():
    other = build_book(seed=20261208)
    assert other.totals()["r05"] != build_book().totals()["r05"]


def test_affected_customers_are_marked(book):
    claim = {c.cid for c in book.customers if c.ever_r05}
    actual = {d.cid for d in book.debits if d.unauthorized}
    assert claim == actual
    assert len(claim) < len(book.debits)


def test_insufficient_funds_carry_a_retry_profile(book):
    profiles = {d.clears_on for d in book.debits if d.outcome == "r01"}
    assert profiles == {1, 2, 3, None}
    assert all(d.clears_on is None for d in book.debits if d.outcome != "r01"
               and d.confirmed_outcome != "r01")


def test_confirmed_outcome_only_drops_the_staleness_branch(book):
    people = book.by_id
    for debit in book.debits:
        if debit.outcome == debit.confirmed_outcome:
            continue
        assert debit.outcome == "r05"
        assert people[debit.cid].stale
        assert debit.confirmed_outcome in {"r01", SETTLED}


def test_stale_mandates_are_old(book):
    assert all(c.mandate_age_days > 730 for c in book.customers if c.stale)


def test_nothing_reads_the_clock():
    for path in PACKAGE.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        for token in ("datetime", "time.time", "date.today", "monotonic"):
            assert token not in text, f"{path.name} reads the clock through {token}"
