"""Ownership graph: entities, natural persons, and the closure over holding chains."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

BPS = 10_000


@dataclass(frozen=True)
class Owner:
    kind: str  # "person" or "entity"
    ref: str
    bps: int


@dataclass
class Registry:
    owners: dict[str, list[Owner]] = field(default_factory=dict)
    persons: list[str] = field(default_factory=list)
    customers: list[str] = field(default_factory=list)

    def add(self, entity: str, owners: list[Owner]) -> None:
        self.owners[entity] = owners


def effective_shares(
    registry: Registry, entity: str, steps: int | None = None
) -> dict[str, float]:
    """Effective ownership of natural persons in `entity`.

    steps counts how many holding layers beyond the entity's own record may be
    opened. steps=0 reads only the entity's record: natural persons direct on it
    are returned and entity owners are ignored. steps=None opens every layer.
    The result aggregates across every path and every layer, so a person who
    holds 20 percent directly and 20 percent of a subsidiary that holds 80
    percent of the entity is counted at 36 percent, not at the larger of the two.
    """
    memo: dict[tuple[str, int | None], dict[str, float]] = {}

    def walk(ref: str, left: int | None) -> dict[str, float]:
        key = (ref, left)
        cached = memo.get(key)
        if cached is not None:
            return cached
        out: dict[str, float] = {}
        for owner in registry.owners.get(ref, ()):
            share = owner.bps / BPS
            if owner.kind == "person":
                out[owner.ref] = out.get(owner.ref, 0.0) + share
            elif left is None:
                for person, value in walk(owner.ref, None).items():
                    out[person] = out.get(person, 0.0) + share * value
            elif left > 0:
                for person, value in walk(owner.ref, left - 1).items():
                    out[person] = out.get(person, 0.0) + share * value
        memo[key] = out
        return out

    return walk(entity, steps)


def records_needed(
    registry: Registry, entity: str, steps: int | None = None
) -> set[str]:
    """Entity ownership records a rule with this depth has to pull for one customer.

    The customer's own record is always one of them. Each entity owner it names
    is another record when the rule looks through that layer.
    """
    seen = {entity}
    frontier = {entity}
    hops = 0
    while frontier and (steps is None or hops < steps):
        nxt = set()
        for ref in frontier:
            for owner in registry.owners.get(ref, ()):
                if owner.kind == "entity" and owner.ref not in seen:
                    nxt.add(owner.ref)
        seen |= nxt
        frontier = nxt
        hops += 1
    return seen


def max_chain(registry: Registry) -> int:
    """Longest number of entity hops below any customer."""
    memo: dict[str, int] = {}

    def depth(ref: str) -> int:
        if ref in memo:
            return memo[ref]
        best = 0
        for owner in registry.owners.get(ref, ()):
            if owner.kind == "entity":
                best = max(best, 1 + depth(owner.ref))
        memo[ref] = best
        return best

    return max((depth(c) for c in registry.customers), default=0)


def validate(registry: Registry) -> list[str]:
    """Structural invariants: shares sum to 100 percent, edges resolve, no cycles."""
    problems: list[str] = []
    persons = set(registry.persons)
    for entity in registry.customers:
        if entity not in registry.owners:
            problems.append(f"customer {entity} has no ownership record")
    known = set(registry.owners)
    for entity, owners in registry.owners.items():
        if not owners:
            problems.append(f"{entity} has no owners")
            continue
        total = sum(o.bps for o in owners)
        if total != BPS:
            problems.append(f"{entity} shares sum to {total} bps, not {BPS}")
        for o in owners:
            if o.bps <= 0:
                problems.append(f"{entity} has a non positive share for {o.ref}")
            if o.kind == "person" and o.ref not in persons:
                problems.append(f"{entity} names unknown person {o.ref}")
            if o.kind == "entity" and o.ref not in known:
                problems.append(f"{entity} names unknown entity {o.ref}")
    state: dict[str, int] = {}

    def visit(ref: str) -> bool:
        state[ref] = 1
        for o in registry.owners.get(ref, ()):
            if o.kind != "entity":
                continue
            if state.get(o.ref) == 1:
                problems.append(f"ownership cycle through {o.ref}")
                return True
            if state.get(o.ref) is None and visit(o.ref):
                return True
        state[ref] = 2
        return False

    for entity in registry.owners:
        if state.get(entity) is None:
            visit(entity)
    return problems


def exact_shares(registry: Registry, entity: str) -> dict[str, Fraction]:
    """The same closure in exact rational arithmetic, for cross-checking floats."""
    memo: dict[str, dict[str, Fraction]] = {}

    def walk(ref: str) -> dict[str, Fraction]:
        if ref in memo:
            return memo[ref]
        out: dict[str, Fraction] = {}
        for owner in registry.owners.get(ref, ()):
            share = Fraction(owner.bps, BPS)
            if owner.kind == "person":
                out[owner.ref] = out.get(owner.ref, Fraction(0)) + share
            else:
                for person, value in walk(owner.ref).items():
                    out[person] = out.get(person, Fraction(0)) + share * value
        memo[ref] = out
        return out

    return walk(entity)
