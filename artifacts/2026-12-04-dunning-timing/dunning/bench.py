"""Score every policy on one book, then price the two channels that are not retries."""

from __future__ import annotations

from .book import ISSUERS, SEED, SUBSCRIBERS, Book, build_book, cause_totals, expiry_totals
from .model import CYCLES, DAYS_PER_MONTH, bps
from .policies import POLICIES, replay, run_all

HORIZON = CYCLES * DAYS_PER_MONTH
WINDOW_OFFSETS = (0, 1, 2, 3, 5, 7, 10, 14, 18, 21, 25, 29)
GAP_BUCKETS = ((1, 2), (3, 7), (8, 14), (15, 21), (22, 60))


def single_retry(book: Book, offset: int) -> dict:
    """One attempt on the billing day and one at +offset, on the same failures."""

    recovered_cents = 0
    recovered_charges = 0
    attempts = 0
    failed_attempts = 0
    if_cents = 0
    if_recovered = 0
    for charge in book.failed:
        settle = charge.success_day
        is_if = charge.cause == "insufficient_funds"
        if is_if:
            if_cents += charge.amount_cents
        attempts += 1
        if settle is not None and settle <= charge.abs_day:
            recovered_cents += charge.amount_cents
            recovered_charges += 1
            if is_if:
                if_recovered += charge.amount_cents
            continue
        failed_attempts += 1
        if offset <= 0:
            continue
        attempts += 1
        if settle is not None and settle <= charge.abs_day + offset:
            recovered_cents += charge.amount_cents
            recovered_charges += 1
            if is_if:
                if_recovered += charge.amount_cents
        else:
            failed_attempts += 1
    return {
        "offset_days": offset,
        "attempts": attempts,
        "failed_attempts": failed_attempts,
        "recovered_charges": recovered_charges,
        "recovered_cents": recovered_cents,
        "recovery_bps": bps(recovered_cents, book.failed_cents()),
        "if_cents": if_cents,
        "if_recovered_cents": if_recovered,
        "if_recovery_bps": bps(if_recovered, if_cents),
    }


def payday_gap(book: Book) -> list[dict]:
    """How long an insufficient funds charge actually needs before it can clear."""

    rows = []
    for low, high in GAP_BUCKETS:
        bucket = [
            c for c in book.failed
            if c.cause == "insufficient_funds" and c.success_day is not None
            and low <= c.success_day - c.abs_day <= high
        ]
        rows.append(
            {
                "from_days": low,
                "to_days": high,
                "charges": len(bucket),
                "cents": sum(c.amount_cents for c in bucket),
            }
        )
    return rows


def coverage_sensitivity(seed: int, subscribers: int) -> dict:
    """The same book twice, with the update channel's reach inverted."""

    out = {}
    for mode in ("model", "swap"):
        book = build_book(seed=seed, subscribers=subscribers, coverage=mode)
        baseline = replay(book, "one_shot")
        updater = replay(book, "updater_only")
        expiring = [s for s in book.subscribers if s.expiry_day <= HORIZON]
        out[mode] = {
            "coverage": mode,
            "subscribers": len(book.subscribers),
            "expiring_cards": len(expiring),
            "covered_cards": sum(1 for s in expiring if s.updater_fix),
            "expiry_failures": sum(1 for c in book.failed if c.cause == "expired"),
            "one_shot_cents": baseline.recovered_cents,
            "updater_cents": updater.recovered_cents,
            "updater_gain_cents": updater.recovered_cents - baseline.recovered_cents,
        }
    out["difference_cents"] = out["model"]["updater_gain_cents"] - out["swap"]["updater_gain_cents"]
    return out


def issuer_table(book: Book) -> list[dict]:
    rows = []
    subs = book.subscribers
    for name, (share, multiplier, participates, fix_rate) in ISSUERS.items():
        members = [s for s in subs if s.issuer == name]
        expiring = [s for s in members if s.expiry_day <= HORIZON]
        failures = [c for c in book.failed if c.cause == "expired" and subs[c.sub].issuer == name]
        rows.append(
            {
                "issuer": name,
                "declared_share_bps": share,
                "subscribers": len(members),
                "reissue_multiplier_bps": multiplier,
                "updater_participates": participates,
                "expiring_cards": len(expiring),
                "covered_cards": sum(1 for s in expiring if s.updater_fix),
                "expiry_failures": len(failures),
                "expiry_failed_cents": sum(c.amount_cents for c in failures),
            }
        )
    return rows


def run(seed: int = SEED, subscribers: int = SUBSCRIBERS) -> dict:
    book = build_book(seed=seed, subscribers=subscribers)
    results = run_all(book)
    causes = cause_totals(book)
    failed_charges = sum(row["charges"] for key, row in causes.items() if key != "none")
    failed_cents = sum(row["cents"] for key, row in causes.items() if key != "none")

    sweeps = [single_retry(book, offset) for offset in WINDOW_OFFSETS]
    coverage = coverage_sensitivity(seed, subscribers)
    ceiling = next(r.recovered_cents for r in results if r.key == "oracle_all")

    invariants = {
        "charges_accounted": all(
            r.recovered_charges + r.written_off_charges == failed_charges for r in results
        ),
        "cents_accounted": all(r.recovered_cents + r.written_off_cents == r.failed_cents for r in results),
        "same_book_across_policies": len({r.failed_cents for r in results}) == 1,
        "ceiling_dominates": all(r.recovered_cents <= ceiling for r in results),
        "window_binds": sweeps[-1]["recovered_cents"] > sweeps[0]["recovered_cents"],
        "gap_covers_the_class": sum(row["charges"] for row in payday_gap(book))
        == sum(1 for c in book.failed if c.cause == "insufficient_funds"),
        "updater_reaches_both_scenarios": coverage["model"]["covered_cards"] > 0
        and coverage["swap"]["covered_cards"] > 0,
    }

    return {
        "seed": seed,
        "coverage_mode": book.coverage,
        "horizon_cycles": CYCLES,
        "days_per_month": DAYS_PER_MONTH,
        "book": {
            "subscribers": len(book.subscribers),
            "charges": len(book.charges),
            "billed_cents": sum(c.amount_cents for c in book.charges),
            "failed_charges": failed_charges,
            "failed_cents": failed_cents,
            "failure_charge_bps": bps(failed_charges, len(book.charges)),
            "failure_value_bps": bps(failed_cents, sum(c.amount_cents for c in book.charges)),
            "expiring_cards": sum(1 for s in book.subscribers if s.expiry_day <= HORIZON),
            "covered_expiring_cards": sum(
                1 for s in book.subscribers if s.expiry_day <= HORIZON and s.updater_fix
            ),
            "causes": [
                {
                    "cause": key,
                    "charges": row["charges"],
                    "cents": row["cents"],
                    "share_bps": bps(row["charges"], failed_charges),
                }
                for key, row in causes.items()
                if key != "none"
            ],
        },
        "issuers": issuer_table(book),
        "policies": [r.as_dict() for r in results],
        "window_sweep": sweeps,
        "payday_gap": payday_gap(book),
        "expiry": expiry_totals(book),
        "coverage_sensitivity": coverage,
        "invariants": invariants,
    }
