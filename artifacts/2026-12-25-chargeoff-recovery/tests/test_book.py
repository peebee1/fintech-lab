"""The book is a deterministic draw, and its fields say what the model needs."""

from __future__ import annotations

from chargeoff.book import BAND_MULT, HORIZON_MONTHS, TERM_YEARS, build_book


def test_same_seed_builds_the_same_book():
    one = build_book(seed=3, n_accounts=200)
    two = build_book(seed=3, n_accounts=200)
    assert [a.face_cents for a in one.accounts] == [a.face_cents for a in two.accounts]
    assert [a.draws for a in one.accounts] == [a.draws for a in two.accounts]
    assert [a.latent_mult for a in one.accounts] == [a.latent_mult for a in two.accounts]


def test_a_different_seed_builds_a_different_book():
    one = build_book(seed=3, n_accounts=200)
    two = build_book(seed=4, n_accounts=200)
    assert [a.face_cents for a in one.accounts] != [a.face_cents for a in two.accounts]


def test_account_fields_are_in_range():
    book = build_book(seed=9, n_accounts=500)
    for acc in book.accounts:
        assert acc.band in range(1, 6)
        assert acc.term_years in dict(TERM_YEARS)
        assert acc.months_to_sol == acc.term_years * 12 - 6
        assert 0.35 <= acc.settle_pct <= 0.75
        assert len(acc.draws) == 2 * HORIZON_MONTHS
        assert acc.face_cents >= 20000


def test_band_multipliers_are_ordered():
    assert list(BAND_MULT) == sorted(BAND_MULT)
    assert len(set(BAND_MULT)) == 5


def test_book_stats_add_up():
    book = build_book(seed=9, n_accounts=800)
    stats = book.stats()
    assert stats["accounts"] == 800
    assert stats["total_face_cents"] == sum(a.face_cents for a in book.accounts)
    assert stats["bands"]["1"] + stats["bands"]["5"] <= 800
    assert sum(stats["terms"].values()) == 800
    assert stats["months_to_sol_min"] == 30
    assert stats["months_to_sol_max"] == 114
