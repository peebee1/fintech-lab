"""Score eight wash sale implementations on one synthetic book.

The statutory engine is the reference. Every other policy runs the same book
with exactly one rule changed, and each policy keeps its own lot ledger, so a
policy that skips a basis step up also changes which later sales realise a loss.
Class rows therefore carry the clean comparison: the dollars the rule under
test drops, on the class of sale that rule exists for.
"""

from __future__ import annotations

from .book import N_TAXPAYERS, SEED, build_book, book_stats
from .engine import POLICIES, RATE_BP, WINDOW_DAYS, run

POLICY_NAMES = tuple(p.name for p in POLICIES)


def run_bench(seed: int = SEED, n_taxpayers: int = N_TAXPAYERS) -> dict:
    book = build_book(seed, n_taxpayers)
    stats = book_stats(book)
    rows = [run(book, policy) for policy in POLICIES]
    by = {r["policy"]: r for r in rows}
    stat, ignore = by["statutory"], by["ignore"]
    for r in rows:
        r["extra_tax_cents"] = r["tax_cents"] - stat["tax_cents"]
        r["missed_disallowed_cents"] = stat["disallowed"] - r["disallowed"]
        r["missed_sales"] = stat["detected_sales"] - r["detected_sales"]

    classes = []
    for name in book.classes:
        s = stat["classes"][name]
        classes.append({
            "cls": name,
            "sales": s["sales"],
            "loss_sales": s["loss_sales"],
            "expected_shares": s["expected_shares"],
            "matched_shares": s["matched_shares"],
            "disallowed": s["disallowed"],
            "detected": s["detected"],
            "share_bp": (round(10000 * s["disallowed"] / stat["disallowed"])
                         if stat["disallowed"] else 0),
        })

    invariants = {
        "policy_runs": len(rows),
        "disallowed_identity_breaks": sum(
            1 for r in rows
            if r["disallowed"] != r["basis_added"] + r["permanent"] + r["dropped"]
        ),
        "basis_identity_breaks": sum(
            1 for r in rows if r["basis_added"] != r["recovered"] + r["open_bump"]
        ),
        "realized_total_mismatch": sum(
            1 for r in rows if r["realized_economic"] != ignore["realized_economic"]
        ),
        "book_pnl_mismatch": int(
            ignore["net_taxable"] != stats["gain_cents"] - stats["loss_cents"]
        ),
        "label_share_breaks": stat["sales"] - stat["labeled_exact"],
        "reconciliation_breaks": int(
            stat["net_taxable"] - ignore["net_taxable"]
            != stat["open_bump"] + stat["permanent"]
        ),
    }

    binds = {
        "label_sales": stat["label_sales"],
        "detected_sales": stat["detected_sales"],
        "same_day_disallowed": stat["classes"]["same_day"]["disallowed"],
        "partial_disallowed": stat["classes"]["partial"]["disallowed"],
        "late_disallowed": stat["classes"]["late"]["disallowed"],
        "ira_permanent": stat["permanent"],
        "prior_disallowed": stat["classes"]["prior"]["disallowed"],
        "drip_disallowed": stat["classes"]["drip"]["disallowed"],
        "tack_flips": stat["tack_flips"],
        "recovered_cents": stat["recovered"],
        "open_bump_cents": stat["open_bump"],
        "forward_prior_disallowed": by["forward_only"]["classes"]["prior"]["disallowed"],
        "forward_drip_disallowed": by["forward_only"]["classes"]["drip"]["disallowed"],
        "whole_partial_disallowed": by["whole_only"]["classes"]["partial"]["disallowed"],
        "ira_blind_ira_disallowed": by["ira_blind"]["classes"]["ira"]["disallowed"],
        "no_basis_dropped": by["no_basis_add"]["dropped"],
    }

    return {
        "seed": seed,
        "window_days": WINDOW_DAYS,
        "rate_bp": RATE_BP,
        "book": stats,
        "policies": rows,
        "classes": classes,
        "invariants": invariants,
        "binds": binds,
    }
