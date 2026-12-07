"""A policy may hide a debit. It may not change one, and the ratio has to say so."""

from achreturns.book import build_book
from achreturns.model import SETTLED, bps
from achreturns.policies import POLICIES, replay

KEYED = {p.key: p for p in POLICIES}


def _result(book, key):
    return replay(book, KEYED[key])


def test_every_debit_is_settled_or_returned(book):
    for policy in POLICIES:
        result = replay(book, policy)
        assert result.settled_count + sum(result.returns.values()) == result.submitted


def test_a_policy_cannot_invent_a_debit(book):
    base = _result(book, "submit_all")
    for policy in POLICIES:
        result = replay(book, policy)
        assert result.submitted == base.submitted - result.blocked_debits + result.retries
        assert result.blocked_debits >= 0


def test_blocking_after_the_first_return_caps_every_payer_at_one(book):
    base = _result(book, "submit_all")
    blocked = _result(book, "block_repeats")
    affected = sum(1 for c in book.customers if c.ever_r05)
    assert blocked.r05 == affected
    assert base.r05 > affected
    assert blocked.submitted == base.submitted - blocked.blocked_debits


def test_retrying_an_unauthorized_return_doubles_the_numerator(book):
    base = _result(book, "submit_all")
    retried = _result(book, "retry_r05")
    assert retried.r05 == 2 * base.r05
    assert retried.submitted == base.submitted + base.r05
    assert retried.rate_bps > base.rate_bps


def test_retrying_insufficient_funds_leaves_the_numerator_alone(book):
    base = _result(book, "submit_all")
    retried = _result(book, "retry_r01")
    assert retried.r05 == base.r05
    assert retried.submitted > base.submitted
    assert retried.rate_bps < base.rate_bps


def test_a_screen_aimed_at_clean_new_payers_raises_the_ratio(book):
    base = _result(book, "submit_all")
    screen = _result(book, "new_payer_screen")
    cohort = bps(screen.blocked_r05, screen.blocked_debits)
    assert cohort < base.rate_bps
    assert screen.rate_bps > base.rate_bps


def test_a_value_cap_removes_debits_in_proportion(book):
    base = _result(book, "submit_all")
    cap = _result(book, "amount_cap")
    cohort = bps(cap.blocked_r05, cap.blocked_debits)
    # Nothing in the book ties the plan size to the mandate, so the cap is near neutral.
    assert abs(cap.rate_bps - base.rate_bps) <= 2
    assert cohort < base.rate_bps


def test_the_removal_identity_holds_for_every_policy(book):
    base = _result(book, "submit_all")
    for policy in POLICIES:
        result = replay(book, policy)
        numerator = base.r05 - result.blocked_r05 - result.confirmed_r05 + result.added_r05
        denominator = base.submitted - result.blocked_debits + result.retries
        assert result.r05 == numerator
        assert result.rate_bps == bps(numerator, denominator), policy.key


def test_forgone_value_is_never_more_than_the_blocked_value(book):
    for policy in POLICIES:
        result = replay(book, policy)
        assert 0 <= result.forgone_cents <= result.blocked_cents


def test_the_oracle_has_no_unauthorized_returns(book):
    oracle = _result(book, "oracle")
    assert oracle.r05 == 0
    assert oracle.rate_bps == 0
    assert oracle.blocked_r05 == _result(book, "submit_all").r05


def test_the_oracle_forgoes_more_than_the_returns_are_worth(book):
    # Perfect foresight blocks a payer who would have failed once, and forgives every
    # month they would have paid. On this book that costs more than the returns are worth.
    oracle = _result(book, "oracle")
    assert oracle.forgone_cents > book.unauthorized_cents()
    assert oracle.net_cents < _result(book, "submit_all").net_cents


def test_a_reconfirmation_campaign_removes_more_than_it_blocks(book):
    base = _result(book, "submit_all")
    phone = _result(book, "campaign_phone")
    assert phone.confirmed_r05 > 0
    assert phone.r05 < base.r05
    assert phone.campaign_cents > 0


def test_reach_is_monotone_between_channels(book):
    email = _result(book, "campaign_email")
    phone = _result(book, "campaign_phone")
    assert phone.rate_bps <= email.rate_bps
    assert phone.forgone_cents <= email.forgone_cents
    assert phone.campaign_cents > email.campaign_cents


def test_a_settling_retry_collects_money(book):
    base = _result(book, "submit_all")
    retried = _result(book, "retry_r01")
    assert retried.settled_cents > base.settled_cents
    assert retried.settled_count > base.settled_count


def test_the_book_is_not_mutated_by_a_replay(book):
    before = build_book()
    replay(book, KEYED["oracle"])
    assert before == book
    assert all(d.outcome in {SETTLED, "r01", "r02", "r05"} for d in book.debits)
