"""Score posting policies on one synthetic checking book.

Every policy is run against the same presented items. The bench reports the bill
each policy produces, the items it bounces, who pays it, what the same negative
balances would cost at a 36 percent annual rate, and the invariants that hold.
"""

from __future__ import annotations

import math

from .book import DAYS, N_ACCOUNTS, SEED, build_book, book_stats
from .ledger import BUCKETS, Policy, prepare, run_policy

ORDER_WORDS = {"high_to_low": "High to low", "chronological": "Chronological", "low_to_high": "Low to high"}
CAP_NONE = 99
CREDIT_APR = 0.36

MAIN_POLICIES = (
    Policy("h2l", order="high_to_low"),
    Policy("chrono", order="chronological"),
    Policy("l2h", order="low_to_high"),
    Policy("h2l_b50", order="high_to_low", buffer_cents=5000),
    Policy("chrono_b25", order="chronological", buffer_cents=2500),
    Policy("chrono_b50", order="chronological", buffer_cents=5000),
    Policy("chrono_b100", order="chronological", buffer_cents=10000),
    Policy("chrono_cap1", order="chronological", cap=1),
    Policy("h2l_nocap", order="high_to_low", cap=CAP_NONE),
    Policy("chrono_nocap", order="chronological", cap=CAP_NONE),
    Policy("chrono_line", order="chronological", fee_cents=0, cap=0, credit_apr=CREDIT_APR),
)
BUFFER_STEPS = (0, 2500, 5000, 10000, 15000)
CAP_STEPS = (1, 2, 3, 5, CAP_NONE)
LIMIT_STEPS = (10000, 20000, 40000)


def label(policy: Policy) -> str:
    order = ORDER_WORDS[policy.order]
    if policy.credit_apr:
        return f"{order}, 36 percent line"
    cap = "no cap" if policy.cap >= CAP_NONE else f"cap {policy.cap}"
    return f"{order}, buffer ${policy.buffer_cents / 100:.0f}, {cap}"


def quantile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1))
    return ordered[index]


def policy_row(policy: Policy, sim: dict) -> dict:
    totals = sim["totals"]
    accounts = totals["accounts"]
    return {
        "policy": policy.name,
        "label": label(policy),
        "order": policy.order,
        "buffer_cents": policy.buffer_cents,
        "cap": policy.cap,
        "fees_cents": totals["fees_cents"],
        "fee_count": totals["fee_count"],
        "accounts_charged": totals["accounts_charged"],
        "charged_pct": round(100.0 * totals["accounts_charged"] / accounts, 2) if accounts else 0.0,
        "cap_days": totals["cap_days"],
        "returned_count": totals["returned_count"],
        "returned_cents": totals["returned_cents"],
        "posted_debits_cents": totals["posted_debits"],
        "negative_days": totals["negative_days"],
        "interest_cents": totals["interest_cents"],
        "consumer_cost_cents": totals["fees_cents"] + totals["interest_cents"],
    }


def bucket_counts(sim: dict) -> dict:
    out = {name: {"count": 0, "cents": 0} for name, _, _ in BUCKETS}
    for row in sim["accounts"]:
        for _day, _item_cents, fee, bucket in row["fee_events"]:
            out[bucket]["count"] += 1
            out[bucket]["cents"] += fee
    return out


def episodes(sim: dict, days: int) -> list[dict]:
    """A negative spell from the first negative close to the day it clears."""
    rows = []
    for account in sim["accounts"]:
        closing = account["closing"]
        fees_by_day: dict[int, int] = {}
        for day, _item, fee, _bucket in account["fee_events"]:
            fees_by_day[day] = fees_by_day.get(day, 0) + fee
        start = None
        for day in range(days):
            if closing[day] < 0 and start is None:
                start = day
            if start is None:
                continue
            clearing = closing[day] >= 0 or day == days - 1
            if not clearing:
                continue
            end = day if closing[day] < 0 else day - 1
            depth = max(-closing[d] for d in range(start, end + 1))
            fees = sum(fees_by_day.get(d, 0) for d in range(start, end + 1))
            length = end - start + 1
            rows.append(
                {
                    "days": length,
                    "depth": depth,
                    "fees": fees,
                    "censored": bool(day == days - 1 and closing[day] < 0),
                }
            )
            start = None
    return rows


def episode_summary(rows: list[dict]) -> dict:
    uncensored = [r for r in rows if not r["censored"]]
    charged = [r for r in uncensored if r["fees"] > 0 and r["depth"] > 0]
    aprs = [100.0 * r["fees"] / r["depth"] * 365.0 / r["days"] for r in charged]
    ratio = [100.0 * r["fees"] / r["depth"] for r in charged]
    return {
        "episodes": len(rows),
        "censored": sum(1 for r in rows if r["censored"]),
        "with_fee": len(charged),
        "median_days": quantile([r["days"] for r in uncensored], 0.5),
        "median_fee_to_depth_pct": round(quantile(ratio, 0.5), 1),
        "median_apr_pct": round(quantile(aprs, 0.5), 1),
        "p90_apr_pct": round(quantile(aprs, 0.9), 1),
    }


def ordering_block(h2l: dict, chrono: dict) -> dict:
    h_buckets, c_buckets = bucket_counts(h2l), bucket_counts(chrono)
    rows = []
    for name, _low, _high in BUCKETS:
        rows.append(
            {
                "bucket": name,
                "h2l_count": h_buckets[name]["count"],
                "chrono_count": c_buckets[name]["count"],
                "delta_count": h_buckets[name]["count"] - c_buckets[name]["count"],
                "h2l_cents": h_buckets[name]["cents"],
                "chrono_cents": c_buckets[name]["cents"],
            }
        )
    ht, ct = h2l["totals"], chrono["totals"]
    return {
        "h2l_fees_cents": ht["fees_cents"],
        "chrono_fees_cents": ct["fees_cents"],
        "delta_cents": ht["fees_cents"] - ct["fees_cents"],
        "delta_pct": round(100.0 * (ht["fees_cents"] / ct["fees_cents"] - 1.0), 1) if ct["fees_cents"] else 0.0,
        "h2l_fee_count": ht["fee_count"],
        "chrono_fee_count": ct["fee_count"],
        "h2l_returned": ht["returned_count"],
        "chrono_returned": ct["returned_count"],
        "h2l_returned_cents": ht["returned_cents"],
        "chrono_returned_cents": ct["returned_cents"],
        "buckets": rows,
    }


def incidence_block(prepared: list[dict], h2l: dict, chrono: dict) -> list[dict]:
    order = sorted(range(len(prepared)), key=lambda i: (prepared[i]["opening"], prepared[i]["id"]))
    n = len(order)
    out = []
    total_h = sum(r["fees"] for r in h2l["accounts"]) or 1
    for q in range(5):
        idx = order[q * n // 5:(q + 1) * n // 5]
        h_fees = sum(h2l["accounts"][i]["fees"] for i in idx)
        c_fees = sum(chrono["accounts"][i]["fees"] for i in idx)
        out.append(
            {
                "quintile": q + 1,
                "accounts": len(idx),
                "mean_opening_cents": round(sum(prepared[i]["opening"] for i in idx) / max(len(idx), 1)),
                "h2l_fees_cents": h_fees,
                "chrono_fees_cents": c_fees,
                "share_of_h2l_pct": round(100.0 * h_fees / total_h, 1),
                "h2l_mean_fee_cents": round(h_fees / max(len(idx), 1)),
            }
        )
    return out


def sweep(prepared: list[dict], days: int, order: str, field: str, steps) -> list[dict]:
    rows = []
    for value in steps:
        kwargs = {field: value}
        sim = run_policy(prepared, days, Policy(f"{order}_{value}", order=order, **kwargs))
        t = sim["totals"]
        rows.append(
            {
                "value": value,
                "fees_cents": t["fees_cents"],
                "fee_count": t["fee_count"],
                "accounts_charged": t["accounts_charged"],
                "cap_days": t["cap_days"],
                "returned_count": t["returned_count"],
                "max_imbalance": sim["max_imbalance"],
            }
        )
    return rows


def run_bench(seed: int = SEED, n_accounts: int = N_ACCOUNTS, days: int = DAYS) -> dict:
    book = build_book(seed=seed, n_accounts=n_accounts, days=days)
    prepared = prepare(book)
    stats = book_stats(book)

    sims: dict[str, dict] = {}
    rows = []
    max_imbalance = 0
    identity_breaks = 0
    credits_seen = set()
    for policy in MAIN_POLICIES:
        sim = run_policy(prepared, days, policy)
        sims[policy.name] = sim
        rows.append(policy_row(policy, sim))
        max_imbalance = max(max_imbalance, sim["max_imbalance"])
        identity_breaks += sim["identity_breaks"]
        credits_seen.add(sim["totals"]["credit_cents"])

    h2l, chrono = sims["h2l"], sims["chrono"]

    buffer_sweep = {
        "buffer": sweep(prepared, days, "chronological", "buffer_cents", BUFFER_STEPS),
        "high_to_low": sweep(prepared, days, "high_to_low", "buffer_cents", BUFFER_STEPS),
    }
    cap_sweep = {
        "chronological": sweep(prepared, days, "chronological", "cap", CAP_STEPS),
        "high_to_low": sweep(prepared, days, "high_to_low", "cap", CAP_STEPS),
    }
    limit_sweep = []
    for limit in LIMIT_STEPS:
        h = run_policy(prepared, days, Policy("h", order="high_to_low", limit_cents=limit))["totals"]
        c = run_policy(prepared, days, Policy("c", order="chronological", limit_cents=limit))["totals"]
        limit_sweep.append(
            {
                "limit_cents": limit,
                "h2l_fees_cents": h["fees_cents"],
                "chrono_fees_cents": c["fees_cents"],
                "delta_pct": round(100.0 * (h["fees_cents"] / c["fees_cents"] - 1.0), 1) if c["fees_cents"] else 0.0,
                "h2l_returned": h["returned_count"],
                "chrono_returned": c["returned_count"],
            }
        )
    for block in (buffer_sweep, cap_sweep):
        for group in block.values():
            for row in group:
                max_imbalance = max(max_imbalance, row["max_imbalance"])

    episodes_h = episodes(h2l, days)
    episodes_c = episodes(chrono, days)
    line_cost = sims["chrono_line"]["totals"]["interest_cents"]
    h2l_fees = h2l["totals"]["fees_cents"]
    chrono_fees = chrono["totals"]["fees_cents"]

    invariants = {
        "max_ledger_imbalance_cents": max_imbalance,
        "item_identity_breaks": identity_breaks,
        "credits_identical_across_policies": len(credits_seen) == 1 and credits_seen == {stats["credit_cents"]},
        "presented_debits_cents": stats["debit_cents"],
        "posted_plus_returned_match_presented": all(
            sim["totals"]["posted_debits"] + sim["totals"]["returned_cents"] == stats["debit_cents"]
            for sim in sims.values()
        ),
        "cap_binds": h2l["totals"]["cap_days"] > 0,
        "cap_days_at_cap": h2l["totals"]["cap_days"],
    }

    return {
        "seed": seed,
        "book": {
            **stats,
            "fee_cents": Policy("x").fee_cents,
            "cap": Policy("x").cap,
            "limit_cents": Policy("x").limit_cents,
            "buffer_cents": Policy("x").buffer_cents,
        },
        "policies": rows,
        "ordering": ordering_block(h2l, chrono),
        "episodes": {"high_to_low": episode_summary(episodes_h), "chronological": episode_summary(episodes_c)},
        "buffer_sweep": buffer_sweep,
        "cap_sweep": cap_sweep,
        "limit_sweep": limit_sweep,
        "incidence": incidence_block(prepared, h2l, chrono),
        "credit_line": {
            "apr_pct": CREDIT_APR * 100,
            "interest_cents": line_cost,
            "h2l_fees_cents": h2l_fees,
            "chrono_fees_cents": chrono_fees,
            "h2l_times_interest": round(h2l_fees / line_cost, 1) if line_cost else 0.0,
            "chrono_times_interest": round(chrono_fees / line_cost, 1) if line_cost else 0.0,
        },
        "invariants": invariants,
    }
