"""The graph closure and its structural invariants."""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from ownergraph.book import split_bps
from ownergraph.registry import (
    BPS,
    Owner,
    Registry,
    effective_shares,
    exact_shares,
    max_chain,
    records_needed,
    validate,
)


def reg(records: dict[str, list[tuple[str, str, int]]]) -> Registry:
    registry = Registry(
        persons=sorted({ref for owners in records.values() for kind, ref, _ in owners if kind == "person"}),
        customers=[c for c in records if c.startswith("C")],
    )
    for entity, owners in records.items():
        registry.add(entity, [Owner(kind, ref, bps) for kind, ref, bps in owners])
    return registry


def test_split_bps_sums_to_whole_and_keeps_every_share_positive():
    rng = random.Random(7)
    for n in range(1, 6):
        for _ in range(200):
            shares = split_bps(rng, n)
            assert sum(shares) == BPS
            assert all(s > 0 for s in shares)
            weighted = split_bps(rng, n, [rng.randint(8, 16)] + [rng.randint(1, 5) for _ in range(n - 1)])
            assert sum(weighted) == BPS
            assert all(s > 0 for s in weighted)


def test_direct_record_is_not_look_through():
    registry = reg(
        {
            "C1": [("person", "A", 5000), ("entity", "H1", 5000)],
            "H1": [("person", "B", 5000), ("person", "C", 5000)],
        }
    )
    direct = effective_shares(registry, "C1", 0)
    assert direct == {"A": pytest.approx(0.5)}
    one = effective_shares(registry, "C1", 1)
    assert one == {"A": pytest.approx(0.5), "B": pytest.approx(0.25), "C": pytest.approx(0.25)}
    assert records_needed(registry, "C1", 0) == {"C1"}
    assert records_needed(registry, "C1", 1) == {"C1", "H1"}
    assert max_chain(registry) == 1
    assert validate(registry) == []


def test_share_is_a_product_along_the_chain():
    registry = reg(
        {
            "C1": [("entity", "H1", 6000), ("person", "X", 4000)],
            "H1": [("entity", "H2", 5000), ("person", "Y", 5000)],
            "H2": [("person", "A", 5000), ("person", "B", 5000)],
        }
    )
    full = effective_shares(registry, "C1")
    assert full["A"] == pytest.approx(0.15)
    assert full["B"] == pytest.approx(0.15)
    assert full["Y"] == pytest.approx(0.30)
    assert full["X"] == pytest.approx(0.40)
    assert sum(full.values()) == pytest.approx(1.0)
    assert set(effective_shares(registry, "C1", 0)) == {"X"}
    assert set(effective_shares(registry, "C1", 1)) == {"X", "Y"}
    assert set(effective_shares(registry, "C1", 2)) == {"X", "Y", "A", "B"}
    assert records_needed(registry, "C1", 1) == {"C1", "H1"}
    assert records_needed(registry, "C1", 2) == {"C1", "H1", "H2"}
    assert records_needed(registry, "C1", None) == {"C1", "H1", "H2"}
    exact = exact_shares(registry, "C1")
    assert exact["A"] == Fraction(3, 20)


def test_a_person_at_two_layers_is_aggregated_not_maxed():
    registry = reg(
        {
            "C1": [("person", "A", 2000), ("entity", "H1", 8000)],
            "H1": [("person", "A", 2000), ("person", "B", 8000)],
        }
    )
    full = effective_shares(registry, "C1")
    assert full["A"] == pytest.approx(0.36)
    assert full["B"] == pytest.approx(0.64)
    assert effective_shares(registry, "C1", 0)["A"] == pytest.approx(0.20)


def test_threshold_is_at_least_twenty_five_percent():
    registry = reg(
        {
            "C1": [("person", "A", 2499), ("person", "B", 7501)],
            "C2": [("entity", "H2", 5000), ("person", "D", 5000)],
            "H2": [("person", "E", 5000)],
        }
    )
    from ownergraph.rules import owners_found

    assert owners_found(registry, "C1", 0) == {"B"}
    assert owners_found(registry, "C2", 1) == {"D", "E"}
    exact = exact_shares(registry, "C2")
    assert exact["E"] == Fraction(1, 4)


def test_validate_names_a_bad_sum_a_cycle_and_an_unknown_person():
    bad_sum = reg({"C1": [("person", "A", 9000)]})
    assert any("9000 bps" in problem for problem in validate(bad_sum))

    cycle = reg(
        {
            "C1": [("entity", "H1", 10000)],
            "H1": [("entity", "H2", 10000)],
            "H2": [("entity", "H1", 10000)],
        }
    )
    assert any("cycle" in problem for problem in validate(cycle))

    unknown = Registry(persons=[], customers=["C1"])
    unknown.add("C1", [Owner("person", "GHOST", 10000)])
    assert any("unknown person GHOST" in problem for problem in validate(unknown))
