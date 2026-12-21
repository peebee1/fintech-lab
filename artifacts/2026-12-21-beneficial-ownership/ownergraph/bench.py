"""Benchmark ownership rules on the synthetic registry.

The question is not whether a 25 percent test is hard arithmetic. It is how much
of the real ownership set a rule recovers for the number of documents it asks
the customer to produce. Every row in the table is a different number of holding
layers opened.
"""

from __future__ import annotations

from .book import SEED, Book, book_stats, build_book, truth_from_exact
from .registry import effective_shares, exact_shares, records_needed
from .rules import EXACT_LINE, POLICIES, owners_found

THRESHOLDS = (0.05, 0.10, 0.15, 0.25, 0.50)


def benchmark_book(book: Book, seed: int = SEED, thresholds=THRESHOLDS) -> dict:
    registry = book.registry
    customers = registry.customers
    n = len(customers)
    truth = truth_from_exact(book)
    truth_pairs = sum(len(v) for v in truth.values())

    max_sum_error = 0.0
    max_gap = 0.0
    exact_on_line = 0
    for customer in customers:
        shares = effective_shares(registry, customer, None)
        exact = exact_shares(registry, customer)
        max_sum_error = max(max_sum_error, abs(sum(shares.values()) - 1.0))
        for person in set(shares) | set(exact):
            max_gap = max(max_gap, abs(shares.get(person, 0.0) - float(exact.get(person, 0))))
        exact_on_line += sum(1 for v in exact.values() if v == EXACT_LINE)

    rows = []
    discovery = []
    first_seen: dict[str, set[str]] = {c: set() for c in customers}
    base_docs = None
    for label, steps in POLICIES:
        found = {c: owners_found(registry, c, steps) for c in customers}
        pairs = sum(len(v) for v in found.values())
        caught = sum(len(found[c] & truth[c]) for c in customers)
        wrong = sum(len(found[c] - truth[c]) for c in customers)
        records = sum(len(records_needed(registry, c, steps)) for c in customers)
        documents = records + pairs
        if base_docs is None:
            base_docs = documents
        new_pairs = 0
        for customer in customers:
            new = (found[customer] & truth[customer]) - first_seen[customer]
            new_pairs += len(new)
            first_seen[customer] |= found[customer]
        discovery.append({"policy": label, "first_found": new_pairs})
        rows.append(
            {
                "policy": label,
                "steps": -1 if steps is None else steps,
                "pairs_found": pairs,
                "truth_pairs": truth_pairs,
                "caught": caught,
                "wrong": wrong,
                "recall_pct": round(100.0 * caught / truth_pairs, 2) if truth_pairs else 0.0,
                "precision_pct": round(100.0 * caught / pairs, 2) if pairs else 0.0,
                "customers_no_owner": sum(1 for c in customers if not found[c]),
                "customers_missing": sum(1 for c in customers if truth[c] - found[c]),
                "entity_records": records,
                "documents": documents,
                "documents_per_customer": round(documents / n, 2) if n else 0.0,
                "extra_documents_pct": round(100.0 * (documents - base_docs) / base_docs, 1),
            }
        )

    records_full = sum(len(records_needed(registry, c, None)) for c in customers)
    full_pairs = truth_pairs
    full_docs = records_full + full_pairs
    sweep = []
    for threshold in thresholds:
        flagged = 0
        for customer in customers:
            shares = effective_shares(registry, customer, None)
            flagged += sum(1 for v in shares.values() if v >= threshold - 1e-12)
        documents = records_full + flagged
        sweep.append(
            {
                "threshold_pct": round(100.0 * threshold, 1),
                "persons_flagged": flagged,
                "names_beyond_legal_line": flagged - full_pairs,
                "documents": documents,
                "extra_documents_pct": round(100.0 * (documents - full_docs) / full_docs, 1),
            }
        )

    near_pairs = 0
    near_share = 0.0
    for customer in customers:
        for value in effective_shares(registry, customer, None).values():
            if 0.10 - 1e-12 <= value < 0.25 - 1e-12:
                near_pairs += 1
                near_share += value

    stats = book_stats(book)
    stats.update(
        {
            "customers_with_no_owner": sum(1 for c in customers if not truth[c]),
            "truth_owners": truth_pairs,
            "truth_owners_per_customer": round(truth_pairs / n, 2) if n else 0.0,
            "owners_exactly_on_line": exact_on_line,
        }
    )
    return {
        "seed": seed,
        "book": stats,
        "closure": {
            "max_sum_error": float(f"{max_sum_error:.3e}"),
            "max_float_exact_gap": float(f"{max_gap:.3e}"),
        },
        "rules": rows,
        "discovery": discovery,
        "threshold_sweep": sweep,
        "near_line": {
            "pairs_10_to_25_pct": near_pairs,
            "equity_held_pct_of_book": round(100.0 * near_share / n, 2) if n else 0.0,
        },
    }


def run_bench(seed: int = SEED) -> dict:
    return benchmark_book(build_book(seed=seed), seed=seed)


def _pct(value: float) -> str:
    return f"{value:.2f}"


def render_markdown(summary: dict) -> str:
    book = summary["book"]
    closure = summary["closure"]
    rules = summary["rules"]
    lines = [
        "# Beneficial ownership at 25 percent is a path problem",
        "",
        f"Synthetic registry of {book['customers']:,} customer entities held through "
        f"{book['holding_entities']:,} holding entities in chains up to {book['max_chain']} layers, "
        f"{book['ownership_edges']:,} ownership edges, {book['persons_named']:,} natural persons named.",
        "Rule under test: 25 percent or more effective ownership (31 CFR 1010.230 ownership prong).",
        "The control person prong is out of scope and is not counted here.",
        "",
        "## Book",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| Customer entities | {book['customers']:,} |",
        f"| Holding entities | {book['holding_entities']:,} |",
        f"| Ownership edges | {book['ownership_edges']:,} |",
        f"| Persons named in any record | {book['persons_named']:,} |",
        f"| Mean chain length | {book['mean_chain']:.2f} layers |",
        f"| Longest chain | {book['max_chain']} layers |",
        f"| Beneficial owners (exact closure) | {book['truth_owners']:,} |",
        f"| Owners per customer | {book['truth_owners_per_customer']:.2f} |",
        f"| Customers with no owner at or above 25 percent | {book['customers_with_no_owner']:,} |",
        f"| Owners sitting exactly on 25.00 percent | {book['owners_exactly_on_line']:,} |",
        f"| Max error, shares sum to 1 | {closure['max_sum_error']:.2e} |",
        f"| Max gap, float vs exact closure | {closure['max_float_exact_gap']:.2e} |",
        "",
        "## Rules",
        "",
        "| Policy | Owners found | Recall | Precision | Customers with no owner | Customers missing one | Entity records | Total documents | Extra documents |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rules:
        lines.append(
            f"| {row['policy']} | {row['pairs_found']:,} | {_pct(row['recall_pct'])}% | "
            f"{_pct(row['precision_pct'])}% | {row['customers_no_owner']:,} | "
            f"{row['customers_missing']:,} | {row['entity_records']:,} | "
            f"{row['documents']:,} | +{row['extra_documents_pct']:.1f}% |"
        )
    lines += [
        "",
        "Total documents are entity ownership records pulled plus one identity certification per "
        "person reported. Extra documents are measured against the direct record only row.",
        "",
        "## First layer where an owner becomes visible",
        "",
        "| Policy | Owners first found |",
        "|---|---|",
    ]
    for row in summary["discovery"]:
        lines.append(f"| {row['policy']} | {row['first_found']:,} |")
    lines += [
        "",
        "## Risk based lower lines, full look through",
        "",
        "| Line | Persons flagged | Names beyond the legal line | Documents | Extra documents vs the 25 percent line |",
        "|---|---|---|---|---|",
    ]
    for row in summary["threshold_sweep"]:
        lines.append(
            f"| {row['threshold_pct']:.0f}% | {row['persons_flagged']:,} | "
            f"{row['names_beyond_legal_line']:+,} | {row['documents']:,} | "
            f"{row['extra_documents_pct']:+.1f}% |"
        )
    near = summary["near_line"]
    lines += [
        "",
        "## What the line leaves off",
        "",
        f"Persons between 10 and 25 percent effective: {near['pairs_10_to_25_pct']:,} customer-person pairs, "
        f"holding {near['equity_held_pct_of_book']:.2f} percent of the book's equity at full look through, "
        "none of whom is a beneficial owner under the 25 percent test.",
        "",
    ]
    return "\n".join(lines)
