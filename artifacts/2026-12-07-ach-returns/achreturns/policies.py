"""Policies are rules about which debits to submit, replayed on one drawn book.

A policy decides before it sees the month it is deciding about: it may use the mandate
age, the balance signal, and returns already observed, never the outcome of the debit in
front of it. The one exception is the oracle, which is labelled as such and exists only to
put a floor on the table.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .model import (
    CAMPAIGNS,
    FEE_CENTS,
    RETURN_FEE_CENTS,
    SETTLED,
    Book,
    Customer,
    bps,
)


@dataclass(frozen=True)
class Policy:
    key: str
    label: str
    note: str = ""
    block_after_r05: int | None = None
    block_mandate_years: int | None = None
    new_payer_screen: float | None = None
    amount_cap_cents: int | None = None
    retry_r01: int = 0
    retry_r05: int = 0
    campaign: str | None = None
    oracle: bool = False


POLICIES: tuple[Policy, ...] = (
    Policy("submit_all", "Submit every debit", "the default"),
    Policy("new_payer_screen", "Decline new payers with a tight balance",
           "affordability control, mandate younger than 120 days and tightness over 0.35",
           new_payer_screen=0.35),
    Policy("amount_cap", "Review debits over USD 150", "a value threshold, not a risk one",
           amount_cap_cents=15_000),
    Policy("block_3y", "Stop debiting mandates older than three years",
           "pre-emptive on the oldest cohort", block_mandate_years=3),
    Policy("block_2y", "Stop debiting mandates older than two years",
           "pre-emptive on a wider cohort", block_mandate_years=2),
    Policy("retry_r01", "Three retries on insufficient funds",
           "dilutes the denominator", retry_r01=3),
    Policy("retry_r05", "Retry the unauthorized returns too", "the wrong side", retry_r05=1),
    Policy("block_repeats", "Block after the first unauthorized return",
           "event keyed, after the fact", block_after_r05=1),
    Policy("campaign_email", "Reconfirm stale mandates by email", "cheap, low yield",
           campaign="email"),
    Policy("campaign_phone", "Reconfirm stale mandates by phone", "dear, high yield",
           campaign="phone"),
    Policy("repeats_retry", "Block repeats, then retry insufficient funds",
           "free fix plus dilution", block_after_r05=1, retry_r01=3),
    Policy("repeats_phone", "Block repeats, then reconfirm by phone",
           "both sides of the ratio", block_after_r05=1, campaign="phone"),
    Policy("oracle", "Block exactly the mandates that will fail",
           "perfect foresight, not a policy", oracle=True),
)


@dataclass
class CycleRow:
    cycle: int
    submitted: int
    settled: int
    returns: Counter
    rate_bps: int


@dataclass
class Result:
    key: str
    label: str
    note: str
    submitted: int = 0
    settled_count: int = 0
    settled_cents: int = 0
    returns: Counter = field(default_factory=Counter)
    fees_cents: int = 0
    return_fees_cents: int = 0
    campaign_cents: int = 0
    retries: int = 0
    added_r05: int = 0
    confirmed_r05: int = 0
    blocked_debits: int = 0
    blocked_r05: int = 0
    blocked_cents: int = 0
    forgone_cents: int = 0
    by_cycle: list[CycleRow] = field(default_factory=list)

    @property
    def r05(self) -> int:
        return self.returns["r05"]

    @property
    def rate_bps(self) -> int:
        return bps(self.r05, self.submitted)

    @property
    def net_cents(self) -> int:
        return self.settled_cents - self.fees_cents - self.return_fees_cents - self.campaign_cents

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "note": self.note,
            "submitted": self.submitted,
            "settled": self.settled_count,
            "settled_cents": self.settled_cents,
            "returns": {key: self.returns[key] for key in ("r01", "r02", "r05")},
            "r05": self.r05,
            "rate_bps": self.rate_bps,
            "fees_cents": self.fees_cents,
            "return_fees_cents": self.return_fees_cents,
            "campaign_cents": self.campaign_cents,
            "retries": self.retries,
            "blocked_debits": self.blocked_debits,
            "blocked_r05": self.blocked_r05,
            "blocked_cents": self.blocked_cents,
            "forgone_cents": self.forgone_cents,
            "net_cents": self.net_cents,
            "by_cycle": [
                {
                    "cycle": row.cycle,
                    "submitted": row.submitted,
                    "settled": row.settled,
                    "r05": row.returns["r05"],
                    "rate_bps": row.rate_bps,
                }
                for row in self.by_cycle
            ],
        }


def _preemptive(policy: Policy, customer: Customer, stopped: set[int]) -> bool:
    if policy.oracle and customer.ever_r05:
        return True
    if policy.block_mandate_years is not None and (
        customer.mandate_age_days > policy.block_mandate_years * 365
    ):
        return True
    if customer.cid in stopped:
        return True
    if (
        policy.new_payer_screen is not None
        and customer.new_payer
        and customer.tightness > policy.new_payer_screen
    ):
        return True
    if policy.amount_cap_cents is not None and customer.plan_cents > policy.amount_cap_cents:
        return True
    return False


def replay(book: Book, policy: Policy) -> Result:
    """Submit, block, and retry the same drawn debits under one policy."""

    people = book.by_id
    result = Result(key=policy.key, label=policy.label, note=policy.note)

    confirmed: set[int] = set()
    stopped: set[int] = set()
    if policy.campaign is not None:
        cost, share = CAMPAIGNS[policy.campaign]
        for customer in book.customers:
            if not customer.stale:
                continue
            result.campaign_cents += cost
            if customer.reconsent_score < share:
                confirmed.add(customer.cid)
            else:
                stopped.add(customer.cid)

    seen_r05: Counter = Counter()
    cycle_rows: list[CycleRow] = []

    for cycle in range(len(book.by_cycle)):
        submitted = settled = 0
        returns: Counter = Counter()

        def submit(cents: int, outcome: str) -> None:
            nonlocal submitted, settled
            submitted += 1
            result.submitted += 1
            result.fees_cents += FEE_CENTS
            if outcome == SETTLED:
                settled += 1
                result.settled_count += 1
                result.settled_cents += cents
            else:
                returns[outcome] += 1
                result.returns[outcome] += 1
                result.return_fees_cents += RETURN_FEE_CENTS

        for debit in book.by_cycle[cycle]:
            customer = people[debit.cid]
            if _preemptive(policy, customer, stopped) or (
                policy.block_after_r05 is not None
                and seen_r05[customer.cid] >= policy.block_after_r05
            ):
                result.blocked_debits += 1
                result.blocked_cents += debit.cents
                if debit.outcome == "r05":
                    result.blocked_r05 += 1
                if debit.outcome == SETTLED:
                    result.forgone_cents += debit.cents
                continue

            outcome = debit.confirmed_outcome if customer.cid in confirmed else debit.outcome
            if outcome != debit.outcome and debit.outcome == "r05":
                result.confirmed_r05 += 1
            submit(debit.cents, outcome)

            if outcome == "r05":
                seen_r05[customer.cid] += 1
                for _ in range(policy.retry_r05):
                    result.retries += 1
                    result.added_r05 += 1
                    submit(debit.cents, "r05")
            elif outcome == "r01" and policy.retry_r01:
                for attempt in range(1, policy.retry_r01 + 1):
                    result.retries += 1
                    if debit.clears_on is not None and debit.clears_on <= attempt:
                        submit(debit.cents, SETTLED)
                        break
                    submit(debit.cents, "r01")

        cycle_rows.append(
            CycleRow(
                cycle=cycle,
                submitted=submitted,
                settled=settled,
                returns=returns,
                rate_bps=bps(returns["r05"], submitted),
            )
        )

    result.by_cycle = cycle_rows
    return result


def run_all(book: Book, policies: tuple[Policy, ...] = POLICIES) -> list[Result]:
    return [replay(book, policy) for policy in policies]
