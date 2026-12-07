"""Score the policies, price each lever, and prove the ratio arithmetic."""

from __future__ import annotations

from .book import build_book
from .model import (
    CEILING_BPS,
    CYCLES,
    SEED,
    SETTLED,
    bps,
)
from .policies import POLICIES, Policy, Result, replay, run_all

PREEMPTIVE = ("new_payer_screen", "amount_cap", "block_3y", "block_2y", "block_repeats")
MANDATE_YEARS = (1, 2, 3, 4, 5)
CAP_LADDER = (1, 2, 3, 4)
SCREEN_LADDER = (0.20, 0.35, 0.50, 0.75, 1.00)


def _cohort(base: Result, result: Result) -> dict:
    """What the debits this rule removed were doing under the baseline."""

    own = bps(result.blocked_r05, result.blocked_debits)
    return {
        "key": result.key,
        "label": result.label,
        "blocked_debits": result.blocked_debits,
        "blocked_r05": result.blocked_r05,
        "cohort_rate_bps": own,
        "book_rate_bps": base.rate_bps,
        "rate_bps": result.rate_bps,
        "moves_against": own < base.rate_bps,
    }


def _mandate_sweep(book, base: Result) -> list[dict]:
    rows = []
    for years in MANDATE_YEARS:
        policy = Policy(f"mandate_{years}y", f"Mandates older than {years} years",
                        block_mandate_years=years)
        result = replay(book, policy)
        rows.append(
            {
                "years": years,
                "blocked_debits": result.blocked_debits,
                "blocked_r05": result.blocked_r05,
                "cohort_rate_bps": bps(result.blocked_r05, result.blocked_debits),
                "rate_bps": result.rate_bps,
                "reduction_bps": base.rate_bps - result.rate_bps,
                "forgone_cents": result.forgone_cents,
                "net_change_cents": result.net_cents - base.net_cents,
            }
        )
    return rows


def _cap_sweep(book, base: Result) -> list[dict]:
    rows = []
    for cap in CAP_LADDER:
        policy = Policy(f"cap_{cap}", f"Block after {cap} unauthorized returns",
                        block_after_r05=cap)
        result = replay(book, policy)
        rows.append(
            {
                "cap": cap,
                "r05": result.r05,
                "submitted": result.submitted,
                "rate_bps": result.rate_bps,
                "reduction_bps": base.rate_bps - result.rate_bps,
                "forgone_cents": result.forgone_cents,
            }
        )
    return rows


def _screen_sweep(book, base: Result) -> list[dict]:
    rows = []
    for threshold in SCREEN_LADDER:
        policy = Policy(f"screen_{threshold}", f"New payer screen {threshold}",
                        new_payer_screen=threshold)
        result = replay(book, policy)
        rows.append(
            {
                "threshold": threshold,
                "blocked_debits": result.blocked_debits,
                "r01_removed": result.blocked_debits - result.blocked_r05,
                "r05_removed": result.blocked_r05,
                "rate_bps": result.rate_bps,
                "reduction_bps": base.rate_bps - result.rate_bps,
                "forgone_cents": result.forgone_cents,
            }
        )
    return rows


def run(seed: int = SEED) -> dict:
    book = build_book(seed=seed)
    results = run_all(book)
    base = results[0]
    by_key = {r.key: r for r in results}
    totals = book.totals()

    # A retry policy's rate improves for two reasons at once. Split them: a retry that
    # settles adds a debit and a collection; a retry that fails adds a debit and a return
    # that is not unauthorized. Only the second one is pure denominator.
    retry_rows = []
    for key in ("retry_r01", "repeats_retry"):
        result = by_key[key]
        settled_gain = result.settled_count - base.settled_count + result.blocked_debits
        failed = max(0, result.retries - settled_gain)
        without = bps(result.r05, result.submitted - failed)
        retry_rows.append(
            {
                "key": key,
                "retries": result.retries,
                "failed_retries": failed,
                "rate_bps": result.rate_bps,
                "rate_without_failed_bps": without,
                "denominator_bps": without - result.rate_bps,
            }
        )

    policies = []
    for result in results:
        reduction = base.rate_bps - result.rate_bps
        net_change = result.net_cents - base.net_cents
        policies.append(
            {
                **result.as_dict(),
                "reduction_bps": reduction,
                "net_change_cents": net_change,
                "cost_per_bp_cents": (
                    int(round(-net_change / reduction)) if reduction > 0 else None
                ),
                "compliant": result.rate_bps <= CEILING_BPS,
            }
        )

    compliant = [p for p in policies if p["compliant"] and not p["key"] == "oracle"]
    cheapest = max(compliant, key=lambda p: p["net_cents"]) if compliant else None
    failing = [p for p in policies if not p["compliant"]]
    nearest_failing = min(failing, key=lambda p: p["rate_bps"]) if failing else None

    cohorts = [_cohort(base, by_key[key]) for key in PREEMPTIVE]
    mandate = _mandate_sweep(book, base)
    caps = _cap_sweep(book, base)
    screens = _screen_sweep(book, base)

    # The one arithmetic the whole artifact rests on: removing a cohort of d debits that
    # carried r unauthorized returns moves the rate to (R - r) / (N - d).
    for row in cohorts:
        expected = bps(base.r05 - row["blocked_r05"], base.submitted - row["blocked_debits"])
        row["identity_holds"] = expected == row["rate_bps"]

    settled_base = sum(1 for d in book.debits if d.outcome == SETTLED)
    block_only = ("new_payer_screen", "amount_cap", "block_3y", "block_2y", "block_repeats")
    never_invents = all(
        by_key[key].settled_count <= settled_base and by_key[key].submitted <= base.submitted
        for key in block_only
    )

    invariants = {
        "debits_accounted": all(
            r.settled_count + sum(r.returns.values()) == r.submitted for r in results
        ),
        "rates_reported": all(r.rate_bps == bps(r.r05, r.submitted) for r in results),
        "ratio_identity": all(
            r.r05 == base.r05 - r.blocked_r05 - r.confirmed_r05 + r.added_r05 for r in results
        ),
        "oracle_is_the_floor": min(r.rate_bps for r in results) == by_key["oracle"].rate_bps,
        "preemptive_follows_the_cohort": all(
            (row["rate_bps"] > base.rate_bps) == (row["cohort_rate_bps"] < base.rate_bps)
            for row in cohorts
        ),
        "cohort_identity": all(row["identity_holds"] for row in cohorts),
        "retry_r05_doubles": by_key["retry_r05"].r05 == 2 * base.r05,
        "retry_leaves_the_numerator": by_key["retry_r01"].r05 == base.r05,
        "campaign_reach_is_monotone": (
            by_key["campaign_phone"].rate_bps <= by_key["campaign_email"].rate_bps
            and by_key["campaign_phone"].forgone_cents <= by_key["campaign_email"].forgone_cents
        ),
        "a_block_never_invents_a_settlement": never_invents,
        "book_classes_sum": sum(totals.values()) == len(book.debits),
    }

    return {
        "seed": seed,
        "ceiling_bps": CEILING_BPS,
        "horizon_cycles": CYCLES,
        "book": {
            "customers": len(book.customers),
            "debits": len(book.debits),
            "billed_cents": book.billed_cents(),
            "settled_cents": sum(d.cents for d in book.debits if d.outcome == SETTLED),
            "r05_cents": book.unauthorized_cents(),
            "rate_bps": bps(totals["r05"], len(book.debits)),
            "classes": [
                {"key": key, "count": totals[key],
                 "cents": sum(d.cents for d in book.debits if d.outcome == key)}
                for key in ("r01", "r02", "r05")
            ],
            "affected_customers": sum(1 for c in book.customers if c.ever_r05),
            "stale_customers": sum(1 for c in book.customers if c.stale),
            "revoking_customers": sum(1 for c in book.customers if c.revoke_cycle is not None),
            "never_authorized": sum(1 for c in book.customers if c.never_authorized),
            "new_payers": sum(1 for c in book.customers if c.new_payer),
        },
        "policies": policies,
        "cohorts": cohorts,
        "mandate_sweep": mandate,
        "cap_sweep": caps,
        "screen_sweep": screens,
        "retry_split": retry_rows,
        "cheapest_compliant": cheapest["key"] if cheapest else None,
        "nearest_failing": nearest_failing["key"] if nearest_failing else None,
        "invariants": invariants,
    }
