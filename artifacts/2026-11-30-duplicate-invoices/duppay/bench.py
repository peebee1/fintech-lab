"""The bench: build the book, run every rule, price the queue against a budget.

Two numbers matter and they are not the same number:

- what a rule catches with unlimited review time, which is its ceiling;
- what it catches with 40 reviews a day, which is what an AP team can pay for.

The difference is the review bill, and a rule that wins on the ceiling and
loses on the bill is a rule that does not ship.
"""

from __future__ import annotations

from dataclasses import dataclass

from .book import DUPLICATE_CLASSES, Book, generate_book
from .rules import BPS, RULES, Flag, flags_for, multi_payee_banks, score_pairs

REVIEW_PER_DAY = 3
SECONDS_PER_REVIEW = 90
CAPACITIES = (1, 2, 3, 5, 10, 40)
THRESHOLDS = (3_000, 3_500, 4_000, 4_500, 5_000, 5_500, 6_000, 6_500, 7_000, 7_500)
HEADLINE_THRESHOLD = 4_500


@dataclass
class Eval:
    reviewed: int
    flagged: int
    hits: int
    false_positives: int
    caught_cents: int
    false_positive_cents: int
    class_caught: dict[str, int]
    class_pairs: dict[str, int]
    turned_away: int
    binding_days: int

    def to_dict(self) -> dict:
        return {
            "flagged": self.flagged,
            "reviewed": self.reviewed,
            "hits": self.hits,
            "false_positives": self.false_positives,
            "precision_bps": self.hits * BPS // self.reviewed if self.reviewed else 0,
            "caught_cents": self.caught_cents,
            "false_positive_cents": self.false_positive_cents,
            "review_seconds": self.reviewed * SECONDS_PER_REVIEW,
            "cents_per_review_minute": (
                self.caught_cents * 60 // (self.reviewed * SECONDS_PER_REVIEW)
                if self.reviewed
                else 0
            ),
            "class_caught_cents": self.class_caught,
            "class_pairs_caught": self.class_pairs,
            "turned_away": self.turned_away,
            "binding_days": self.binding_days,
        }


def _review(book: Book, flags: dict[int, Flag], per_day: int, order: str) -> set[int]:
    days: dict[int, list[Flag]] = {}
    for flag in flags.values():
        days.setdefault(book.invoices[flag.invoice_id].received_day, []).append(flag)
    reviewed: set[int] = set()
    for day, rows in days.items():
        if order == "score":
            rows = sorted(rows, key=lambda f: (-f.score_bps, -book.invoices[f.invoice_id].amount_cents, f.invoice_id))
        elif order == "value":
            rows = sorted(rows, key=lambda f: (-f.score_bps * book.invoices[f.invoice_id].amount_cents, f.invoice_id))
        elif order == "amount":
            rows = sorted(rows, key=lambda f: (-book.invoices[f.invoice_id].amount_cents, f.invoice_id))
        else:
            rows = sorted(rows, key=lambda f: f.invoice_id)
        reviewed.update(f.invoice_id for f in rows[:per_day])
    return reviewed


def evaluate(book: Book, flags: dict[int, Flag], per_day: int | None = None, order: str = "amount") -> Eval:
    duplicates = book.duplicates
    reviewed = set(flags) if per_day is None else _review(book, flags, per_day, order)
    hits = [inv_id for inv_id in reviewed if inv_id in duplicates]
    class_caught = {name: 0 for name in DUPLICATE_CLASSES}
    class_pairs = {name: 0 for name in DUPLICATE_CLASSES}
    for inv_id in hits:
        klass = duplicates[inv_id][1]
        class_caught[klass] += book.invoices[inv_id].amount_cents
        class_pairs[klass] += 1

    day_counts: dict[int, int] = {}
    for flag in flags.values():
        day = book.invoices[flag.invoice_id].received_day
        day_counts[day] = day_counts.get(day, 0) + 1
    limit = per_day if per_day is not None else 10**9
    binding = [count for count in day_counts.values() if count > limit]

    return Eval(
        reviewed=len(reviewed),
        flagged=len(flags),
        hits=len(hits),
        false_positives=len(reviewed) - len(hits),
        caught_cents=sum(book.invoices[i].amount_cents for i in hits),
        false_positive_cents=sum(
            book.invoices[i].amount_cents for i in reviewed if i not in duplicates
        ),
        class_caught=class_caught,
        class_pairs=class_pairs,
        turned_away=len(flags) - len(reviewed),
        binding_days=len(binding),
    )


def _book_stats(book: Book) -> dict:
    amounts = sorted(inv.amount_cents for inv in book.invoices)
    total = sum(amounts)
    duplicate_cents = book.duplicate_cents
    late = [
        dup_id
        for dup_id, (original_id, _klass) in book.duplicates.items()
        if book.invoices[dup_id].received_day - book.invoices[original_id].received_day > 30
    ]
    recurring = [inv for inv in book.invoices if inv.style == "recurring"]
    exact_recurring_pairs = 0
    by_sup: dict[int, list] = {}
    for inv in recurring:
        by_sup.setdefault(inv.supplier_id, []).append(inv)
    for rows in by_sup.values():
        rows.sort(key=lambda i: i.received_day)
        for prev, cur in zip(rows, rows[1:]):
            if prev.amount_cents == cur.amount_cents and cur.received_day - prev.received_day <= 30:
                exact_recurring_pairs += 1
    return {
        "invoices": len(book.invoices),
        "suppliers": len(book.suppliers),
        "total_cents": total,
        "mean_cents": total // len(book.invoices),
        "median_cents": amounts[len(amounts) // 2],
        "max_cents": amounts[-1],
        "duplicate_pairs": len(book.duplicates),
        "duplicate_cents": duplicate_cents,
        "duplicate_share_bps": duplicate_cents * BPS // total,
        "late_duplicates": len(late),
        "late_duplicate_cents": sum(book.invoices[i].amount_cents for i in late),
        "late_duplicate_share_bps": (
            sum(book.invoices[i].amount_cents for i in late) * BPS // duplicate_cents
            if duplicate_cents
            else 0
        ),
        "invoices_per_day_x100": len(book.invoices) * 100 // 180,
        "duplicates_per_day_x100": len(book.duplicates) * 100 // 180,
        "recurring_invoices": len(recurring),
        "recurring_exact_pairs_30d": exact_recurring_pairs,
        "shared_banks": len(multi_payee_banks(book)),
    }


def _policy_rows(book: Book, scored, threshold: int, per_day: int | None, order: str) -> list[dict]:
    rows = []
    for rule in RULES:
        flags = flags_for(book, rule, scored, threshold)
        ev = evaluate(book, flags, per_day, "value" if rule == "composite" else order)
        row: dict = {"policy": rule if rule != "composite" else f"composite@{threshold / 100:.2f}"}
        row.update(ev.to_dict())
        row["recall_bps"] = ev.caught_cents * BPS // book.duplicate_cents if book.duplicate_cents else 0
        rows.append(row)
    return rows


def _recurring_floor(book: Book, flags: dict[int, Flag]) -> dict:
    flagged = [book.invoices[i] for i in flags]
    recurring_flagged = [inv for inv in flagged if inv.style == "recurring"]
    return {
        "queue_size": len(flagged),
        "recurring_in_queue": len(recurring_flagged),
        "recurring_share_bps": len(recurring_flagged) * BPS // len(flagged) if flagged else 0,
        "recurring_cents_in_queue": sum(inv.amount_cents for inv in recurring_flagged),
        "duplicates_in_queue": sum(1 for i in flags if i in book.duplicates),
    }


def run(seed: int = 20261130, duplicate_rate_bps: int = 150) -> dict:
    book = generate_book(seed=seed, duplicate_rate_bps=duplicate_rate_bps)
    scored = score_pairs(book)
    stats = _book_stats(book)
    class_totals = book.class_totals()

    full = _policy_rows(book, scored, HEADLINE_THRESHOLD, None, "amount")
    budget = _policy_rows(book, scored, HEADLINE_THRESHOLD, REVIEW_PER_DAY, "amount")

    sweep = []
    for threshold in THRESHOLDS:
        flags = flags_for(book, "composite", scored, threshold)
        full_ev = evaluate(book, flags)
        budget_ev = evaluate(book, flags, REVIEW_PER_DAY, "value")
        sweep.append(
            {
                "threshold_bps": threshold,
                "flagged": full_ev.flagged,
                "reviewed": budget_ev.reviewed,
                "hits_full": full_ev.hits,
                "precision_full_bps": full_ev.hits * BPS // full_ev.flagged if full_ev.flagged else 0,
                "precision_budget_bps": (
                    budget_ev.hits * BPS // budget_ev.reviewed if budget_ev.reviewed else 0
                ),
                "caught_full_cents": full_ev.caught_cents,
                "caught_budget_cents": budget_ev.caught_cents,
                "recall_budget_bps": (
                    budget_ev.caught_cents * BPS // book.duplicate_cents if book.duplicate_cents else 0
                ),
                "turned_away": budget_ev.turned_away,
            }
        )

    amount_flags = flags_for(book, "amount_30d", scored)
    composite_flags = flags_for(book, "composite", scored, HEADLINE_THRESHOLD)
    order_test = {}
    for name, flags in (("amount_30d", amount_flags), ("composite", composite_flags)):
        default_order = "value" if name == "composite" else "amount"
        chosen = evaluate(book, flags, REVIEW_PER_DAY, default_order)
        arrival = evaluate(book, flags, REVIEW_PER_DAY, "arrival")
        score = evaluate(book, flags, REVIEW_PER_DAY, "score")
        order_test[name] = {
            "chosen_order_cents": chosen.caught_cents,
            "score_order_cents": score.caught_cents,
            "arrival_order_cents": arrival.caught_cents,
            "delta_vs_arrival_cents": chosen.caught_cents - arrival.caught_cents,
            "delta_vs_score_cents": chosen.caught_cents - score.caught_cents,
            "reviews": chosen.reviewed,
        }

    capacity_sweep = []
    for capacity in CAPACITIES:
        row: dict = {"per_day": capacity}
        for name, flags in (("amount_30d", amount_flags), ("composite", composite_flags)):
            order = "value" if name == "composite" else "amount"
            ev = evaluate(book, flags, capacity, order)
            row[name] = {
                "reviewed": ev.reviewed,
                "caught_cents": ev.caught_cents,
                "recall_bps": ev.caught_cents * BPS // book.duplicate_cents
                if book.duplicate_cents
                else 0,
                "precision_bps": ev.hits * BPS // ev.reviewed if ev.reviewed else 0,
                "turned_away": ev.turned_away,
                "binding_days": ev.binding_days,
            }
        capacity_sweep.append(row)

    stress = []
    for rate in (75, 300):
        other = generate_book(seed=seed + rate, duplicate_rate_bps=rate)
        other_scored = score_pairs(other)
        row = {"duplicate_rate_bps": rate, "book": _book_stats(other), "policies": []}
        for rule in ("number_only", "amount_30d", "bank_amount_30d", "composite"):
            flags = flags_for(other, rule, other_scored, HEADLINE_THRESHOLD)
            ev = evaluate(other, flags)
            row["policies"].append(
                {
                    "policy": rule,
                    "flagged": ev.flagged,
                    "caught_cents": ev.caught_cents,
                    "recall_bps": ev.caught_cents * BPS // other.duplicate_cents
                    if other.duplicate_cents
                    else 0,
                    "precision_bps": ev.hits * BPS // ev.flagged if ev.flagged else 0,
                }
            )
        stress.append(row)

    number_full = full[0]
    checks = [
        {
            "name": "class_partition_sums",
            "ok": sum(class_totals.values()) == book.duplicate_cents,
            "detail": "duplicate value by class sums to the injected total",
        },
        {
            "name": "number_rule_is_blind_to_rekeyed",
            "ok": number_full["class_pairs_caught"].get("rekeyed_number", 0) == 0,
            "detail": "a new invoice number cannot match the number key",
        },
        {
            "name": "number_rule_is_blind_to_fraudster_supplier",
            "ok": number_full["class_pairs_caught"].get("cross_supplier", 0) == 0,
            "detail": "a different supplier record cannot match the supplier key",
        },
        {
            "name": "review_budget_binds",
            "ok": budget[1]["binding_days"] > 0 and budget[1]["turned_away"] > 0,
            "detail": f"the amount rule queues more than {REVIEW_PER_DAY} candidates on some days",
        },
        {
            "name": "budget_costs_recall",
            "ok": budget[4]["caught_cents"] < full[4]["caught_cents"],
            "detail": f"the composite catches less at {REVIEW_PER_DAY} reviews a day than with unlimited time",
        },
    ]

    return {
        "seed": seed,
        "horizon_days": 180,
        "duplicate_rate_bps": duplicate_rate_bps,
        "review_per_day": REVIEW_PER_DAY,
        "seconds_per_review": SECONDS_PER_REVIEW,
        "headline_threshold_bps": HEADLINE_THRESHOLD,
        "book": stats,
        "classes": [
            {
                "class": name,
                "pairs": sum(1 for _dup, klass in book.duplicates.values() if klass == name),
                "cents": class_totals[name],
                "share_bps": class_totals[name] * BPS // book.duplicate_cents
                if book.duplicate_cents
                else 0,
            }
            for name in DUPLICATE_CLASSES
        ],
        "full_queue": full,
        "budget_queue": budget,
        "sweep": sweep,
        "capacity_sweep": capacity_sweep,
        "order_test": order_test,
        "recurring_floor": _recurring_floor(book, amount_flags),
        "stress": stress,
        "checks": checks,
    }
