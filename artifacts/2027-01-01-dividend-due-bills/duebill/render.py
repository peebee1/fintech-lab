"""Markdown rendering of the bench summary."""

from __future__ import annotations


def dollars(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"


def pct(part: int, whole: int) -> str:
    if not whole:
        return "0.00"
    return f"{100 * part / whole:.2f}"


def render_markdown(summary: dict) -> str:
    book = summary["book"]
    declared = summary["declared_cents"]
    bills = summary["due_bills"]
    lines = []
    lines.append("# Dividend due bills: the register pays the seller, the contract pays the buyer")
    lines.append("")
    lines.append(
        f"{book['holders']} synthetic holders, {book['trades']:,} trades, "
        f"{book['failed_trades']:,} failed deliveries ({100 * book['fail_rate']:.1f} percent), "
        f"{book['dividends']} quarterly dividends worth {dollars(declared)}."
    )
    lines.append("")
    lines.append("## Policies")
    lines.append("")
    lines.append("| Policy | Misallocated | Share of dividend | Wrong recipients | Holder-events | Worst recipient | Cash advanced |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for row in summary["policies"]:
        lines.append(
            f"| {row['policy']} | {dollars(row['misallocated_cents'])} | "
            f"{row['misallocated_bp']} bp | {row['wrong_recipients']} | "
            f"{row['wrong_holder_events']} | {dollars(row['worst_recipient_cents'])} | "
            f"{dollars(row['cash_advanced_cents'])} |"
        )
    lines.append("")
    lines.append("## Due bill ledger")
    lines.append("")
    lines.append(f"- Failed cum-dividend deliveries crossing a record date: {bills['obligations']:,}")
    lines.append(f"- Gross due bills: {dollars(bills['gross_cents'])} ({pct(bills['gross_cents'], declared)} percent of the dividend)")
    lines.append(f"- Net payments after per-holder netting: {bills['net_payments']:,}")
    lines.append(f"- Net dollars moved: {dollars(bills['net_cents'])}, saving {dollars(bills['netting_saving_cents'])}")
    lines.append("")
    lines.append("## Per dividend")
    lines.append("")
    lines.append("| Event | Ex-date | Record | DPS | Declared | Due bills | Register only | Night before | T+2 entitlement | Holders paid wrongly (reg) | (night) |")
    lines.append("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for e in summary["events"]:
        lines.append(
            f"| {e['event']} | {e['ex_date']} | {e['record_date']} | "
            f"{e['dps_cents'] / 100:.2f} | {dollars(e['declared_cents'])} | "
            f"{dollars(e['due_bill_cents'])} ({e['due_bill_count']}) | "
            f"{dollars(e['register_only_cents'])} | {dollars(e['night_before_cents'])} | "
            f"{dollars(e['t2_entitlement_cents'])} | "
            f"{e['register_only_holders']} | {e['night_before_holders']} |"
        )
    lines.append("")
    lines.append("## Fail rate sweep")
    lines.append("")
    lines.append("| Fail rate | Trades | Failed | Due bills | Register only | Night before | T+2 entitlement | Due bill register | Identity breaks |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in summary["sweep"]:
        lines.append(
            f"| {s['fail_rate']:.2f} | {s['trades']:,} | {s['failed_trades']:,} | "
            f"{dollars(s['due_bill_cents'])} ({s['due_bill_count']}) | "
            f"{dollars(s['register_only_cents'])} | {dollars(s['night_before_cents'])} | "
            f"{dollars(s['t2_entitlement_cents'])} | "
            f"{dollars(s['due_bill_register_cents'])} | {s['identity_breaks']} |"
        )
    lines.append("")
    lines.append("## Invariants")
    lines.append("")
    for key, value in sorted(summary["invariants"].items()):
        lines.append(f"- {key}: {value}")
    lines.append("")
    return "\n".join(lines)
