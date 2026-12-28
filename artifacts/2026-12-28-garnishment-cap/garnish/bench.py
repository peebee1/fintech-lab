"""Score eight withholding implementations on one synthetic payroll book.

The statutory engine is the ground truth and it also sets the schedule: which
orders are active each week and what they request. Every other policy is
scored on that same schedule with one rule changed, so a policy cannot stretch
an order (by withholding less) or shorten it (by withholding more) and turn a
timing difference into a dollar finding. A policy's error is then the dollars
it withholds above the statutory maximum, or short of the statutory amount.
"""

from __future__ import annotations

from .book import N_WORKERS, SEED, WEEKS, build_book, book_stats
from .rules import (
    CREDITOR_CAP_BP,
    MIN_WAGE_CENTS,
    Policy,
    apply_policy,
    creditor_headroom,
    floor_cents,
    support_cap_bp,
)

STATUTORY = Policy("statutory", "Statutory: separate caps, one aggregate creditor cap")
POLICIES = (
    Policy("as_served", "Orders as served, no CCPA cap", base="gross", cap_bps=10000,
           use_floor=False, support_separate=False, aggregate="all"),
    Policy("creditor_gross", "Support statutory, creditor cap on gross", base="gross",
           use_floor=False, support_separate=True, aggregate="creditor"),
    Policy("creditor_takehome", "Support statutory, creditor cap on take-home pay",
           base="net", use_floor=False, support_separate=True, aggregate="creditor"),
    Policy("creditor_no_floor", "Support statutory, creditor cap on disposable earnings, no floor",
           use_floor=False, support_separate=True, aggregate="creditor"),
    Policy("creditor_per_order", "Support statutory, creditor cap applied per order",
           support_separate=True, aggregate="per_order"),
    Policy("single_cap_floor",
           "One 25 percent cap on disposable earnings with the floor, support included",
           use_floor=True, support_separate=False, aggregate="all"),
    Policy("single_cap",
           "One 25 percent cap on disposable earnings, no floor, support included",
           use_floor=False, support_separate=False, aggregate="all"),
    STATUTORY,
)


def build_schedule(book, floor: int) -> list[dict]:
    """The active orders each week under the statutory engine.

    A consumer debt order stays active until the statutory engine has paid its
    balance down. The resulting schedule is then frozen for every policy.
    """
    entries: list[dict] = []
    for worker in book.workers:
        if not worker.orders:
            continue
        balances = {o.seq: o.balance_cents for o in worker.orders if o.kind == "creditor"}
        for check in worker.checks:
            active = []
            for order in worker.orders:
                if check.week < order.start_week:
                    continue
                if order.kind == "creditor":
                    remaining = balances[order.seq]
                    if remaining <= 0:
                        continue
                    requested = min(order.requested_cents(check.disposable_cents), remaining)
                else:
                    requested = order.requested_cents(check.disposable_cents)
                active.append(
                    {
                        "seq": order.seq,
                        "kind": order.kind,
                        "requested": requested,
                        "supports_other": order.supports_other,
                        "arrears": order.arrears,
                    }
                )
            if not active:
                continue
            view = {
                "gross_cents": check.gross_cents,
                "disposable_cents": check.disposable_cents,
                "net_cents": check.net_cents,
            }
            amounts = apply_policy(STATUTORY, view, active, floor)
            for item in active:
                if item["kind"] == "creditor":
                    balances[item["seq"]] -= amounts.get(item["seq"], 0)
            entries.append(
                {"worker": worker.id, "week": check.week, "check": check, "active": active}
            )
    return entries


def score_entries(entries: list[dict], policy: Policy, floor: int, detail: bool = False) -> dict:
    """Run one policy on the frozen schedule."""
    by_key: dict[tuple[str, int], tuple[int, int]] = {}
    rows: list[dict] = []
    totals = {"support_cents": 0, "creditor_cents": 0, "requested_support_cents": 0,
              "requested_creditor_cents": 0, "active_checks": len(entries)}
    split_breaks = 0
    above_request = 0
    for entry in entries:
        check = entry["check"]
        active = entry["active"]
        view = {
            "gross_cents": check.gross_cents,
            "disposable_cents": check.disposable_cents,
            "net_cents": check.net_cents,
        }
        amounts = apply_policy(policy, view, active, floor)
        support = sum(amounts.get(a["seq"], 0) for a in active if a["kind"] == "support")
        creditor = sum(amounts.get(a["seq"], 0) for a in active if a["kind"] == "creditor")
        if sum(amounts.values()) != support + creditor:
            split_breaks += 1
        requested_support = sum(a["requested"] for a in active if a["kind"] == "support")
        requested_creditor = sum(a["requested"] for a in active if a["kind"] == "creditor")
        if support + creditor > requested_support + requested_creditor:
            above_request += 1
        totals["support_cents"] += support
        totals["creditor_cents"] += creditor
        totals["requested_support_cents"] += requested_support
        totals["requested_creditor_cents"] += requested_creditor
        by_key[(entry["worker"], entry["week"])] = (support, creditor)
        if detail:
            headroom = creditor_headroom(check.disposable_cents, floor)
            support_items = [a for a in active if a["kind"] == "support"]
            support_bp = (
                support_cap_bp(support_items[0]["supports_other"], support_items[0]["arrears"])
                if support_items
                else 0
            )
            rows.append({
                "worker": entry["worker"], "week": entry["week"],
                "gross_cents": check.gross_cents, "disposable_cents": check.disposable_cents,
                "net_cents": check.net_cents, "requested_support_cents": requested_support,
                "requested_creditor_cents": requested_creditor, "support_cents": support,
                "creditor_cents": creditor, "n_support": len(support_items),
                "n_creditor": sum(1 for a in active if a["kind"] == "creditor"),
                "support_cap_cents": check.disposable_cents * support_bp // 10000,
                "support_cap_bp": support_bp, "headroom_cents": headroom,
                "cap25_cents": check.disposable_cents * CREDITOR_CAP_BP // 10000,
            })
    return {
        "policy": policy.name,
        "label": policy.label,
        "withheld_cents": totals["support_cents"] + totals["creditor_cents"],
        **totals,
        "by_key": by_key,
        "detail": rows,
        "split_breaks": split_breaks,
        "above_request_breaks": above_request,
    }


def audit(stat: dict, other: dict) -> dict:
    """Compare one policy with the statutory engine on the same schedule."""
    out = {
        "support_over_cents": 0, "support_over_checks": 0, "support_under_cents": 0,
        "support_under_checks": 0, "creditor_over_cents": 0, "creditor_over_checks": 0,
        "creditor_under_cents": 0, "creditor_under_checks": 0,
        "net_difference_cents": other["withheld_cents"] - stat["withheld_cents"],
        "workers_over": 0, "workers_under": 0, "workers_support_under": 0,
        "workers_creditor_over": 0,
    }
    workers_over: set[str] = set()
    workers_under: set[str] = set()
    workers_support_under: set[str] = set()
    workers_creditor_over: set[str] = set()
    worst_over = None
    worst_under = None
    for key in stat["by_key"]:
        stat_s, stat_c = stat["by_key"][key]
        pol_s, pol_c = other["by_key"][key]
        ds, dc = pol_s - stat_s, pol_c - stat_c
        if ds > 0:
            out["support_over_cents"] += ds
            out["support_over_checks"] += 1
            workers_over.add(key[0])
        elif ds < 0:
            out["support_under_cents"] -= ds
            out["support_under_checks"] += 1
            workers_support_under.add(key[0])
        if dc > 0:
            out["creditor_over_cents"] += dc
            out["creditor_over_checks"] += 1
            workers_creditor_over.add(key[0])
        elif dc < 0:
            out["creditor_under_cents"] -= dc
            out["creditor_under_checks"] += 1
        total = ds + dc
        if total > 0:
            workers_over.add(key[0])
            if worst_over is None or total > worst_over["cents"]:
                worst_over = {"cents": total, "worker": key[0], "week": key[1],
                              "policy_withheld_cents": pol_s + pol_c,
                              "statutory_withheld_cents": stat_s + stat_c}
        elif total < 0:
            workers_under.add(key[0])
            if worst_under is None or -total > worst_under["cents"]:
                worst_under = {"cents": -total, "worker": key[0], "week": key[1],
                               "policy_withheld_cents": pol_s + pol_c,
                               "statutory_withheld_cents": stat_s + stat_c}
        if ds < 0:
            workers_under.add(key[0])
    out["workers_over"] = len(workers_over)
    out["workers_under"] = len(workers_under)
    out["workers_support_under"] = len(workers_support_under)
    out["workers_creditor_over"] = len(workers_creditor_over)
    out["worst_over"] = worst_over
    out["worst_under"] = worst_under
    return out


def band_of(disposable_cents: int, floor: int) -> str:
    if disposable_cents <= floor:
        return "exempt"
    if disposable_cents - floor < disposable_cents * CREDITOR_CAP_BP // 10000:
        return "partial"
    return "cap"


def floor_block(creditor_rows: list[dict], floor: int) -> dict:
    bands = {
        name: {"checks": 0, "workers": set(), "requested_cents": 0, "withheld_cents": 0,
               "no_floor_cents": 0}
        for name in ("exempt", "partial", "cap")
    }
    for row in creditor_rows:
        band = bands[band_of(row["disposable_cents"], floor)]
        band["checks"] += 1
        band["workers"].add(row["worker"])
        band["requested_cents"] += row["requested_creditor_cents"]
        band["withheld_cents"] += row["creditor_cents"]
        band["no_floor_cents"] += min(row["requested_creditor_cents"], row["cap25_cents"])
    out = {
        name: {"checks": b["checks"], "workers": len(b["workers"]),
               "requested_cents": b["requested_cents"], "withheld_cents": b["withheld_cents"],
               "no_floor_cents": b["no_floor_cents"]}
        for name, b in bands.items()
    }
    out["floor_cents"] = floor
    out["partial_upper_cents"] = 4 * floor // 3
    return out


def support_block(support_rows: list[dict]) -> dict:
    caps: dict[str, set[str]] = {}
    binds = {"checks": 0, "requested_cents": 0, "withheld_cents": 0, "short_cents": 0}
    for row in support_rows:
        caps.setdefault(str(row["support_cap_bp"] // 100), set()).add(row["worker"])
        if row["requested_support_cents"] > row["support_cap_cents"]:
            binds["checks"] += 1
            binds["requested_cents"] += row["requested_support_cents"]
            binds["withheld_cents"] += row["support_cents"]
            binds["short_cents"] += row["requested_support_cents"] - row["support_cents"]
    return {
        "checks": len(support_rows),
        "workers": len({r["worker"] for r in support_rows}),
        "cap_workers": {tier: len(workers) for tier, workers in sorted(caps.items(), reverse=True)},
        "requested_cents": sum(r["requested_support_cents"] for r in support_rows),
        "withheld_cents": sum(r["support_cents"] for r in support_rows),
        "cap_binds": binds,
        "max_share_bp": max(
            (r["support_cents"] * 10000 // r["disposable_cents"] for r in support_rows), default=0
        ),
    }


def stacking_block(rows: list[dict]) -> dict:
    both = [r for r in rows if r["n_support"] and r["n_creditor"]]
    share_bp = [
        (r["support_cents"] + r["creditor_cents"]) * 10000 // r["disposable_cents"] for r in both
    ]
    return {
        "checks": len(both),
        "workers": len({r["worker"] for r in both}),
        "over_50_checks": sum(1 for s in share_bp if s > 5000),
        "over_60_checks": sum(1 for s in share_bp if s > 6000),
        "over_65_checks": sum(1 for s in share_bp if s > 6500),
        "over_75_checks": sum(1 for s in share_bp if s > 7500),
        "max_share_bp": max(share_bp, default=0),
        "mean_share_bp": sum(share_bp) // max(len(share_bp), 1),
        "withheld_cents": sum(r["support_cents"] + r["creditor_cents"] for r in both),
        "creditor_cents": sum(r["creditor_cents"] for r in both),
        "support_cents": sum(r["support_cents"] for r in both),
    }


def floor_sweep(entries: list[dict], minimum_wages: tuple[int, ...]) -> list[dict]:
    """Hold the statutory order schedule fixed and move the federal floor."""
    rows = []
    for wage in minimum_wages:
        floor = floor_cents(wage)
        stat = score_entries(entries, STATUTORY, floor)
        bands = {"exempt": 0, "partial": 0, "cap": 0}
        no_floor = 0
        for entry in entries:
            creditors = [a for a in entry["active"] if a["kind"] == "creditor"]
            if not creditors:
                continue
            disposable = entry["check"].disposable_cents
            requested = sum(a["requested"] for a in creditors)
            bands[band_of(disposable, floor)] += 1
            no_floor += min(requested, disposable * CREDITOR_CAP_BP // 10000)
        rows.append({"min_wage_cents": wage, "floor_cents": floor,
                     "exempt_checks": bands["exempt"], "partial_checks": bands["partial"],
                     "cap_checks": bands["cap"], "creditor_withheld_cents": stat["creditor_cents"],
                     "creditor_no_floor_cents": no_floor,
                     "creditor_requested_cents": stat["requested_creditor_cents"]})
    return rows


def cap_sweep(entries: list[dict], floor: int, caps: tuple[int, ...]) -> list[dict]:
    rows = []
    for cap_bps in caps:
        policy = Policy(f"cap_{cap_bps}", f"Creditor cap {cap_bps / 100:.0f} percent",
                        base="disposable", cap_bps=cap_bps, use_floor=True,
                        support_separate=True, aggregate="creditor")
        run = score_entries(entries, policy, floor)
        shares = []
        for entry in entries:
            support, creditor = run["by_key"][(entry["worker"], entry["week"])]
            shares.append((support + creditor) * 10000 // entry["check"].disposable_cents)
        rows.append({"cap_bps": cap_bps, "creditor_withheld_cents": run["creditor_cents"],
                     "withheld_cents": run["withheld_cents"], "support_cents": run["support_cents"],
                     "max_share_bp": max(shares, default=0),
                     "over_50_checks": sum(1 for s in shares if s > 5000)})
    return rows


def run_bench(
    seed: int = SEED,
    n_workers: int = N_WORKERS,
    weeks: int = WEEKS,
    minimum_wage_cents: int = MIN_WAGE_CENTS,
) -> dict:
    book = build_book(seed=seed, n_workers=n_workers, weeks=weeks)
    stats = book_stats(book)
    floor = floor_cents(minimum_wage_cents)

    entries = build_schedule(book, floor)
    runs = [
        score_entries(entries, policy, floor, detail=policy.name == "statutory")
        for policy in POLICIES
    ]
    statutory = runs[-1]
    stat_rows = statutory["detail"]

    policies = []
    for policy, run in zip(POLICIES, runs):
        row = {
            "policy": policy.name,
            "label": policy.label,
            "withheld_cents": run["withheld_cents"],
            "support_cents": run["support_cents"],
            "creditor_cents": run["creditor_cents"],
            "active_checks": run["active_checks"],
            "audit": audit(statutory, run) if policy.name != "statutory" else None,
        }
        policies.append(row)

    creditor_rows = [r for r in stat_rows if r["n_creditor"]]
    support_rows = [r for r in stat_rows if r["n_support"]]
    both_rows = [r for r in stat_rows if r["n_support"] and r["n_creditor"]]

    headroom_binds = sum(
        1 for r in creditor_rows if r["requested_creditor_cents"] > r["headroom_cents"])
    support_binds = sum(
        1 for r in support_rows if r["requested_support_cents"] > r["support_cap_cents"])
    multi_creditor = [r for r in creditor_rows if r["n_creditor"] > 1]
    multi_creditor_binds = sum(
        1 for r in multi_creditor if r["requested_creditor_cents"] > r["headroom_cents"])

    invariants = {
        "disposable_identity_breaks": sum(
            1 for w in book.workers for c in w.checks
            if c.disposable_cents != c.gross_cents - c.fica_cents - c.fit_cents),
        "net_identity_breaks": sum(
            1 for w in book.workers for c in w.checks
            if c.net_cents != c.disposable_cents - c.pretax_401k_cents - c.health_cents),
        "withheld_above_requested_breaks": sum(r["above_request_breaks"] for r in runs),
        "split_breaks": sum(r["split_breaks"] for r in runs),
        "statutory_creditor_over_cap_breaks": sum(
            1 for r in creditor_rows if r["creditor_cents"] > r["headroom_cents"]),
        "statutory_support_over_cap_breaks": sum(
            1 for r in support_rows if r["support_cents"] > r["support_cap_cents"]),
        "statutory_floor_violations": sum(
            1 for r in creditor_rows
            if r["disposable_cents"] <= floor and r["creditor_cents"] > 0),
        "statutory_above_requested_breaks": sum(
            1 for r in stat_rows
            if r["creditor_cents"] + r["support_cents"]
            > r["requested_creditor_cents"] + r["requested_support_cents"]),
        "policy_runs": len(runs),
    }
    binds = {
        "floor_exempt_checks": sum(1 for r in creditor_rows if r["disposable_cents"] <= floor),
        "floor_partial_checks": sum(
            1 for r in creditor_rows if band_of(r["disposable_cents"], floor) == "partial"),
        "creditor_cap_binding_checks": headroom_binds,
        "support_cap_binding_checks": support_binds,
        "multi_creditor_checks": len(multi_creditor),
        "multi_creditor_headroom_binding_checks": multi_creditor_binds,
        "stacked_support_creditor_checks": len(both_rows),
    }

    per_order = next(p for p in policies if p["policy"] == "creditor_per_order")

    return {
        "seed": seed,
        "minimum_wage_cents": minimum_wage_cents,
        "book": stats,
        "policies": policies,
        "floor": floor_block(creditor_rows, floor),
        "support": support_block(support_rows),
        "stacking": stacking_block(stat_rows),
        "creditor_cap": {
            "requested_cents": sum(r["requested_creditor_cents"] for r in creditor_rows),
            "withheld_cents": sum(r["creditor_cents"] for r in creditor_rows),
            "blocked_cents": sum(
                r["requested_creditor_cents"] - r["creditor_cents"] for r in creditor_rows
            ),
            "binding_checks": headroom_binds,
        },
        "multi_creditor": {
            "checks": len(multi_creditor),
            "workers": len({r["worker"] for r in multi_creditor}),
            "headroom_binding_checks": multi_creditor_binds,
            "per_order_extra_cents": per_order["audit"]["creditor_over_cents"],
        },
        "floor_sweep": floor_sweep(entries, (725, 1000, 1200, 1500)),
        "cap_sweep": cap_sweep(entries, floor, (1500, 2000, 2500, 3000, 3500)),
        "invariants": invariants,
        "binds": binds,
    }
