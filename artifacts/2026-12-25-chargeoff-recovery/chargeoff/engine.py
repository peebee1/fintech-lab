"""Replay one policy on the book. The same draws drive every policy."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .book import HORIZON_MONTHS
from .model import (
    ACTIONS,
    BASE,
    DISCOUNT_RATE,
    FEE,
    INHOUSE,
    MONTHLY_COST_CENTS,
    NONE,
    SELL,
    TAU,
    hazard,
    sale_price,
    voluntary_hazard,
)

SCALE = 65536.0


@dataclass
class Outcome:
    policy: str
    net_npv_cents: float
    net_cash_cents: float
    gross_collected_cents: float
    commission_cents: float
    cost_cents: float
    sale_proceeds_cents: float
    resolved: int
    sold: int
    sold_at_chargeoff: int
    open_at_horizon: int
    reached_sol_open: int
    worked_account_months: int

    def as_dict(self) -> dict:
        row = asdict(self)
        for key in (
            "net_npv_cents",
            "net_cash_cents",
            "gross_collected_cents",
            "commission_cents",
            "cost_cents",
            "sale_proceeds_cents",
        ):
            row[key] = round(row[key], 2)
        return row


def run_policy(
    accounts,
    decide,
    name: str = "policy",
    *,
    rate: float = DISCOUNT_RATE,
    tau: float = TAU,
    horizon: int = HORIZON_MONTHS,
) -> Outcome:
    q = (1.0 + rate) ** (-1.0 / 12.0)
    net = gross = commission = cost = sales = 0.0
    resolved = sold = sold_at_zero = 0
    open_at_horizon = reached_sol_open = worked = 0

    for acc in accounts:
        us = memoryview(acc.draws).cast("H")
        state = "open"
        age = 0
        counted_sol = False
        while age < horizon and state == "open":
            d = q ** age
            if not counted_sol and age >= acc.months_to_sol:
                reached_sol_open += 1
                counted_sol = True
            if age >= acc.months_to_sol:
                h = voluntary_hazard(age, acc.latent_mult, tau)
                if us[age] < h * SCALE:
                    amount = acc.face_cents * acc.settle_pct
                    net += d * amount
                    gross += amount
                    resolved += 1
                    state = "resolved"
                age += 1
                continue

            action = decide(acc, age)
            if action == SELL:
                proceeds = sale_price(age, acc.months_to_sol) * acc.face_cents
                net += d * proceeds
                sales += proceeds
                sold += 1
                if age == 0:
                    sold_at_zero += 1
                state = "sold"
                break
            if action in BASE:
                h = hazard(age, action, acc.latent_mult, tau)
                worked += 1
                if us[age] < h * SCALE:
                    amount = acc.face_cents * acc.settle_pct
                    fee = FEE[action]
                    net += d * amount * (1.0 - fee)
                    gross += amount
                    commission += amount * fee
                    resolved += 1
                    state = "resolved"
                elif action == INHOUSE:
                    c = MONTHLY_COST_CENTS[INHOUSE]
                    net -= d * c
                    cost += c
            elif action == NONE:
                h = voluntary_hazard(age, acc.latent_mult, tau)
                if us[age] < h * SCALE:
                    amount = acc.face_cents * acc.settle_pct
                    net += d * amount
                    gross += amount
                    resolved += 1
                    state = "resolved"
            age += 1
        if state == "open":
            open_at_horizon += 1

    return Outcome(
        policy=name,
        net_npv_cents=net,
        net_cash_cents=gross - commission - cost + sales,
        gross_collected_cents=gross,
        commission_cents=commission,
        cost_cents=cost,
        sale_proceeds_cents=sales,
        resolved=resolved,
        sold=sold,
        sold_at_chargeoff=sold_at_zero,
        open_at_horizon=open_at_horizon,
        reached_sol_open=reached_sol_open,
        worked_account_months=worked,
    )


def fixed(action: str):
    def decide(acc, age):
        return action

    return decide


def switched(first: str, months: int, then: str):
    def decide(acc, age):
        return first if age < months else then

    return decide


def from_plans(plans: dict[int, bytes]):
    """Turn per-account action byte strings into a decide callable."""

    def decide(acc, age):
        plan = plans.get(acc.id)
        if plan is None or age >= len(plan):
            return NONE
        return ACTIONS[plan[age]]

    return decide
