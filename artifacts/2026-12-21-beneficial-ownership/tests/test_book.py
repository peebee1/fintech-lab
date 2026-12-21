"""The synthetic registry: determinism, invariants, and the exact closure."""

from __future__ import annotations

import pytest

from ownergraph.book import build_book, truth_from_exact
from ownergraph.registry import BPS, effective_shares, exact_shares, validate


def test_same_seed_builds_the_same_registry(book):
    twin = build_book(seed=11, n_customers=60, n_persons=120)
    assert twin.registry.owners == book.registry.owners
    assert twin.chains == book.chains
    assert twin.depths == book.depths
    other = build_book(seed=12, n_customers=60, n_persons=120)
    assert other.registry.owners != book.registry.owners


def test_registry_passes_every_structural_invariant(book):
    registry = book.registry
    assert validate(registry) == []
    assert len(registry.customers) == 60
    for customer in registry.customers:
        assert sum(o.bps for o in registry.owners[customer]) == BPS
        assert len(book.chains[customer]) == book.depths[customer]
        assert 0 <= book.depths[customer] <= 6
    asked = {c for chain in book.chains.values() for c in chain}
    assert asked <= set(registry.owners)


def test_every_entity_conserves_ownership(book):
    registry = book.registry
    for customer in registry.customers:
        shares = effective_shares(registry, customer)
        assert sum(shares.values()) == pytest.approx(1.0, abs=1e-9)
        exact = exact_shares(registry, customer)
        assert sum(exact.values()) == 1
        for person in set(shares) | set(exact):
            assert shares.get(person, 0.0) == pytest.approx(float(exact.get(person, 0)), abs=1e-9)


def test_truth_comes_from_exact_arithmetic_and_is_a_real_subset(book):
    truth = truth_from_exact(book)
    assert set(truth) == set(book.registry.customers)
    assert any(truth.values())
    for customer, owners in truth.items():
        exact = exact_shares(book.registry, customer)
        assert owners == {p for p, share in exact.items() if share >= 0.25}
        assert owners <= set(exact)


def test_closure_names_exactly_the_people_on_the_reachable_records(book):
    registry = book.registry
    for customer in registry.customers:
        reachable = {customer}
        frontier = {customer}
        while frontier:
            nxt = {o.ref for ref in frontier for o in registry.owners[ref] if o.kind == "entity"}
            nxt -= reachable
            reachable |= nxt
            frontier = nxt
        named = {o.ref for ref in reachable for o in registry.owners[ref] if o.kind == "person"}
        assert set(exact_shares(registry, customer)) == named
