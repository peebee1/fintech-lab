"""Run the recovery ladder, the selling clock, and the sweeps on one book."""

from __future__ import annotations

from .book import BAND_MULT, HORIZON_MONTHS, SEED, build_book
from .engine import fixed, from_plans, run_policy, switched
from .model import (
    ACTIONS,
    BASE,
    DISCOUNT_RATE,
    FEE,
    INHOUSE,
    MEAN_SETTLE,
    MONTHLY_COST_CENTS,
    NONE,
    PREMIUM,
    SALE_PRICE_0,
    SALE_TAU,
    SELL,
    STANDARD,
    TAU,
    VOL_BASE,
    plan_account,
)

SHARE = 100.0  # percent of face
ROBUSTNESS_SEEDS = (20261226, 20261227, 20261228)
SWEEP_PRICES = (0.03, 0.04, 0.05, 0.06, 0.08)
SWEEP_TAUS = (12.0, 18.0, 24.0)
SWEEP_RATES = (0.0, 0.08, 0.15)
CRITICAL_SOL = 54  # modal 5-year term at charge-off


def _plans_for(accounts, **kwargs):
    plans = {}
    expected = 0.0
    sold_at_chargeoff = 0
    for acc in accounts:
        plan = plan_account(acc.face_cents, BAND_MULT[acc.band - 1], acc.months_to_sol, **kwargs)
        plans[acc.id] = plan.actions
        expected += plan.value0 * acc.face_cents
        if plan.actions and ACTIONS[plan.actions[0]] == SELL:
            sold_at_chargeoff += 1
    return plans, expected, sold_at_chargeoff


def _ladder(book):
    accounts = book.accounts
    opt_plans, opt_expected, opt_sold0 = _plans_for(accounts)
    noband_plans: dict[int, bytes] = {}
    noband_expected = 0.0
    for acc in accounts:
        plan = plan_account(acc.face_cents, 1.0, acc.months_to_sol)
        noband_plans[acc.id] = plan.actions
        noband_expected += plan.value0 * acc.face_cents

    specs = [
        ("write_off", "Write off, no contact", fixed(NONE)),
        ("sell_now", "Sell at charge-off, 4 cents on the dollar", fixed(SELL)),
        ("inhouse", "In-house contact until the limitation period", fixed(INHOUSE)),
        ("standard", "Place with a 26 percent agency until the limitation period", fixed(STANDARD)),
        ("premium", "Place with a 34 percent agency until the limitation period", fixed(PREMIUM)),
        ("std_6_sell", "Standard agency 6 months, then sell", switched(STANDARD, 6, SELL)),
        ("std_12_sell", "Standard agency 12 months, then sell", switched(STANDARD, 12, SELL)),
        ("std_24_sell", "Standard agency 24 months, then sell", switched(STANDARD, 24, SELL)),
        ("std_36_sell", "Standard agency 36 months, then sell", switched(STANDARD, 36, SELL)),
        ("inhouse_6_std", "In-house 6 months, then standard agency", switched(INHOUSE, 6, STANDARD)),
        ("optimal", "Sell clock: premium agency, sell at the crossover", from_plans(opt_plans)),
        ("optimal_no_band", "Same clock, one score band for the whole book", from_plans(noband_plans)),
    ]
    total_face = sum(a.face_cents for a in accounts)
    rows = []
    for key, label, decide in specs:
        out = run_policy(accounts, decide, key)
        row = out.as_dict()
        row["label"] = label
        row["share_of_face_pct"] = round(out.net_npv_cents / total_face * SHARE, 2)
        rows.append(row)

    optimal = next(r for r in rows if r["policy"] == "optimal")
    return rows, {
        "expected_cents": round(opt_expected, 2),
        "realized_cents": optimal["net_npv_cents"],
        "gap_pct": round((optimal["net_npv_cents"] - opt_expected) / opt_expected * 100, 2),
        "sold_at_chargeoff": opt_sold0,
        "no_band_expected_cents": round(noband_expected, 2),
    }


def _clock(accounts):
    """Value at charge-off, sell month and break-even sale price, by band."""
    rows = []
    for band in range(1, 6):
        mult = BAND_MULT[band - 1]
        plan = plan_account(150000, mult, CRITICAL_SOL)
        lo, hi = 0.001, 0.30
        for _ in range(40):
            mid = (lo + hi) / 2
            test = plan_account(150000, mult, CRITICAL_SOL, sale0=mid)
            if test.actions and ACTIONS[test.actions[0]] == SELL:
                hi = mid
            else:
                lo = mid
        worked = sum(1 for a in accounts if a.band == band and ACTIONS[plan.actions[0]] != SELL)
        rows.append({
            "band": band,
            "mult": mult,
            "value_pct": round(plan.value0 * SHARE, 2),
            "crossover": plan.crossover,
            "breakeven_sale_cents": round(hi * 100, 2),
            "accounts": sum(1 for a in accounts if a.band == band),
        })
    return rows


def _sol_effect(accounts):
    """What the limitation period takes away, by term and band."""
    by_term = []
    for term, weight in ((3, 0.15), (4, 0.25), (5, 0.35), (6, 0.15), (10, 0.10)):
        sol = term * 12 - 6
        values = {str(b): round(plan_account(150000, BAND_MULT[b - 1], sol).value0 * 100, 2) for b in (1, 3, 5)}
        crossovers = {str(b): plan_account(150000, BAND_MULT[b - 1], sol).crossover for b in (1, 3, 5)}
        by_term.append({"term_years": term, "months_to_sol": sol, "weight": weight,
                        "value_pct": values, "crossover": crossovers})
    return by_term


def _sweeps(accounts):
    base_face = sum(a.face_cents for a in accounts)
    out = {"sale_price": [], "tau": [], "discount": []}
    for price in SWEEP_PRICES:
        _, expected, sold0 = _plans_for(accounts, sale0=price)
        out["sale_price"].append({
            "value": price, "expected_cents": round(expected, 2),
            "share_of_face_pct": round(expected / base_face * SHARE, 2),
            "sold_at_chargeoff": sold0,
        })
    for tau in SWEEP_TAUS:
        _, expected, sold0 = _plans_for(accounts, tau=tau)
        out["tau"].append({
            "value": tau, "expected_cents": round(expected, 2),
            "share_of_face_pct": round(expected / base_face * SHARE, 2),
            "sold_at_chargeoff": sold0,
        })
    for rate in SWEEP_RATES:
        _, expected, sold0 = _plans_for(accounts, rate=rate)
        out["discount"].append({
            "value": rate, "expected_cents": round(expected, 2),
            "share_of_face_pct": round(expected / base_face * SHARE, 2),
            "sold_at_chargeoff": sold0,
        })
    return out, round(base_face, 2)


def _robustness(seeds):
    rows = []
    for seed in seeds:
        book = build_book(seed=seed)
        accounts = book.accounts
        total_face = sum(a.face_cents for a in accounts)
        plans, expected, sold0 = _plans_for(accounts)
        rows.append({
            "seed": seed,
            "total_face_cents": total_face,
            "sell_now_cents": round(sum(a.face_cents for a in accounts) * SALE_PRICE_0, 2),
            "premium_cents": round(run_policy(accounts, fixed(PREMIUM), "premium").net_npv_cents, 2),
            "optimal_cents": round(run_policy(accounts, from_plans(plans), "optimal").net_npv_cents, 2),
            "optimal_expected_cents": round(expected, 2),
            "share_of_face_pct": None,
            "sold_at_chargeoff": sold0,
            "band1_crossover": plan_account(150000, BAND_MULT[0], CRITICAL_SOL).crossover,
            "band5_crossover": plan_account(150000, BAND_MULT[4], CRITICAL_SOL).crossover,
        })
        rows[-1]["share_of_face_pct"] = round(rows[-1]["optimal_cents"] / total_face * SHARE, 2)
    return rows


def _assumptions():
    return {
        "tau_months": TAU,
        "hazard_base": dict(BASE),
        "fee": dict(FEE),
        "inhouse_cost_cents_month": MONTHLY_COST_CENTS[INHOUSE],
        "voluntary_base": VOL_BASE,
        "sale_price0": SALE_PRICE_0,
        "sale_tau_months": SALE_TAU,
        "mean_settle": MEAN_SETTLE,
        "discount_rate": DISCOUNT_RATE,
        "horizon_months": HORIZON_MONTHS,
    }


def _invariants(rows, accounts):
    total = len(accounts)
    state_error = max(abs(r["resolved"] + r["sold"] + r["open_at_horizon"] - total) for r in rows)
    conservation = max(
        abs(r["net_cash_cents"] - (r["gross_collected_cents"] - r["commission_cents"]
                                   - r["cost_cents"] + r["sale_proceeds_cents"]))
        for r in rows
    )
    by_key = {r["policy"]: r for r in rows}
    gross_monotone = (
        by_key["premium"]["gross_collected_cents"]
        >= by_key["standard"]["gross_collected_cents"]
        >= by_key["inhouse"]["gross_collected_cents"]
        >= by_key["write_off"]["gross_collected_cents"]
    )
    return {
        "accounts": total,
        "max_state_error": state_error,
        "max_conservation_error_cents": round(conservation, 4),
        "gross_collected_ordered_by_intensity": bool(gross_monotone),
    }


def run_bench(seed: int = SEED, n_accounts: int | None = None,
              sweep: bool = True, robustness: bool = True) -> dict:
    book = build_book(seed=seed) if n_accounts is None else build_book(seed=seed, n_accounts=n_accounts)
    rows, optimal = _ladder(book)
    summary = {
        "seed": seed,
        "book": book.stats(),
        "assumptions": _assumptions(),
        "policies": rows,
        "optimal": optimal,
        "clock": _clock(book.accounts),
        "limit_period": _sol_effect(book.accounts),
        "invariants": _invariants(rows, book.accounts),
    }
    if sweep:
        sweeps, base_face = _sweeps(book.accounts)
        summary["sweeps"] = sweeps
    if robustness:
        summary["robustness"] = _robustness(ROBUSTNESS_SEEDS)
    return summary
