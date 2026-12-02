"""Evaluate controls on the synthetic book and produce the committed numbers."""

from __future__ import annotations

from typing import Callable

from .book import Book, build_book
from .model import BLOCK, CALLBACK, RELEASE, Decision, Payment
from .policies import POLICIES, Context, bank_change_threshold_factory

CALLBACK_MINUTES = 8
BLOCK_MINUTES = 12
APPROVAL_MINUTES = 20
STAFF_CENTS_PER_MINUTE = 75
CALLBACK_DELAY_DAYS = 1
BLOCK_DELAY_DAYS = 2
APPROVAL_DELAY_DAYS = 1
DISCOUNT_BPS = 200
LATE_FEE_BPS = 150
CALLBACK_CATCH_BPS = 9500


def _outcome(p: Payment, d: Decision) -> tuple[int, int, int, int]:
    """Return (delay_days, staff_minutes, discount_cents, late_fee_cents) for a legit row."""

    if d.verdict == RELEASE:
        return 0, 0, 0, 0
    if d.verdict == BLOCK:
        delay, minutes = BLOCK_DELAY_DAYS, BLOCK_MINUTES
    elif d.rule == "second_approver":
        delay, minutes = APPROVAL_DELAY_DAYS, APPROVAL_MINUTES
    else:
        delay, minutes = CALLBACK_DELAY_DAYS, CALLBACK_MINUTES
    release_day = p.scheduled_day + delay
    discount = 0
    if p.discount_deadline is not None and release_day > p.discount_deadline:
        discount = p.amount_cents * DISCOUNT_BPS // 10_000
    late = p.amount_cents * LATE_FEE_BPS // 10_000 if release_day > p.due_day else 0
    return delay, minutes, discount, late


def evaluate(book: Book, fn: Callable[[Payment, Context], Decision]) -> dict:
    ctx = Context(book)
    actions = {RELEASE: 0, CALLBACK: 0, BLOCK: 0}
    rules: dict[str, int] = {}
    caught_cents = lost_cents = 0
    caught_rows = lost_rows = 0
    holds = fraud_holds = 0
    legit_delayed = 0
    legit_delayed_cents = 0
    legit_released_cents = 0
    discount = late = minutes = 0
    fraud_rows = 0

    for p in book.payments:
        d = fn(p, ctx)
        actions[d.verdict] += 1
        if d.verdict != RELEASE:
            rules[d.rule] = rules.get(d.rule, 0) + 1
            holds += 1
        if p.is_fraud:
            fraud_rows += 1
            verifies = d.verdict == BLOCK or (
                d.verdict == CALLBACK and d.rule != "second_approver"
            )
            caught = verifies and (d.verdict == BLOCK or p.callback_catches)
            if d.verdict == CALLBACK:
                minutes += APPROVAL_MINUTES if d.rule == "second_approver" else CALLBACK_MINUTES
            elif d.verdict == BLOCK:
                minutes += BLOCK_MINUTES
            if caught:
                caught_cents += p.amount_cents
                caught_rows += 1
                if d.verdict != RELEASE:
                    fraud_holds += 1
            else:
                lost_cents += p.amount_cents
                lost_rows += 1
        else:
            delay, staff, disc, fee = _outcome(p, d)
            if d.verdict != RELEASE:
                legit_delayed += 1
                legit_delayed_cents += p.amount_cents
            else:
                legit_released_cents += p.amount_cents
            minutes += staff
            discount += disc
            late += fee

    staff_cents = minutes * STAFF_CENTS_PER_MINUTE
    total = lost_cents + discount + late + staff_cents
    intended = book.fraud_value_cents
    return {
        "actions": actions,
        "rules": dict(sorted(rules.items())),
        "fraud_rows": fraud_rows,
        "fraud_caught_rows": caught_rows,
        "fraud_lost_rows": lost_rows,
        "fraud_caught_cents": caught_cents,
        "fraud_lost_cents": lost_cents,
        "recall_bps": caught_cents * 10_000 // intended if intended else 0,
        "holds": holds,
        "hold_precision_bps": fraud_holds * 10_000 // holds if holds else None,
        "legit_delayed": legit_delayed,
        "legit_delayed_cents": legit_delayed_cents,
        "legit_released_cents": legit_released_cents,
        "discount_lost_cents": discount,
        "late_fee_cents": late,
        "staff_minutes": minutes,
        "staff_cents": staff_cents,
        "total_cost_cents": total,
        "callback_calls_per_day_x100": actions[CALLBACK] * 100 // book.horizon_days,
    }


def threshold_side_step(thefts, limit_cents: int, splits: int) -> int:
    """Value a fixed amount threshold still sees when each theft is split k ways."""

    caught = 0
    for t in thefts:
        if t.intended_cents // splits >= limit_cents:
            caught += t.intended_cents
    return caught


def run(seed: int = 20261202, horizon_days: int = 180, invoices: int = 18000) -> dict:
    book = build_book(seed=seed, horizon_days=horizon_days, invoices=invoices)
    baseline = evaluate(book, POLICIES[0][2])

    policies = []
    for pid, label, fn in POLICIES:
        row = evaluate(book, fn)
        row.update(
            {
                "id": pid,
                "label": label,
                "prevented_cents": row["fraud_caught_cents"],
                "net_saved_cents": baseline["total_cost_cents"] - row["total_cost_cents"],
            }
        )
        policies.append(row)

    sweep = []
    for limit in (1_000_000, 2_500_000, 5_000_000, 10_000_000, 25_000_000):
        row = evaluate(book, bank_change_threshold_factory(limit))
        sweep.append(
            {
                "limit_cents": limit,
                "callbacks": row["actions"][CALLBACK],
                "fraud_lost_cents": row["fraud_lost_cents"],
                "recall_bps": row["recall_bps"],
                "staff_minutes": row["staff_minutes"],
                "total_cost_cents": row["total_cost_cents"],
            }
        )

    split_rows = []
    for splits in (1, 2, 3, 4, 6):
        split_rows.append(
            {
                "splits": splits,
                "caught_25k_cents": threshold_side_step(book.thefts, 2_500_000, splits),
                "caught_50k_cents": threshold_side_step(book.thefts, 5_000_000, splits),
            }
        )

    by_class = []
    for cls, _ in sorted({(t.fraud_class, 0) for t in book.thefts}):
        value = sum(t.intended_cents for t in book.thefts if t.fraud_class == cls)
        rows = sum(t.rows for t in book.thefts if t.fraud_class == cls)
        by_class.append(
            {
                "class": cls,
                "thefts": sum(1 for t in book.thefts if t.fraud_class == cls),
                "rows": rows,
                "value_cents": value,
                "share_bps": value * 10_000 // book.fraud_value_cents,
            }
        )

    fraud = [p for p in book.payments if p.is_fraud]
    legit = [p for p in book.payments if not p.is_fraud]
    amounts = sorted(p.amount_cents for p in legit)
    composite_row = next(r for r in policies if r["id"] == "composite")
    return {
        "seed": seed,
        "horizon_days": horizon_days,
        "cost_model": {
            "staff_cents_per_minute": STAFF_CENTS_PER_MINUTE,
            "callback_minutes": CALLBACK_MINUTES,
            "block_minutes": BLOCK_MINUTES,
            "approval_minutes": APPROVAL_MINUTES,
            "discount_bps": DISCOUNT_BPS,
            "late_fee_bps": LATE_FEE_BPS,
            "callback_catch_bps": CALLBACK_CATCH_BPS,
        },
        "book": {
            "suppliers": len(book.suppliers),
            "payments": len(book.payments),
            "legit_payments": len(legit),
            "fraud_rows": len(fraud),
            "invoices_per_day_x100": len(legit) * 100 // horizon_days,
            "total_cents": book.total_value_cents,
            "legit_cents": book.legit_value_cents,
            "mean_legit_cents": sum(amounts) // len(amounts),
            "median_legit_cents": amounts[len(amounts) // 2],
            "discount_share_bps": sum(1 for p in legit if p.discount_deadline is not None)
            * 10_000
            // len(legit),
            "legit_bank_changes": len({p.account for p in legit if p.bank_changed}),
            "legit_first_payments": sum(1 for p in legit if p.first_payment),
            "stale_phone_vendors": sum(1 for s in book.suppliers if s.stale_phone),
            "fraud_thefts": len(book.thefts),
            "fraud_value_cents": book.fraud_value_cents,
            "fraud_share_bps": book.fraud_value_cents * 10_000 // book.legit_value_cents,
            "fraud_mean_cents": book.fraud_value_cents // len(book.thefts),
            "fraud_rows_per_theft_x100": len(fraud) * 100 // len(book.thefts),
        },
        "classes": by_class,
        "policies": policies,
        "threshold_sweep": sweep,
        "split_sweep": split_rows,
        "composite_rules": composite_row["rules"],
        "invariants": {
            "fraud_conserved": all(
                r["fraud_caught_cents"] + r["fraud_lost_cents"] == book.fraud_value_cents
                for r in policies
            ),
            "legit_conserved": all(
                r["legit_released_cents"] + r["legit_delayed_cents"] == book.legit_value_cents
                for r in policies
            ),
            "decisions_once": all(
                sum(r["actions"].values()) == len(book.payments) for r in policies
            ),
        },
    }
