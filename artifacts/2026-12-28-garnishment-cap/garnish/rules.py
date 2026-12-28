"""Statutory wage garnishment limits under 15 U.S.C. 1673.

Title III of the Consumer Credit Protection Act sets two caps that do not
share a ceiling:

- Consumer debt garnishments: the lesser of 25 percent of disposable earnings
  or the amount by which disposable earnings exceed 30 times the federal
  minimum wage (15 U.S.C. 1673(a), 29 CFR 870.10). If disposable earnings are
  at or below that floor, nothing may be garnished for a consumer debt.
- Support orders: 50 percent of disposable earnings when the payer supports
  another spouse or child, 60 percent when not, plus 5 points when the order
  is 12 or more weeks in arrears (15 U.S.C. 1673(b)(2)). The minimum wage
  floor does not apply to support orders (DOL Field Operations Handbook 16).

Each cap is an aggregate for its category. Competing consumer debt orders
share one 25 percent headroom; competing support orders share one tier cap.

Disposable earnings are what remains after deductions required by law: the
employee's share of Social Security and Medicare and income tax withheld.
Voluntary deductions such as a 401(k) deferral or a health premium are not
subtracted (DOL Fact Sheet 30), which is what separates disposable earnings
from take-home pay.
"""

from __future__ import annotations

from dataclasses import dataclass

MIN_WAGE_CENTS = 725
FLOOR_MULTIPLE = 30
CREDITOR_CAP_BP = 2500
FICA_BP = 765
STANDARD_DEDUCTION_CENTS = 1_500_000

# 2025 single filer brackets on annual taxable income, in cents.
FIT_BRACKETS = (
    (1_192_500, 1000),
    (4_847_500, 1200),
    (10_335_000, 2200),
    (19_730_000, 2400),
    (25_052_500, 3200),
    (62_635_000, 3500),
    (None, 3700),
)

# (supports another spouse or child, order is 12 or more weeks in arrears)
SUPPORT_CAP_BP = {
    (True, False): 5000,
    (True, True): 5500,
    (False, False): 6000,
    (False, True): 6500,
}


def floor_cents(min_wage_cents: int = MIN_WAGE_CENTS) -> int:
    """Thirty times the minimum hourly wage, weekly."""
    return FLOOR_MULTIPLE * min_wage_cents


def support_cap_bp(supports_other: bool, arrears: bool) -> int:
    return SUPPORT_CAP_BP[(bool(supports_other), bool(arrears))]


def annual_income_tax_cents(taxable_annual_cents: int) -> int:
    tax = 0
    lower = 0
    for upper, rate_bp in FIT_BRACKETS:
        if taxable_annual_cents <= lower:
            break
        top = taxable_annual_cents if upper is None else min(upper, taxable_annual_cents)
        tax += (top - lower) * rate_bp // 10000
        if upper is None:
            break
        lower = upper
    return tax


def annual_income_tax_for_weekly(taxable_weekly_cents: int) -> int:
    taxable_annual = max(0, taxable_weekly_cents * 52 - STANDARD_DEDUCTION_CENTS)
    return annual_income_tax_cents(taxable_annual) // 52


def payroll(gross_cents: int, pretax_401k_cents: int = 0, health_cents: int = 0) -> dict:
    """One weekly paycheck. Pre-tax deferrals reduce income tax, not FICA."""
    fica = gross_cents * FICA_BP // 10000
    fit = annual_income_tax_for_weekly(max(0, gross_cents - pretax_401k_cents - health_cents))
    disposable = gross_cents - fica - fit
    net = disposable - pretax_401k_cents - health_cents
    return {
        "fica_cents": fica,
        "fit_cents": fit,
        "disposable_cents": disposable,
        "net_cents": net,
    }


def creditor_headroom(disposable_cents: int, floor: int | None = None) -> int:
    """Lesser of 25 percent of disposable earnings and the excess above the floor."""
    floor = floor_cents() if floor is None else floor
    cap = disposable_cents * CREDITOR_CAP_BP // 10000
    excess = max(0, disposable_cents - floor)
    return max(0, min(cap, excess))


@dataclass(frozen=True)
class Policy:
    """One withholding implementation. A policy changes only the arithmetic."""

    name: str
    label: str
    base: str = "disposable"       # gross | disposable | net
    cap_bps: int = CREDITOR_CAP_BP
    use_floor: bool = True
    support_separate: bool = True  # support orders get their own tier caps
    aggregate: str = "creditor"    # all | creditor | per_order

    def __post_init__(self) -> None:
        if self.base not in ("gross", "disposable", "net"):
            raise ValueError(f"unknown base {self.base!r}")
        if self.use_floor and self.base != "disposable":
            raise ValueError("the 30x floor is defined on disposable earnings")
        if self.aggregate not in ("all", "creditor", "per_order"):
            raise ValueError(f"unknown aggregate {self.aggregate!r}")


def _base(policy: Policy, check: dict) -> int:
    return {
        "gross": check["gross_cents"],
        "disposable": check["disposable_cents"],
        "net": check["net_cents"],
    }[policy.base]


def _allocate(items: list[dict], pot: int) -> dict[int, int]:
    """Split a pot across orders in service order, never above an order's request."""
    out: dict[int, int] = {}
    left = max(0, pot)
    for item in items:
        take = min(item["requested"], left)
        out[item["seq"]] = take
        left -= take
    return out


def apply_policy(
    policy: Policy,
    check: dict,
    active: list[dict],
    floor: int,
) -> dict[int, int]:
    """Return withheld cents per order seq for one paycheck.

    active items carry seq, kind, requested, supports_other, arrears and the
    check carries gross_cents, disposable_cents and net_cents.
    """
    if not active:
        return {}
    ordered = sorted(active, key=lambda item: item["seq"])
    withheld: dict[int, int] = {}

    if policy.support_separate:
        supports = [a for a in ordered if a["kind"] == "support"]
        creditors = [a for a in ordered if a["kind"] == "creditor"]
        if supports:
            tier = support_cap_bp(supports[0]["supports_other"], supports[0]["arrears"])
            support_pot = min(
                sum(a["requested"] for a in supports),
                check["disposable_cents"] * tier // 10000,
            )
            withheld.update(_allocate(supports, support_pot))
        if creditors:
            base_value = _base(policy, check)
            cap = base_value * policy.cap_bps // 10000
            if policy.use_floor:
                cap = min(cap, max(0, check["disposable_cents"] - floor))
            if policy.aggregate == "creditor":
                withheld.update(
                    _allocate(creditors, min(sum(a["requested"] for a in creditors), cap))
                )
            else:
                for a in creditors:
                    withheld[a["seq"]] = min(a["requested"], cap)
        return withheld

    base_value = _base(policy, check)
    cap = base_value * policy.cap_bps // 10000
    if policy.use_floor:
        cap = min(cap, max(0, check["disposable_cents"] - floor))
    pot = min(sum(a["requested"] for a in ordered), cap)
    withheld.update(_allocate(ordered, pot))
    return withheld
