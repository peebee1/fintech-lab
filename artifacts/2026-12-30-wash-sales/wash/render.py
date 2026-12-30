"""Render results/summary.md from the bench summary."""

from __future__ import annotations

CLASS_NAMES = ("wait", "same_day", "partial", "late", "ira", "prior", "drip")


def dollars(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def signed(cents: int) -> str:
    return ("-" if cents < 0 else "+") + dollars(abs(cents))


def pct(bp: int) -> str:
    return f"{bp / 100:.2f}%"


def table(header: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(lines)


def render_markdown(summary: dict) -> str:
    b = summary["book"]
    rows = summary["policies"]
    by = {r["policy"]: r for r in rows}
    stat, ignore = by["statutory"], by["ignore"]
    parts: list[str] = []
    add = parts.append

    add("# Wash sale cost basis audit: generated results\n")
    add(f"Seed {summary['seed']}. Every number is produced by "
        "`python -m wash.cli bench` and written to `results/summary.json`. "
        "The book is synthetic.\n")

    add("## Book\n")
    add("\n".join([
        f"- {b['taxpayers']:,} taxpayers, {b['securities']} synthetic securities, "
        f"{b['days']} business days ({b['start']} to {b['end']}).",
        f"- {b['trades']:,} trades: {b['buys']:,} buys, {b['sells']:,} sells, "
        f"{b['shares_sold']:,} shares sold for {dollars(b['sell_value_cents'])}.",
        f"- Unadjusted realized losses {dollars(b['loss_cents'])} on {b['loss_sales']:,} loss sales; "
        f"gains {dollars(b['gain_cents'])}.",
        f"- Original sale classes placed by the generator: "
        + ", ".join(f"{k} {v['sales']}" for k, v in b["classes"].items())
        + ".",
    ]) + "\n")

    add("## Policy ladder\n")
    add(f"Flat {pct(summary['rate_bp'])} rate on net realized result. Actual sales, "
        "net realized and tax over the three years.\n")
    add(table(
        ["Policy", "Disallowed", "Permanent", "Basis dropped", "Sales flagged",
         "Net taxable", "Tax", "Extra tax vs statutory"],
        [[r["label"], dollars(r["disallowed"]), dollars(r["permanent"]), dollars(r["dropped"]),
          f"{r['detected_sales']:,}", dollars(r["net_taxable"]), dollars(r["tax_cents"]),
          "-" if r["policy"] == "statutory" else signed(r["extra_tax_cents"])]
         for r in rows],
    ) + "\n")

    add("## Where the disallowed loss comes from\n")
    add("Statutory engine, by injected replacement class.\n")
    add(table(
        ["Class", "Sales", "Loss sales", "Replacement shares", "Matched shares",
         "Disallowed", "Share of disallowed", "Sales flagged"],
        [[c["cls"], f"{c['sales']:,}", f"{c['loss_sales']:,}", f"{c['expected_shares']:,}",
          f"{c['matched_shares']:,}", dollars(c["disallowed"]), pct(c["share_bp"]),
          f"{c['detected']:,}"]
         for c in summary["classes"]],
    ) + "\n")

    add("## Where the disallowed loss goes\n")
    add(table(
        ["Bucket", "Dollars", "Note"],
        [
            ["Added to replacement basis", dollars(stat["basis_added"]),
             "deferred, not lost"],
            ["Recovered by later sales in the horizon", dollars(stat["recovered"]),
             "higher basis reduces a later gain"],
            ["Sitting in open lots at the end", dollars(stat["open_bump"]),
             "deferred past the horizon"],
            ["Permanently disallowed in an IRA", dollars(stat["permanent"]),
             "no basis step up, never deductible"],
            ["Total disallowed", dollars(stat["disallowed"]),
             "basis added plus permanent"],
        ],
    ) + "\n")
    add(f"Check: basis added {dollars(stat['basis_added'])} equals recovered "
        f"{dollars(stat['recovered'])} plus open {dollars(stat['open_bump'])}; "
        f"basis added plus permanent equals disallowed.\n")

    add("## Where each broken rule lands\n")
    add("The class each policy's broken rule exists for, statutory against the policy. "
        "Each policy keeps its own lot ledger, so a policy that allows more loss also carries "
        "a lower basis on later lots; every other class differs by a path effect, not by "
        "the rule, and the totals in the ladder include that effect.\n")
    broken = [
        ("forward_only", "prior and reinvestment window", ("prior", "drip")),
        ("whole_only", "partial replacement", ("partial",)),
        ("ira_blind", "replacement inside an IRA", ("ira",)),
    ]
    lines = []
    for name, rule, names in broken:
        r = by[name]
        for cls_name in names:
            lines.append([r["label"], rule, cls_name,
                          dollars(stat["classes"][cls_name]["disallowed"]),
                          dollars(r["classes"][cls_name]["disallowed"]),
                          f"{r['classes'][cls_name]['detected']:,} of "
                          f"{stat['classes'][cls_name]['detected']:,} sales flagged"])
    add(table(["Policy", "Rule it breaks", "Class", "Statutory", "Policy", "Detection"], lines) + "\n")
    biggest = max(
        ((stat["classes"][c]["disallowed"] - by["forward_only"]["classes"][c]["disallowed"], c)
         for c in CLASS_NAMES[1:] if c not in ("prior", "drip")),
    )
    add(f"Largest path effect: forward only differs from statutory by {dollars(biggest[0])} on the "
        f"{biggest[1]} class, which its rule handles the same way.\n")

    add("## Reconciliation\n")
    add(table(
        ["Measure", "Dollars"],
        [
            ["Net taxable with no wash rule", dollars(ignore["net_taxable"])],
            ["Net taxable under the statutory engine", dollars(stat["net_taxable"])],
            ["Difference", dollars(stat["net_taxable"] - ignore["net_taxable"])],
            ["Open deferred plus permanent", dollars(stat["open_bump"] + stat["permanent"])],
            ["Tax on the difference at 40.8%",
             dollars(round(summary["rate_bp"] * (stat["net_taxable"] - ignore["net_taxable"]) / 10_000))],
        ],
    ) + "\n")

    add("## Holding period tack\n")
    add(table(
        ["Policy", "Net long-term", "Net short-term", "Sales reclassified"],
        [[r["label"], dollars(r["long_term"]), dollars(r["short_term"]),
          f"{r['tack_flips']:,}"]
         for r in rows if r["policy"] in ("no_tack", "statutory")],
    ) + "\n")
    moved = abs(by["no_tack"]["short_term"] - stat["short_term"])
    add(f"The tack moves {dollars(moved)} of net result from the short-term column "
        f"into the long-term column, across {stat['tack_flips']:,} sales. This bench "
        "applies one flat rate, so it reports the classification shift and does not "
        "price the rate difference.\n")

    add("## Invariants and controls\n")
    inv, binds = summary["invariants"], summary["binds"]
    add("\n".join([
        f"- Policy runs {inv['policy_runs']}. Disallowed identity breaks "
        f"{inv['disallowed_identity_breaks']}, basis identity breaks "
        f"{inv['basis_identity_breaks']}, economic realized total mismatches "
        f"{inv['realized_total_mismatch']}, book P&L mismatches {inv['book_pnl_mismatch']}.",
        f"- Sale label mismatches: {inv['label_share_breaks']} of "
        f"{stat['sales']:,} sales (matched shares equal injected window shares).",
        f"- Net taxable reconciliation breaks: {inv['reconciliation_breaks']}.",
        f"- Controls that bit: {binds['detected_sales']:,} sales flagged of "
        f"{binds['label_sales']:,} labelled; prior window {dollars(binds['prior_disallowed'])}, "
        f"dividend reinvestment {dollars(binds['drip_disallowed'])}, partial "
        f"{dollars(binds['partial_disallowed'])}, IRA permanent {dollars(binds['ira_permanent'])}; "
        f"{binds['tack_flips']:,} sales reclassified by the tack; "
        f"{dollars(binds['recovered_cents'])} recovered and "
        f"{dollars(binds['open_bump_cents'])} open.",
        f"- Policy misses binding: forward only disallows "
        f"{dollars(binds['forward_prior_disallowed'])} of the prior class and "
        f"{dollars(binds['forward_drip_disallowed'])} of the reinvestment class; "
        f"whole replacement only disallows {dollars(binds['whole_partial_disallowed'])} "
        f"of the partial class; taxable only disallows "
        f"{dollars(binds['ira_blind_ira_disallowed'])} of the IRA class; no basis step up "
        f"drops {dollars(binds['no_basis_dropped'])}.",
    ]) + "\n")
    return "\n".join(parts)
