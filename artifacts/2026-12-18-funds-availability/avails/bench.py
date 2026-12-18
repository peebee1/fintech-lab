"""Run policies over the book, measure compliance and return loss, render.

Money is integer cents; cents-days is cents held for one business day.
"""

from __future__ import annotations

from .book import ACCOUNTS, DAYS, DEPOSITS, SEED, START, Book, book_stats, build_book
from .calendar import CUTOFF_MINUTE
from .policies import POLICY_NAMES, POLICY_TEXT, Plan, base_requirements, build_plan
from .rules import (
    EXTENSION_LOCAL, EXTENSION_NONLOCAL, FIRST_DAY_CENTS, LARGE_DEPOSIT_CENTS,
    NEW_ACCOUNT_DAYS, NEW_ACCOUNT_EXCESS_DAY,
)

RULE_SOURCE = (
    "12 CFR Part 229 Subpart B (Regulation CC), eCFR current as retrieved 2026-12-18; "
    "dollar amounts effective 2025-07-01 under 12 CFR 229.11(c)"
)


def money(cents: int) -> str:
    return f"{'-' if cents < 0 else ''}${abs(cents) // 100:,}.{abs(cents) % 100:02d}"


def dollars_days(cents_days: int) -> str:
    return f"{'-' if cents_days < 0 else ''}{abs(cents_days) // 100:,}.{abs(cents_days) % 100:02d}"


def _shortfall(req, rel) -> tuple[int, int]:
    """Peak shortfall and shortfall cents-days when required funds are unreleased."""
    req_by, rel_by = dict(req), dict(rel)
    last = max([0] + list(req_by) + list(rel_by))
    required = released = peak = short_days = 0
    for day in range(1, last + 1):
        required += req_by.get(day, 0)
        released += rel_by.get(day, 0)
        short = required - released
        if short > 0:
            short_days += short
            peak = max(peak, short)
    return peak, short_days


def measure(plan: Plan, book: Book, stats: dict, base_cents_days: int) -> dict:
    held = breach_deposits = breach_amount = late = loss = 0
    for deposit in book.deposits:
        rel = plan.releases[deposit.id]
        held += sum(day * amount for day, amount in rel)
        peak, short = _shortfall(plan.required[deposit.id], rel)
        if peak > 0:
            breach_deposits += 1
            breach_amount += peak
            late += short
        if deposit.returns:
            loss += sum(
                amount for day, amount in rel
                if max(deposit.intent_day, day) < deposit.return_day
            )
    check_deposits, check_cents = stats["check_deposits"], stats["check_cents"]
    returned_cents = stats["returned_cents"]
    return {
        "name": plan.name, "title": POLICY_TEXT[plan.name][0],
        "description": POLICY_TEXT[plan.name][1],
        "held_cents_days": held,
        "excess_over_base_cents_days": held - base_cents_days,
        "breach_deposits": breach_deposits,
        "breach_pct_of_check_deposits": (
            round(breach_deposits / check_deposits * 100, 2) if check_deposits else 0.0
        ),
        "breach_amount_cents": breach_amount,
        "late_cents_days": late,
        "return_loss_cents": loss,
        "returned_checks": stats["returned_checks"],
        "returned_cents": returned_cents,
        "return_loss_pct_of_returned": (
            round(loss / returned_cents * 100, 2) if returned_cents else 0.0
        ),
        "return_loss_bps_of_check_volume": (
            round(loss / check_cents * 10_000, 2) if check_cents else 0.0
        ),
        "notices": len(plan.notices),
        "notices_delayed_cents": sum(n["amount_delayed_cents"] for n in plan.notices),
        "notice_violations": plan.notice_violations,
        "large_deposit_groups": plan.large_deposit_groups,
        "overdraft_groups": plan.overdraft_groups,
    }


def _derived(rows: dict[str, dict], stats: dict) -> dict:
    floor, blanket = rows["legal_floor"], rows["blanket_five"]
    maxed, screened, oracle = (
        rows["exceptions_max"], rows["exceptions_screened"], rows["exceptions_oracle"]
    )
    saving = {k: floor["return_loss_cents"] - rows[k]["return_loss_cents"]
              for k in ("blanket_five", "exceptions_max", "exceptions_screened", "exceptions_oracle")}
    extra = {k: rows[k]["excess_over_base_cents_days"] - floor["excess_over_base_cents_days"]
             for k in ("blanket_five", "exceptions_max", "exceptions_screened", "exceptions_oracle")}
    max_saving, max_extra = saving["exceptions_max"], extra["exceptions_max"]
    oracle_saving = saving["exceptions_oracle"]
    screened_extra = extra["exceptions_screened"]

    def pct(a: int, b: int) -> float:
        return round(a / b * 100, 2) if b else 0.0

    return {
        "blanket_breach_pct_of_check_deposits": blanket["breach_pct_of_check_deposits"],
        "blanket_breach_amount_pct_of_check_value": pct(
            blanket["breach_amount_cents"], stats["check_cents"]
        ),
        "blanket_extra_excess_cents_days": extra["blanket_five"],
        "blanket_loss_saving_vs_floor_cents": saving["blanket_five"],
        "max_loss_saving_vs_floor_cents": max_saving,
        "max_extra_excess_cents_days": max_extra,
        "screened_loss_saving_vs_floor_cents": saving["exceptions_screened"],
        "screened_extra_excess_cents_days": screened_extra,
        "oracle_loss_saving_vs_floor_cents": oracle_saving,
        "oracle_extra_excess_cents_days": extra["exceptions_oracle"],
        "screened_share_of_max_saving_pct": pct(saving["exceptions_screened"], max_saving),
        "screened_share_of_oracle_saving_pct": pct(saving["exceptions_screened"], oracle_saving),
        "screened_excess_share_of_max_pct": pct(screened_extra, max_extra),
        "oracle_excess_share_of_max_pct": pct(extra["exceptions_oracle"], max_extra),
        "max_saving_per_extra_dollar_day_cents": (
            round(max_saving / (max_extra / 100), 4) if max_extra else 0.0
        ),
        "screened_saving_per_extra_dollar_day_cents": (
            round(saving["exceptions_screened"] / (screened_extra / 100), 4) if screened_extra else 0.0
        ),
        "next_day_all_loss_increase_vs_floor_cents": (
            rows["next_day_all"]["return_loss_cents"] - floor["return_loss_cents"]
        ),
        "next_day_all_released_early_cents_days": (
            floor["held_cents_days"] - rows["next_day_all"]["held_cents_days"]
        ),
    }


def run_bench(
    seed: int = SEED, *, n_accounts: int = ACCOUNTS, n_deposits: int = DEPOSITS, days: int = DAYS
) -> dict:
    book = build_book(seed, n_accounts=n_accounts, n_deposits=n_deposits, days=days)
    stats = book_stats(book)
    base = base_requirements(book)
    base_cents_days = sum(day * amount for tranches in base.values() for day, amount in tranches)
    rows = {name: measure(build_plan(book, base, name), book, stats, base_cents_days)
            for name in POLICY_NAMES}
    return {
        "meta": {
            "seed": seed, "start": START.isoformat(), "banking_days": days,
            "accounts": n_accounts, "deposits": n_deposits, "cutoff_minute": CUTOFF_MINUTE,
            "first_day_cents": FIRST_DAY_CENTS, "large_deposit_cents": LARGE_DEPOSIT_CENTS,
            "new_account_days": NEW_ACCOUNT_DAYS, "new_account_excess_day": NEW_ACCOUNT_EXCESS_DAY,
            "extension_local": EXTENSION_LOCAL, "extension_nonlocal": EXTENSION_NONLOCAL,
            "rule_source": RULE_SOURCE,
        },
        "book": {**stats, "base_required_cents_days": base_cents_days},
        "policies": [rows[name] for name in POLICY_NAMES],
        "derived": _derived(rows, stats),
    }


def render_markdown(summary: dict) -> str:
    meta, book, derived = summary["meta"], summary["book"], summary["derived"]
    rows = {row["name"]: row for row in summary["policies"]}
    blanket, maxed = rows["blanket_five"], rows["exceptions_max"]
    screened, oracle = rows["exceptions_screened"], rows["exceptions_oracle"]
    lines = [
        "# Funds availability: the legal floor and the hold that breaks it",
        "",
        f"Synthetic book of {book['deposits']:,} branch deposits, {money(book['deposit_cents'])}, "
        f"over {book['banking_days']} business days ({book['first_banking_day']} to "
        f"{book['last_banking_day']}). Rule: {meta['rule_source']}. "
        f"Cutoff: {meta['cutoff_minute'] // 60:02d}:{meta['cutoff_minute'] % 60:02d} local.",
        "",
        "## Book",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| Accounts | {book['accounts']:,} |",
        f"| Deposits | {book['deposits']:,} |",
        f"| Deposit value | {money(book['deposit_cents'])} |",
        f"| Check deposits | {book['check_deposits']:,} ({money(book['check_cents'])}) |",
        f"| Returned checks | {book['returned_checks']:,} ({money(book['returned_cents'])}) |",
        f"| Customer-days with checks | {book['check_groups']:,} |",
        f"| Customer-days over $6,725 | {book['groups_over_6725']:,} |",
        f"| New-account customer-days | {book['new_account_groups']:,} |",
        "",
        "## Compliance and economics",
        "",
        "| Policy | Breach deposits | Breach % of checks | Breach $ | Late $ days | "
        "Excess over legal $ days | Return loss | Loss % of returned | Notices |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name in POLICY_NAMES:
        row = rows[name]
        lines.append(
            f"| {row['title']} | {row['breach_deposits']:,} | "
            f"{row['breach_pct_of_check_deposits']:.2f} | {money(row['breach_amount_cents'])} | "
            f"{dollars_days(row['late_cents_days'])} | "
            f"{dollars_days(row['excess_over_base_cents_days'])} | "
            f"{money(row['return_loss_cents'])} | "
            f"{row['return_loss_pct_of_returned']:.2f} | {row['notices']:,} |"
        )
    lines += [
        "",
        "Legal float required by the schedule: "
        f"{dollars_days(book['base_required_cents_days'])} of dollars-days.",
        "",
        "## Findings",
        "",
        f"- The blanket five day hold breaches the deadline on {blanket['breach_deposits']:,} "
        f"check deposits, {blanket['breach_pct_of_check_deposits']:.2f} percent of check deposits "
        f"and {money(blanket['breach_amount_cents'])}, "
        f"{derived['blanket_breach_amount_pct_of_check_value']:.2f} percent of check value. "
        f"It holds {dollars_days(blanket['excess_over_base_cents_days'])} dollars-days "
        "more than the legal floor.",
        f"- The blanket hold saves {money(derived['blanket_loss_saving_vs_floor_cents'])} of "
        f"return loss against the legal floor ({money(rows['legal_floor']['return_loss_cents'])} "
        f"to {money(blanket['return_loss_cents'])}).",
        f"- Every exception to the maximum saves {money(derived['max_loss_saving_vs_floor_cents'])} "
        f"of return loss for {dollars_days(derived['max_extra_excess_cents_days'])} extra "
        f"dollars-days and {maxed['notices']:,} notices.",
        f"- The observable screen saves {money(derived['screened_loss_saving_vs_floor_cents'])}, "
        f"{derived['screened_share_of_max_saving_pct']:.2f} percent of the maximum-exception "
        f"saving, for {dollars_days(derived['screened_extra_excess_cents_days'])} extra "
        f"dollars-days, {derived['screened_excess_share_of_max_pct']:.2f} percent of the "
        "maximum policy's float.",
        f"- The return-aware ceiling saves {money(derived['oracle_loss_saving_vs_floor_cents'])}; "
        f"the screen captures {derived['screened_share_of_oracle_saving_pct']:.2f} percent of it, "
        f"and the ceiling would spend {derived['oracle_excess_share_of_max_pct']:.2f} percent "
        "of the maximum policy's extra dollars-days.",
        f"- The day table without the $275 rule breaches "
        f"{rows['schedule_days_only']['breach_deposits']:,} deposits for "
        f"{money(rows['schedule_days_only']['breach_amount_cents'])}: the first $275 "
        "next-day tranche is the hidden rule.",
        f"- Releasing everything next day adds "
        f"{money(derived['next_day_all_loss_increase_vs_floor_cents'])} of return loss and "
        f"releases {dollars_days(derived['next_day_all_released_early_cents_days'])} dollars-days "
        "earlier than the law requires.",
        "",
    ]
    return "\n".join(lines)
