"""Draw the book: payers, mandates, and one outcome per monthly debit.

The draws are in a fixed order and the outcome of every debit is decided before any
policy runs. A policy can therefore hide a debit, never change one, which is what makes
"the same debit under every policy" true by construction rather than by claim.
"""

from __future__ import annotations

import random
from dataclasses import replace

from .model import (
    CYCLES,
    CUSTOMERS,
    SEED,
    SETTLED,
    Book,
    Customer,
    Debit,
)

# Population shares. A struggling originator, not a good one: the rate this book carries
# is over the ceiling before any policy touches it, which is the point of the exercise.
SEGMENT_GROWTH = 0.22          # acquired through a partner, revokes more and is tighter
NEVER_AUTHORIZED = 0.003       # no signed mandate on file, every debit is unauthorized
REVOKE_FLOW = 0.012            # revokes during the horizon and keeps getting debited
STALE_AGE_DAYS = 730            # a mandate older than two years may be stale
STALE_SHARE = 0.30              # of those, the share never reconfirmed
STALE_R05 = 0.055              # per debit, for a stale mandate
CLOSED_SHARE = 0.004           # account closes mid horizon
TIGHT_SCALE = 0.10             # r01 probability at tightness 1.0

PLAN_LOG_MEAN = 8.41           # ln(4500 cents): a USD 45 median subscription
PLAN_LOG_SIGMA = 0.55
PLAN_MIN = 900
PLAN_MAX = 90_000


def _plan(rng: random.Random) -> int:
    raw = int(round(rng.lognormvariate(PLAN_LOG_MEAN, PLAN_LOG_SIGMA)))
    return max(PLAN_MIN, min(PLAN_MAX, raw))


def _draw_customer(rng: random.Random, cid: int) -> Customer:
    growth = rng.random() < SEGMENT_GROWTH
    plan = _plan(rng)
    tightness = rng.random() * (1.25 if growth else 1.0)
    tightness = min(1.0, tightness)
    mandate_age = 5 + min(3_595, int(rng.expovariate(1 / 600)))
    stale = mandate_age > STALE_AGE_DAYS and rng.random() < (STALE_SHARE * (1.2 if growth else 1.0))
    never = rng.random() < (NEVER_AUTHORIZED * (1.5 if growth else 1.0))
    revokes = rng.random() < (REVOKE_FLOW * (1.8 if growth else 1.0))
    revoke_cycle = None
    if revokes:
        # Revocation arrives after the first debit, so the first cycle is clean.
        revoke_cycle = rng.randint(1, CYCLES - 1)
    responds = rng.random()
    closes = rng.random() < CLOSED_SHARE
    closed_cycle = rng.randint(2, CYCLES - 1) if closes else None
    return Customer(
        cid=cid,
        segment="growth" if growth else "core",
        plan_cents=plan,
        mandate_age_days=mandate_age,
        stale=stale,
        never_authorized=never,
        revoke_cycle=revoke_cycle,
        tightness=tightness,
        closed_cycle=closed_cycle,
        reconsent_score=responds,
    )


def _draw_debit(rng: random.Random, customer: Customer, cycle: int) -> Debit:
    u_auth = rng.random()
    u_funds = rng.random()
    u_retry = rng.random()

    funds_outcome = "r01" if u_funds < TIGHT_SCALE * customer.tightness else SETTLED
    if customer.closed_cycle is not None and cycle >= customer.closed_cycle:
        outcome = "r02"
        confirmed = "r02"
    elif customer.never_authorized:
        outcome = "r05"
        confirmed = "r05"
    elif customer.revoke_cycle is not None and cycle >= customer.revoke_cycle:
        outcome = "r05"
        confirmed = "r05"
    elif customer.stale and u_auth < STALE_R05:
        # A reconfirmed mandate only removes the staleness branch, nothing else.
        outcome = "r05"
        confirmed = funds_outcome
    else:
        outcome = funds_outcome
        confirmed = funds_outcome

    clears_on = None
    if "r01" in (outcome, confirmed):
        if u_retry < 0.30:
            clears_on = 1
        elif u_retry < 0.52:
            clears_on = 2
        elif u_retry < 0.62:
            clears_on = 3

    return Debit(cid=customer.cid, cycle=cycle, cents=customer.plan_cents,
                 outcome=outcome, clears_on=clears_on, confirmed_outcome=confirmed)


def build_book(seed: int = SEED, customers: int = CUSTOMERS) -> Book:
    rng = random.Random(seed)
    people = [_draw_customer(rng, cid) for cid in range(customers)]

    debits: list[Debit] = []
    for cycle in range(CYCLES):
        for person in people:
            debits.append(_draw_debit(rng, person, cycle))

    ever = {d.cid for d in debits if d.unauthorized}
    people = [replace(p, ever_r05=p.cid in ever) for p in people]
    by_cycle = tuple(
        tuple(d for d in debits if d.cycle == cycle) for cycle in range(CYCLES)
    )
    return Book(seed=seed, customers=tuple(people), debits=tuple(debits), by_cycle=by_cycle)
