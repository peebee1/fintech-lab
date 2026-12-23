"""Posting policies and the ledger they run against.

A day posts its credits first, then its debits in the order the policy chooses.
A debit is paid while the balance stays at or above the overdraft limit. Each
debit paid while the balance sits below the buffer is charged a fee, up to the
daily cap. Items that would breach the limit are returned unpaid.

The invariant every policy has to satisfy: closing balance equals opening plus
posted credits minus posted debits minus fees. Credits posted do not depend on
the ordering, so two policies on the same book differ only in what got paid,
what bounced, and what the fees were.
"""

from __future__ import annotations

from dataclasses import dataclass

from .book import Account, Book, Item

FEE_CENTS = 3500
CAP = 3
LIMIT_CENTS = 20000
BUFFER_CENTS = 0
ORDERS = ("high_to_low", "chronological", "low_to_high")
BUCKETS = (("under_20", 0, 2000), ("20_to_100", 2000, 10000), ("100_plus", 10000, None))


@dataclass(frozen=True)
class Policy:
    name: str
    order: str = "chronological"
    buffer_cents: int = BUFFER_CENTS
    cap: int = CAP
    fee_cents: int = FEE_CENTS
    limit_cents: int = LIMIT_CENTS
    credit_apr: float = 0.0


def bucket_of(cents: int) -> str:
    for name, low, high in BUCKETS:
        if cents >= low and (high is None or cents < high):
            return name
    return "under_20"


def ordered_debits(items: list[Item], order: str) -> list[Item]:
    if order == "chronological":
        return sorted(items, key=lambda item: item.seq)
    if order == "high_to_low":
        return sorted(items, key=lambda item: (-item.cents, item.seq))
    if order == "low_to_high":
        return sorted(items, key=lambda item: (item.cents, item.seq))
    raise ValueError(f"unknown order {order}")


def prepare(book: Book) -> list[dict]:
    """Index each account by day so every policy walks the same presented items."""
    prepared = []
    for account in book.accounts:
        credits: dict[int, int] = {}
        debits: dict[int, list[Item]] = {}
        for item in account.items:
            if item.kind == "credit":
                credits[item.day] = credits.get(item.day, 0) + item.cents
            else:
                debits.setdefault(item.day, []).append(item)
        prepared.append(
            {
                "id": account.id,
                "opening": account.opening,
                "income": account.monthly_income,
                "credits": credits,
                "credit_total": sum(credits.values()),
                "debits": debits,
                "presented_debits": sum(item.cents for item in account.items if item.kind == "debit"),
            }
        )
    return prepared


def simulate_account(acct: dict, days: int, policy: Policy) -> dict:
    balance = acct["opening"]
    fees = fee_count = returned_count = returned_cents = 0
    posted_debits = posted_count = 0
    cap_days = negative_days = 0
    interest = 0.0
    closing: list[int] = []
    fee_events: list[tuple[int, int, int, str]] = []
    cache: dict[int, list[Item]] = {}

    for day in range(days):
        balance += acct["credits"].get(day, 0)
        items = acct["debits"].get(day)
        fees_today = 0
        if items:
            if day not in cache:
                cache[day] = ordered_debits(items, policy.order)
            for item in cache[day]:
                if balance - item.cents < -policy.limit_cents:
                    returned_count += 1
                    returned_cents += item.cents
                    continue
                balance -= item.cents
                posted_debits += item.cents
                posted_count += 1
                if policy.fee_cents and fees_today < policy.cap and balance < -policy.buffer_cents:
                    balance -= policy.fee_cents
                    fees += policy.fee_cents
                    fee_count += 1
                    fees_today += 1
                    fee_events.append((day, item.cents, policy.fee_cents, bucket_of(item.cents)))
        if policy.cap and fees_today >= policy.cap:
            cap_days += 1
        if balance < 0:
            negative_days += 1
            if policy.credit_apr:
                interest += (-balance) * policy.credit_apr / 365.0
        closing.append(balance)

    return {
        "id": acct["id"],
        "opening": acct["opening"],
        "income": acct["income"],
        "ending": balance,
        "fees": fees,
        "fee_count": fee_count,
        "returned_count": returned_count,
        "returned_cents": returned_cents,
        "posted_debits": posted_debits,
        "posted_count": posted_count,
        "presented_debits": acct["presented_debits"],
        "credit_total": acct["credit_total"],
        "cap_days": cap_days,
        "negative_days": negative_days,
        "interest_cents": round(interest, 6),
        "min_balance": min(closing) if closing else acct["opening"],
        "closing": closing,
        "fee_events": fee_events,
    }


def run_policy(prepared: list[dict], days: int, policy: Policy) -> dict:
    rows = [simulate_account(acct, days, policy) for acct in prepared]

    max_imbalance = 0
    identity_breaks = 0
    for acct, row in zip(prepared, rows):
        expected = acct["opening"] + acct["credit_total"] - row["posted_debits"] - row["fees"]
        gap = abs(expected - row["ending"])
        max_imbalance = max(max_imbalance, gap)
        if row["posted_debits"] + row["returned_cents"] != acct["presented_debits"]:
            identity_breaks += 1

    totals = {
        "accounts": len(rows),
        "fees_cents": sum(r["fees"] for r in rows),
        "fee_count": sum(r["fee_count"] for r in rows),
        "accounts_charged": sum(1 for r in rows if r["fee_count"]),
        "returned_count": sum(r["returned_count"] for r in rows),
        "returned_cents": sum(r["returned_cents"] for r in rows),
        "posted_debits": sum(r["posted_debits"] for r in rows),
        "posted_count": sum(r["posted_count"] for r in rows),
        "presented_debits": sum(r["presented_debits"] for r in rows),
        "credit_cents": sum(r["credit_total"] for r in rows),
        "cap_days": sum(r["cap_days"] for r in rows),
        "negative_days": sum(r["negative_days"] for r in rows),
        "interest_cents": round(sum(r["interest_cents"] for r in rows), 2),
        "opening_cents": sum(r["opening"] for r in rows),
        "ending_cents": sum(r["ending"] for r in rows),
    }
    return {
        "policy": policy,
        "totals": totals,
        "accounts": rows,
        "max_imbalance": max_imbalance,
        "identity_breaks": identity_breaks,
    }
