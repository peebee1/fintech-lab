"""Render the bench summary as markdown."""

from __future__ import annotations


def usd(cents: float) -> str:
    return f"${cents / 100:,.2f}"


def usd0(cents: float) -> str:
    return f"${cents / 100:,.0f}"


def render_markdown(summary: dict) -> str:
    book = summary["book"]
    ordering = summary["ordering"]
    lines = [
        "# Posting order is a small part of the overdraft bill",
        "",
        f"Synthetic book of {book['accounts']:,} checking accounts over {book['days']} days, seed {summary['seed']}.",
        f"Fee {usd0(book['fee_cents'])} per item paid below the buffer, {book['cap']} per day cap, "
        f"{usd0(book['limit_cents'])} overdraft limit, buffer {usd0(book['buffer_cents'])} unless the row says otherwise.",
        "No real customer data. All amounts are integer cents.",
        "",
        "## Book",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| Accounts | {book['accounts']:,} |",
        f"| Days | {book['days']} |",
        f"| Presented items | {book['items']:,} |",
        f"| Credits | {book['credits']:,} |",
        f"| Debits presented | {book['debits']:,} |",
        f"| Credit value | {usd(book['credit_cents'])} |",
        f"| Debit value presented | {usd(book['debit_cents'])} |",
        f"| Median opening balance | {usd(book['median_opening_cents'])} |",
        f"| Mean monthly income | {usd(book['monthly_income_cents'])} |",
        f"| Items per account-day | {book['days_per_item']:.2f} |",
        "",
        "## Policies",
        "",
        "| Policy | Fees | Fees charged | Accounts charged | Account-days at cap | Returned items | Returned value | Negative account-days |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in summary["policies"]:
        lines.append(
            f"| {row['label']} | {usd(row['fees_cents'])} | {row['fee_count']:,} | "
            f"{row['accounts_charged']:,} | {row['cap_days']:,} | {row['returned_count']:,} | "
            f"{usd(row['returned_cents'])} | {row['negative_days']:,} |"
        )
    lines += [
        "",
        "## Ordering, same book",
        "",
        f"High to low charged {usd(ordering['h2l_fees_cents'])} against {usd(ordering['chrono_fees_cents'])} "
        f"for chronological order, {usd(ordering['delta_cents'])} or {ordering['delta_pct']:.1f} percent more "
        f"for {ordering['h2l_fee_count'] - ordering['chrono_fee_count']:+,} fees. "
        f"High to low returned {ordering['h2l_returned']:,} items worth {usd(ordering['h2l_returned_cents'])}; "
        f"chronological returned {ordering['chrono_returned']:,} worth {usd(ordering['chrono_returned_cents'])}. "
        "The same items are presented in both runs, so the difference is what the sort order did to the fee.",
        "",
        "| Item size | Fees under high to low | Fees under chronological | Difference | Fees dollars high to low | Fees dollars chronological |",
        "|---|---|---|---|---|---|",
    ]
    for bucket in ordering["buckets"]:
        name = bucket["bucket"].replace("_", " ")
        lines.append(
            f"| {name} | {bucket['h2l_count']:,} | {bucket['chrono_count']:,} | {bucket['delta_count']:+,} | "
            f"{usd(bucket['h2l_cents'])} | {usd(bucket['chrono_cents'])} |"
        )
    lines += [
        "",
        "## Buffer sweep",
        "",
        "| Buffer | Chronological fees | Accounts charged | High to low fees | Accounts charged |",
        "|---|---|---|---|---|",
    ]
    for chrono, h2l in zip(summary["buffer_sweep"]["buffer"], summary["buffer_sweep"]["high_to_low"]):
        lines.append(
            f"| {usd0(chrono['value'])} | {usd(chrono['fees_cents'])} | {chrono['accounts_charged']:,} | "
            f"{usd(h2l['fees_cents'])} | {h2l['accounts_charged']:,} |"
        )
    lines += [
        "",
        "The sweep stops at $150 because a buffer equal to the $200 overdraft limit cannot fire a fee: no item may be paid below the limit, so the fee rule is never reached and that row would be zero by construction.",
        "",
        "## Daily cap sweep",
        "",
        "| Daily cap | Chronological fees | Fees charged | Account-days at cap | High to low fees | Fees charged |",
        "|---|---|---|---|---|---|",
    ]
    for chrono, h2l in zip(summary["cap_sweep"]["chronological"], summary["cap_sweep"]["high_to_low"]):
        cap = "none" if chrono["value"] >= 99 else str(chrono["value"])
        lines.append(
            f"| {cap} | {usd(chrono['fees_cents'])} | {chrono['fee_count']:,} | {chrono['cap_days']:,} | "
            f"{usd(h2l['fees_cents'])} | {h2l['fee_count']:,} |"
        )
    lines += [
        "",
        "## Limit sensitivity",
        "",
        "| Overdraft limit | High to low fees | Chronological fees | Difference | High to low returned | Chronological returned |",
        "|---|---|---|---|---|---|",
    ]
    for row in summary["limit_sweep"]:
        lines.append(
            f"| {usd0(row['limit_cents'])} | {usd(row['h2l_fees_cents'])} | {usd(row['chrono_fees_cents'])} | "
            f"{row['delta_pct']:.1f}% | {row['h2l_returned']:,} | {row['chrono_returned']:,} |"
        )
    lines += [
        "",
        "## Who pays",
        "",
        "Accounts sorted by opening balance into five equal groups. Fee dollars are the high to low baseline.",
        "",
        "| Opening quintile | Accounts | Mean opening | High to low fees | Share of fees | Mean fee per account | Chronological fees |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in summary["incidence"]:
        lines.append(
            f"| {row['quintile']} | {row['accounts']:,} | {usd(row['mean_opening_cents'])} | "
            f"{usd(row['h2l_fees_cents'])} | {row['share_of_h2l_pct']:.1f}% | "
            f"{usd(row['h2l_mean_fee_cents'])} | {usd(row['chrono_fees_cents'])} |"
        )
    line = summary["credit_line"]
    lines += [
        "",
        "## What the money costs",
        "",
        f"A {line['apr_pct']:.0f} percent annual line on the same negative closing balances would cost "
        f"{usd(line['interest_cents'])}. The per-item fees cost {usd(line['chrono_fees_cents'])} under "
        f"chronological order and {usd(line['h2l_fees_cents'])} under high to low, "
        f"{line['chrono_times_interest']:.1f} and {line['h2l_times_interest']:.1f} times the interest.",
        "",
        "| Order | Negative spells | Censored | Spells with a fee | Median days | Median fee as percent of deepest shortfall | Median annualized rate | p90 annualized rate |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key, name in (("high_to_low", "High to low"), ("chronological", "Chronological")):
        ep = summary["episodes"][key]
        lines.append(
            f"| {name} | {ep['episodes']:,} | {ep['censored']:,} | {ep['with_fee']:,} | {ep['median_days']} | "
            f"{ep['median_fee_to_depth_pct']:.1f}% | {ep['median_apr_pct']:,.0f}% | {ep['p90_apr_pct']:,.0f}% |"
        )
    inv = summary["invariants"]
    lines += [
        "",
        "## Invariants",
        "",
        f"- Max ledger imbalance across every policy and sweep: {inv['max_ledger_imbalance_cents']} cents.",
        f"- Posted plus returned debits equal presented debits on every policy: {inv['posted_plus_returned_match_presented']}.",
        f"- Credits identical across every policy: {inv['credits_identical_across_policies']}.",
        f"- Items that fail the posted-plus-returned identity: {inv['item_identity_breaks']}.",
        f"- Daily cap binds: {inv['cap_binds']} ({inv['cap_days_at_cap']:,} account-days at the cap under high to low).",
        "",
    ]
    return "\n".join(lines)
