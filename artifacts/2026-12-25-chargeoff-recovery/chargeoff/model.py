"""The recovery model: hazard, sale price, discount, and the Bellman table.

An account at age a (months since charge-off) can be sold at the price a debt
buyer pays for that age, or worked for one more month by an agency or in house.
Working it pays a commission or a monthly contact cost and may produce a
settlement; the settlement fraction is drawn per account but unobservable, so
the table plans on the book mean. The limitation period is a hard cliff: after
it, no suit is possible, no buyer pays anything, and only voluntary payments
remain.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

INHOUSE = "inhouse"
STANDARD = "standard"
PREMIUM = "premium"
SELL = "sell"
NONE = "none"
WORK = (INHOUSE, STANDARD, PREMIUM)
ACTIONS = (NONE, SELL, INHOUSE, STANDARD, PREMIUM)
CODES = {action: i for i, action in enumerate(ACTIONS)}

# Monthly settlement hazard at age 0 for a band 3 account.
BASE = {INHOUSE: 0.0045, STANDARD: 0.0085, PREMIUM: 0.0115}
FEE = {INHOUSE: 0.0, STANDARD: 0.26, PREMIUM: 0.34}
MONTHLY_COST_CENTS = {INHOUSE: 125}
TAU = 18.0
VOL_BASE = 0.0005
SALE_PRICE_0 = 0.040
SALE_TAU = 40.0
MEAN_SETTLE = 0.55
DISCOUNT_RATE = 0.08


def decay(age: int, tau: float = TAU) -> float:
    return math.exp(-age / tau)


def hazard(age: int, treatment: str, mult: float, tau: float = TAU) -> float:
    return BASE[treatment] * mult * decay(age, tau)


def voluntary_hazard(age: int, mult: float, tau: float = TAU) -> float:
    return VOL_BASE * mult * decay(age, tau)


def sale_price(
    age: int,
    months_to_sol: int,
    price0: float = SALE_PRICE_0,
    tau: float = SALE_TAU,
) -> float:
    if age >= months_to_sol:
        return 0.0
    return price0 * math.exp(-age / tau)


def discount(age: int, rate: float = DISCOUNT_RATE) -> float:
    return (1.0 + rate) ** (-age / 12.0)


@dataclass(frozen=True)
class Plan:
    """Decision per month of age, and the value at charge-off as a share of face."""

    actions: bytes
    value0: float
    crossover: int | None


def plan_account(
    face_cents: int,
    mult: float,
    months_to_sol: int,
    *,
    rate: float = DISCOUNT_RATE,
    tau: float = TAU,
    sale0: float = SALE_PRICE_0,
    sale_tau: float = SALE_TAU,
    horizon: int = 120,
    mean_settle: float = MEAN_SETTLE,
) -> Plan:
    q = (1.0 + rate) ** (-1.0 / 12.0)
    last = min(months_to_sol, horizon)
    values = [0.0] * (last + 1)
    choices = [NONE] * last

    if months_to_sol <= horizon:
        tail = 0.0
        for t in range(last, horizon):
            tail += voluntary_hazard(t, mult, tau) * mean_settle * (q ** (t - last))
        values[last] = tail

    costs = {k: MONTHLY_COST_CENTS.get(k, 0) / face_cents for k in WORK}
    for age in range(last - 1, -1, -1):
        best = sale_price(age, months_to_sol, sale0, sale_tau)
        best_action = SELL
        for k in WORK:
            h = hazard(age, k, mult, tau)
            candidate = (
                h * mean_settle * (1.0 - FEE[k])
                + (1.0 - h) * q * values[age + 1]
                - costs[k]
            )
            if candidate > best:
                best, best_action = candidate, k
        values[age] = best
        choices[age] = best_action

    sell_ages = [age for age, action in enumerate(choices) if action == SELL]
    crossover = min(sell_ages) if sell_ages else None
    return Plan(
        actions=bytes(CODES[action] for action in choices),
        value0=values[0] if values else 0.0,
        crossover=crossover,
    )


def expected_value(
    face_cents: int,
    mult: float,
    months_to_sol: int,
    **kwargs,
) -> float:
    return plan_account(face_cents, mult, months_to_sol, **kwargs).value0 * face_cents
