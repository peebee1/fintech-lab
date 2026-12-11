"""The book: deterministic, plausible, and drawn before ids are used."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from settlefail.book import build_book
from settlefail.model import CAUSE_FIX_DAYS, CAUSES


def test_the_same_seed_builds_the_same_book():
    assert build_book(seed=11, days=12, per_day=40) == build_book(seed=11, days=12, per_day=40)


def test_a_different_seed_builds_a_different_book():
    assert build_book(seed=11, days=12, per_day=40) != build_book(seed=12, days=12, per_day=40)


def test_every_instruction_settles_inside_the_book_window(small_book):
    assert all(2 <= i.isd <= small_book.days - 1 for i in small_book.instructions)


def test_ids_are_unique_and_dense(small_book):
    ids = [i.id for i in small_book.instructions]
    assert ids == list(range(len(ids)))


def test_the_instruction_count_matches_the_draw(small_book):
    low = (small_book.per_day - 70) * (small_book.days - 2)
    high = (small_book.per_day + 70) * (small_book.days - 2)
    assert low <= len(small_book.instructions) <= high


def test_the_fail_rate_is_in_a_plausible_band(bench):
    assert 250 <= bench["book"]["fail_rate_bps"] <= 600


def test_every_cause_is_present_on_the_bench_book(bench):
    assert set(bench["book"]["by_cause"]) == set(CAUSES)
    assert min(bench["book"]["by_cause"].values()) > 10


def test_fix_days_respect_the_cause_window(small_book):
    for fail in small_book.fails:
        lo, hi = CAUSE_FIX_DAYS[fail.cause]
        assert lo <= fail.fix_days <= hi


def test_the_deliverable_portion_is_a_partial_release(small_book):
    assert all(3_500 <= f.deliverable_bps <= 9_500 for f in small_book.fails)


def test_fails_are_ordered_by_arrival(small_book):
    keys = [(f.instruction.isd, f.instruction.id) for f in small_book.fails]
    assert keys == sorted(keys)


def test_the_book_has_value_and_the_fails_are_a_slice_of_it(bench):
    book = bench["book"]
    assert book["notional_cents"] > 0
    assert 0 < book["fail_cents"] < book["notional_cents"]
    assert book["median_ticket_cents"] > 0


def test_groups_cover_all_three_liquidity_buckets(small_book):
    assert {i.group for i in small_book.instructions} == {"liquid", "illiquid", "sme"}
