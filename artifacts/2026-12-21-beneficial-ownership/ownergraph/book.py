"""Synthetic registry of layered holding chains.

Every customer sits above a chain of holding entities of random depth. Each
holding entity is owned by the next holding entity plus one or two natural
persons, so a person at the top of the chain holds the product of the shares
along the way, and a person who appears at two levels is counted at both, which
is what the rule requires.

No real company data. Synthetic and labeled as such wherever it is printed.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .registry import BPS, Owner, Registry, exact_shares, max_chain

SEED = 20261221
N_CUSTOMERS = 600
N_PERSONS = 900
DEPTH_WEIGHTS = {0: 14, 1: 20, 2: 24, 3: 20, 4: 12, 5: 7, 6: 3}


def split_bps(rng: random.Random, n: int, weights: list[int] | None = None) -> list[int]:
    """Split 100 percent into n positive integer shares in basis points."""
    if weights is None:
        weights = [rng.randint(1, 9) for _ in range(n)]
    total = sum(weights)
    shares = [w * BPS // total for w in weights]
    largest = max(range(n), key=lambda i: weights[i])
    shares[largest] += BPS - sum(shares)
    return shares


@dataclass
class Book:
    registry: Registry
    chains: dict[str, list[str]]
    depths: dict[str, int]

    @property
    def holding_entities(self) -> list[str]:
        return [e for e in self.registry.owners if e not in set(self.registry.customers)]


def build_book(
    seed: int = SEED, n_customers: int = N_CUSTOMERS, n_persons: int = N_PERSONS
) -> Book:
    """Build one deterministic registry from the seed."""
    rng = random.Random(seed)
    persons = [f"P{i:04d}" for i in range(1, n_persons + 1)]
    registry = Registry(persons=persons)
    chains: dict[str, list[str]] = {}
    depths: dict[str, int] = {}
    next_entity = 1
    depth_choices = list(DEPTH_WEIGHTS)
    depth_weights = [DEPTH_WEIGHTS[d] for d in depth_choices]

    def new_entity() -> str:
        nonlocal next_entity
        name = f"H{next_entity:05d}"
        next_entity += 1
        return name

    for index in range(n_customers):
        customer = f"C{index:04d}"
        registry.customers.append(customer)
        depth = rng.choices(depth_choices, weights=depth_weights)[0]
        sponsors = rng.sample(persons, rng.randint(2, 4))
        chain: list[str] = []
        current = customer
        for level in range(depth):
            holdco = new_entity()
            chain.append(holdco)
            side_count = rng.choices((0, 1, 2), weights=(35, 45, 20))[0] if level == 0 else rng.randint(1, 2)
            side = rng.sample(sponsors, min(side_count, len(sponsors))) if side_count else []
            refs = [Owner("entity", holdco, 0)] + [Owner("person", p, 0) for p in side]
            weights = [rng.randint(8, 16)] + [rng.randint(1, 5) for _ in side]
            shares = split_bps(rng, len(refs), weights)
            registry.add(current, [Owner(o.kind, o.ref, s) for o, s in zip(refs, shares)])
            current = holdco
        holders = rng.sample(sponsors, min(rng.randint(2, 3), len(sponsors)))
        weights = [rng.randint(1, 9) for _ in holders]
        shares = split_bps(rng, len(holders), weights)
        registry.add(current, [Owner("person", p, s) for p, s in zip(holders, shares)])
        chains[customer] = chain
        depths[customer] = depth
    return Book(registry=registry, chains=chains, depths=depths)


def truth_from_exact(book: Book, threshold: float = 0.25) -> dict[str, set[str]]:
    """Owners at or above the line, computed with exact rational arithmetic.

    This is the ground truth the bench compares every rule against. It does not
    share a code path with the float closure the rules use.
    """
    floor = exact_threshold(threshold)
    return {
        customer: {p for p, share in exact_shares(book.registry, customer).items() if share >= floor}
        for customer in book.registry.customers
    }


def exact_threshold(threshold: float):
    from fractions import Fraction

    return Fraction(threshold).limit_denominator(10_000)


def book_stats(book: Book) -> dict:
    registry = book.registry
    edges = sum(len(v) for v in registry.owners.values())
    named = {
        o.ref
        for owners in registry.owners.values()
        for o in owners
        if o.kind == "person"
    }
    chains = list(book.depths.values())
    return {
        "customers": len(registry.customers),
        "holding_entities": len(book.holding_entities),
        "entities_total": len(registry.owners),
        "ownership_edges": edges,
        "persons_named": len(named),
        "persons_in_pool": len(registry.persons),
        "max_chain": max_chain(registry),
        "mean_chain": round(sum(chains) / len(chains), 2),
        "chains_by_depth": {str(d): chains.count(d) for d in sorted(set(chains))},
    }
