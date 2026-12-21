"""Named rules: recall, precision, depth, and record cost."""

from __future__ import annotations

import pytest

from ownergraph.rules import POLICIES, owners_found
from ownergraph.book import truth_from_exact
from ownergraph.registry import records_needed


def test_every_policy_is_a_subset_of_the_exact_truth(book):
    registry = book.registry
    truth = truth_from_exact(book)
    for customer in registry.customers:
        for label, steps in POLICIES:
            found = owners_found(registry, customer, steps)
            assert found <= truth[customer], f"{label} reported a non owner for {customer}"


def test_direct_rule_reads_only_natural_persons_on_the_customer_record(book):
    registry = book.registry
    for customer in registry.customers:
        expected = {
            o.ref for o in registry.owners[customer] if o.kind == "person" and o.bps >= 2500
        }
        assert owners_found(registry, customer, 0) == expected


def test_recall_rises_and_documents_rise_with_each_layer(book):
    registry = book.registry
    truth = truth_from_exact(book)
    pairs = {}
    for label, steps in POLICIES:
        found = {c: owners_found(registry, c, steps) for c in registry.customers}
        caught = sum(len(found[c] & truth[c]) for c in registry.customers)
        records = sum(len(records_needed(registry, c, steps)) for c in registry.customers)
        pairs[steps] = (caught, records + sum(len(v) for v in found.values()))
    ordered = [pairs[steps] for _, steps in POLICIES]
    assert [row[0] for row in ordered] == sorted(row[0] for row in ordered)
    assert [row[1] for row in ordered] == sorted(row[1] for row in ordered)
    assert ordered[0][0] < ordered[-1][0]
    full_found = {c: owners_found(registry, c, None) for c in registry.customers}
    assert all(full_found[c] == truth[c] for c in registry.customers)


def test_full_look_through_finds_every_owner_and_never_invents_one(summary):
    rules = summary["rules"]
    truth_pairs = summary["book"]["truth_owners"]
    for row in rules:
        assert row["wrong"] == 0
        assert row["precision_pct"] == 100.0
        assert row["caught"] == row["pairs_found"]
    full = rules[-1]
    assert full["policy"] == "full look through"
    assert full["caught"] == truth_pairs
    assert full["recall_pct"] == 100.0
    assert [row["recall_pct"] for row in rules] == sorted(row["recall_pct"] for row in rules)
    assert rules[0]["recall_pct"] < rules[1]["recall_pct"]


def test_discovery_attribution_adds_up_to_the_owner_count(summary):
    total = sum(row["first_found"] for row in summary["discovery"])
    assert total == summary["book"]["truth_owners"]
    full = summary["rules"][-1]
    deepest = summary["discovery"][-1]
    assert deepest["policy"] == full["policy"]
    assert deepest["first_found"] == full["caught"] - summary["rules"][-2]["caught"]
    assert deepest["first_found"] < summary["rules"][-2]["caught"]


@pytest.mark.parametrize("steps", [0, 1, 2, None])
def test_record_count_is_the_customer_plus_entities_within_depth(book, steps):
    registry = book.registry
    for customer in registry.customers[:20]:
        pulled = records_needed(registry, customer, steps)
        assert customer in pulled
        if steps == 0:
            assert pulled == {customer}
        if steps is not None:
            assert len(pulled) <= 1 + steps * 2
