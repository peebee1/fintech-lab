"""Render results/summary.md from the bench summary."""

from __future__ import annotations


def dollars(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def signed(cents: int) -> str:
    return ("-" if cents < 0 else "+") + dollars(abs(cents))


def bp(value: int) -> str:
    return f"{value / 100:.1f}%"


def cell(cents: int, checks: int) -> str:
    return "-" if not checks else f"{dollars(cents)} ({checks:,})"


def table(header: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(lines)


def render_markdown(summary: dict) -> str:
    b, floor = summary["book"], summary["floor"]
    parts: list[str] = []
    add = parts.append

    add("# Wage garnishment withholding audit: generated results\n")
    add(f"Seed {summary['seed']}. Every number is produced by `python -m garnish.cli bench` "
        "and written to `results/summary.json`. The book is synthetic.\n")
    add("## Book\n")
    add("\n".join([
        f"- {b['workers']:,} workers, {b['weeks']} weekly paychecks, {b['checks']:,} checks.",
        f"- Gross pay {dollars(b['gross_cents'])}, disposable earnings {dollars(b['disposable_cents'])}, "
        f"take-home pay {dollars(b['net_cents'])}.",
        f"- Median weekly gross {dollars(b['median_gross_cents'])}, median disposable "
        f"{dollars(b['median_disposable_cents'])}.",
        f"- Median disposable earnings are {bp(b['median_disposable_share_bp'])} of gross; median "
        f"take-home pay is {bp(b['median_net_share_bp'])} of disposable earnings.",
        f"- {b['creditor_workers']} workers carry a consumer debt order ({b['creditor_orders']} orders), "
        f"{b['support_workers']} a support order ({b['support_orders']} orders), "
        f"{b['both_workers']} both. {b['multi_creditor_workers']} workers carry two consumer debt orders.",
        f"- Federal minimum wage {dollars(b['min_wage_cents'])} an hour, so the weekly floor is "
        f"{dollars(b['floor_cents'])} (30 times the wage).",
    ]) + "\n")

    add("## Policy ladder\n")
    add("Each policy is scored on the statutory order schedule, so only the rule differs.\n")
    add(table(
        ["Policy", "Withheld", "Support", "Creditor", "Net vs statutory"],
        [[p["label"], dollars(p["withheld_cents"]), dollars(p["support_cents"]),
          dollars(p["creditor_cents"]),
          "ground truth" if p["audit"] is None else signed(p["audit"]["net_difference_cents"])]
         for p in summary["policies"]],
    ) + "\n")

    add("### Error direction\n")
    add("Parentheses are paychecks. Short means less than the statutory engine. Over means more than "
        "the statutory maximum.\n")
    add(table(
        ["Policy", "Support short", "Support over", "Creditor over", "Creditor short"],
        [[p["label"]] + (["-", "-", "-", "-"] if p["audit"] is None else [
            cell(p["audit"]["support_under_cents"], p["audit"]["support_under_checks"]),
            cell(p["audit"]["support_over_cents"], p["audit"]["support_over_checks"]),
            cell(p["audit"]["creditor_over_cents"], p["audit"]["creditor_over_checks"]),
            cell(p["audit"]["creditor_under_cents"], p["audit"]["creditor_under_checks"]),
        ]) for p in summary["policies"]],
    ) + "\n")
    add("Workers touched: " + "; ".join(
        f"{p['policy']} over {p['audit']['workers_over']}, short {p['audit']['workers_under']}"
        for p in summary["policies"] if p["audit"] is not None) + ".\n")

    add("### Worst single check\n")
    worst_rows = []
    for p in summary["policies"]:
        a = p["audit"]
        if a is None:
            continue
        for direction, key in (("over", "worst_over"), ("short", "worst_under")):
            w = a.get(key)
            if w:
                worst_rows.append([p["policy"], direction, w["worker"], w["week"],
                                   dollars(w["policy_withheld_cents"]),
                                   dollars(w["statutory_withheld_cents"]), dollars(w["cents"])])
    add(table(["Policy", "Direction", "Worker", "Week", "Policy withheld", "Statutory withheld",
               "Difference"], worst_rows) + "\n")

    add("## The floor\n")
    add(f"At a {dollars(b['min_wage_cents'])} minimum wage the floor is {dollars(floor['floor_cents'])}; "
        f"25 percent binds from {dollars(floor['partial_upper_cents'])} of disposable earnings upward.\n")
    labels = {"exempt": "At or below the floor", "partial": "Floor to 4/3 of the floor",
              "cap": "4/3 of the floor and above"}
    add(table(
        ["Disposable band", "Checks", "Workers", "Creditor requested", "Statutory withheld",
         "With no floor"],
        [[labels[name], floor[name]["checks"], floor[name]["workers"],
          dollars(floor[name]["requested_cents"]), dollars(floor[name]["withheld_cents"]),
          dollars(floor[name]["no_floor_cents"])] for name in ("exempt", "partial", "cap")],
    ) + "\n")
    saved = sum(floor[n]["no_floor_cents"] - floor[n]["withheld_cents"] for n in ("exempt", "partial", "cap"))
    add(f"The floor removes {dollars(saved)} of statutory creditor withholding across "
        f"{floor['exempt']['checks'] + floor['partial']['checks']:,} paychecks.\n")
    add(table(
        ["Minimum wage", "Floor", "Fully exempt checks", "Partial checks", "Creditor withheld",
         "With no floor"],
        [[dollars(r["min_wage_cents"]), dollars(r["floor_cents"]), r["exempt_checks"],
          r["partial_checks"], dollars(r["creditor_withheld_cents"]),
          dollars(r["creditor_no_floor_cents"])] for r in summary["floor_sweep"]],
    ) + "\n")

    s = summary["support"]
    add("## Support orders\n")
    add(f"{s['workers']} workers, {s['checks']:,} paychecks, {dollars(s['requested_cents'])} requested, "
        f"{dollars(s['withheld_cents'])} withheld at the statutory caps.\n")
    add(table(["Cap", "Workers"], [[f"{tier} percent", n] for tier, n in s["cap_workers"].items()]) + "\n")
    binds = s["cap_binds"]
    add(f"The tier cap binds on {binds['checks']:,} paychecks: {dollars(binds['requested_cents'])} requested, "
        f"{dollars(binds['withheld_cents'])} withheld, {dollars(binds['short_cents'])} above the cap. "
        f"The highest support withholding is {bp(s['max_share_bp'])} of disposable earnings.\n")

    st = summary["stacking"]
    add("## Both orders on one worker\n")
    add(f"{st['checks']} paychecks across {st['workers']} workers carry a support order and a consumer "
        f"debt order together.\n")
    add("\n".join([
        f"- Mean combined withholding: {bp(st['mean_share_bp'])} of disposable earnings.",
        f"- Maximum combined withholding: {bp(st['max_share_bp'])} of disposable earnings.",
        f"- Paychecks above 50 percent: {st['over_50_checks']}; above 60 percent: "
        f"{st['over_60_checks']}; above 65 percent: {st['over_65_checks']}; above 75 percent: "
        f"{st['over_75_checks']}.",
        f"- Withheld on those paychecks: {dollars(st['withheld_cents'])}, of which "
        f"{dollars(st['support_cents'])} support and {dollars(st['creditor_cents'])} consumer debt.",
    ]) + "\n")

    c = summary["creditor_cap"]
    add("## The 25 percent creditor cap\n")
    add(f"Consumer debt orders ask for {dollars(c['requested_cents'])}. The statutory engine withholds "
        f"{dollars(c['withheld_cents'])}, blocking {dollars(c['blocked_cents'])} on "
        f"{c['binding_checks']:,} paychecks where the request exceeded the headroom.\n")
    add(table(
        ["Creditor cap", "Creditor withheld", "Highest combined share", "Paychecks over 50 percent"],
        [[f"{r['cap_bps'] / 100:.0f} percent", dollars(r["creditor_withheld_cents"]),
          bp(r["max_share_bp"]), r["over_50_checks"]] for r in summary["cap_sweep"]],
    ) + "\n")

    m = summary["multi_creditor"]
    add("## Two consumer debt orders\n")
    add(f"{m['checks']} paychecks across {m['workers']} workers carry two consumer debt orders; "
        f"{m['headroom_binding_checks']} hit the aggregate headroom. Capping each order separately "
        f"instead of in aggregate over-withholds {dollars(m['per_order_extra_cents'])}.\n")

    add("## Invariants and binding controls\n")
    add("\n".join(
        [f"- {key}: {value}" for key, value in summary["invariants"].items()]
        + [f"- {key}: {value}" for key, value in summary["binds"].items()]
    ) + "\n")
    return "\n".join(parts)
