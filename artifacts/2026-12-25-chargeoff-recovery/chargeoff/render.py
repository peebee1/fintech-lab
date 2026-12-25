"""Render the bench summary as markdown."""

from __future__ import annotations


def usd(cents: float) -> str:
    return f"${cents / 100:,.2f}"


def pct(value: float) -> str:
    return f"{value:.2f}%"


def render_markdown(summary: dict) -> str:
    book = summary["book"]
    lines = [
        "# A charged-off account is worth working, and the day to sell is a clock",
        "",
        f"Synthetic book of {book['accounts']:,} charged-off accounts, seed {summary['seed']}. "
        "No real customer data. All amounts are integer cents.",
        "",
        "## Book",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| Accounts | {book['accounts']:,} |",
        f"| Face value | {usd(book['total_face_cents'])} |",
        f"| Mean face | {usd(book['mean_face_cents'])} |",
        f"| Median face | {usd(book['median_face_cents'])} |",
        f"| Months to limitation, min / median / max | {book['months_to_sol_min']} / "
        f"{book['months_to_sol_median']} / {book['months_to_sol_max']} |",
        f"| Mean settlement fraction | {book['mean_settle_pct']:.3f} |",
        f"| Mean latent hazard multiplier | {book['mean_latent_mult']:.3f} |",
        "",
        "## Ladder, same book",
        "",
        "| Policy | Net NPV | % of face | Gross collected | Commission | Cost | Sale proceeds | "
        "Resolved | Sold | Reached limitation open |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in summary["policies"]:
        lines.append(
            f"| {r['label']} | {usd(r['net_npv_cents'])} | {pct(r['share_of_face_pct'])} | "
            f"{usd(r['gross_collected_cents'])} | {usd(r['commission_cents'])} | {usd(r['cost_cents'])} | "
            f"{usd(r['sale_proceeds_cents'])} | {r['resolved']:,} | {r['sold']:,} | "
            f"{r['reached_sol_open']:,} |"
        )
    opt = summary["optimal"]
    lines += [
        "",
        f"Bellman expectation for the sell clock: {usd(opt['expected_cents'])}; realized on this book: "
        f"{usd(opt['realized_cents'])}, a gap of {opt['gap_pct']:+.2f}%. Accounts sold at charge-off: "
        f"{opt['sold_at_chargeoff']}. One band for the whole book expects "
        f"{usd(opt['no_band_expected_cents'])}.",
        "",
        "## The sell clock",
        "",
        "Five-year term at charge-off (limitation at month 54), $1,500 face account. "
        "Breakeven is the sale price at which selling at charge-off beats working it.",
        "",
        "| Band | Hazard multiplier | Value at charge-off | Sell month | Breakeven sale price | Accounts |",
        "|---|---|---|---|---|---|",
    ]
    for r in summary["clock"]:
        lines.append(
            f"| {r['band']} | {r['mult']:.2f} | {r['value_pct']:.2f}% of face | "
            f"{r['crossover']} | {r['breakeven_sale_cents']:.2f} cents | {r['accounts']:,} |"
        )
    lines += [
        "",
        "## The limitation period",
        "",
        "| Term (years) | Months to limitation | Share of book | Band 1 value / sell | "
        "Band 3 value / sell | Band 5 value / sell |",
        "|---|---|---|---|---|---|",
    ]
    for r in summary["limit_period"]:
        v, c = r["value_pct"], r["crossover"]
        lines.append(
            f"| {r['term_years']} | {r['months_to_sol']} | {r['weight'] * 100:.0f}% | "
            f"{v['1']:.2f}% / {c['1']} | {v['3']:.2f}% / {c['3']} | {v['5']:.2f}% / {c['5']} |"
        )
    if "sweeps" in summary:
        sw = summary["sweeps"]
        lines += [
            "",
            "## Sensitivity",
            "",
            "| Sale price at charge-off | Expected value | % of face | Sold at charge-off |",
            "|---|---|---|---|",
        ]
        for r in sw["sale_price"]:
            lines.append(
                f"| {r['value'] * 100:.0f} cents | {usd(r['expected_cents'])} | "
                f"{pct(r['share_of_face_pct'])} | {r['sold_at_chargeoff']:,} |"
            )
        lines += [
            "",
            "| Hazard decay tau (months) | Expected value | % of face |",
            "|---|---|---|",
        ]
        for r in sw["tau"]:
            lines.append(
                f"| {r['value']:.0f} | {usd(r['expected_cents'])} | {pct(r['share_of_face_pct'])} |"
            )
        lines += [
            "",
            "| Discount rate | Expected value | % of face |",
            "|---|---|---|",
        ]
        for r in sw["discount"]:
            lines.append(
                f"| {r['value'] * 100:.0f}% | {usd(r['expected_cents'])} | "
                f"{pct(r['share_of_face_pct'])} |"
            )
    if "robustness" in summary:
        lines += [
            "",
            "## Other seeds",
            "",
            "| Seed | Face value | Sell now | Premium forever | Sell clock | % of face | "
            "Band 1 sell month | Band 5 sell month |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for r in summary["robustness"]:
            lines.append(
                f"| {r['seed']} | {usd(r['total_face_cents'])} | {usd(r['sell_now_cents'])} | "
                f"{usd(r['premium_cents'])} | {usd(r['optimal_cents'])} | "
                f"{pct(r['share_of_face_pct'])} | {r['band1_crossover']} | {r['band5_crossover']} |"
            )
    inv = summary["invariants"]
    lines += [
        "",
        "## Invariants",
        "",
        f"- Accounts in exactly one end state in every row: max error {inv['max_state_error']}.",
        f"- Cash identity net = gross - commission - cost + sale proceeds: max error "
        f"{inv['max_conservation_error_cents']} cents.",
        f"- Gross collections ordered by treatment intensity (premium >= standard >= in house >= "
        f"write off) on the shared draws: {inv['gross_collected_ordered_by_intensity']}.",
        "",
    ]
    return "\n".join(lines)
