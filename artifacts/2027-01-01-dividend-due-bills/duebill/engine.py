"""Dividend entitlement engines on a T+1 register.

Under FINRA Rule 11140(b)(1) as amended for T+1 (effective May 28, 2024), the
ex-dividend date of an ordinary cash dividend is the record date. A trade one
business day before the record date is cum-dividend and settles on the record
date itself; a trade on the record date is ex-dividend and settles the day
after. So:

    contract entitlement  owned shares after every trade through record_day - 1
    register              settled shares after every delivery through record_day
    due bill              a cum-dividend delivery that settles after record_day:
                          the register pays the seller, the buyer holds the claim

Five ways a paying agent can pay the dividend:

    register_only      pay the register (settled through the record date)
    night_before       pay positions settled through the day before the record
                       date: the T+2 habit, and it drops every last cum-day trade
    t2_entitlement     read the ex-date as the day before the record date and
                       pay ownership through record_day - 2
    trade_date         pay the contract entitlement directly from the trade book
    due_bill_register  pay the register and book a due bill for every failed
                       delivery that crosses the record date

Every policy is scored against the contract entitlement, in cents and in
recipients paid wrongly.
"""

from __future__ import annotations

from .book import Book, Dividend

POLICIES = (
    "register_only",
    "night_before",
    "t2_entitlement",
    "trade_date",
    "due_bill_register",
)


def owned_positions(book: Book, last_cum_day: int) -> list[int]:
    """Owned shares after every trade through last_cum_day."""
    pos = list(book.opening)
    for t in book.trades:
        if t.day > last_cum_day:
            break
        pos[t.seller] -= t.qty
        pos[t.buyer] += t.qty
    return pos


def settled_positions(book: Book, cutoff: int) -> list[int]:
    """Settled positions after every delivery with settlement day <= cutoff."""
    pos = list(book.opening)
    for t in book.trades:
        if t.settle_day <= cutoff:
            pos[t.seller] -= t.qty
            pos[t.buyer] += t.qty
    return pos


def entitled_positions(book: Book, event: Dividend) -> list[int]:
    """Contract entitlement: cum-dividend trades run through record_day - 1."""
    return owned_positions(book, event.record_day - 1)


def crossing_trades(book: Book, event: Dividend) -> list:
    """Cum-dividend trades whose delivery lands after the record date."""
    return [
        t for t in book.trades
        if t.day <= event.record_day - 1 and t.settle_day > event.record_day
    ]


def mismatch(positions: list[int], entitled: list[int], dps: int) -> dict:
    """Dollars paid to and withheld from holders who are not entitled."""
    over_sh = under_sh = 0
    over_holders = under_holders = 0
    over: list[int] = []
    under: list[int] = []
    for h, (p, e) in enumerate(zip(positions, entitled)):
        delta = p - e
        if delta > 0:
            over_sh += delta
            over_holders += 1
            over.append(h)
        elif delta < 0:
            under_sh -= delta
            under_holders += 1
            under.append(h)
    return {
        "over_cents": over_sh * dps,
        "under_cents": under_sh * dps,
        "over_holders": over_holders,
        "under_holders": under_holders,
        "over_ids": over,
        "under_ids": under,
        "worst_recipient_cents": max(
            (abs(p - e) for p, e in zip(positions, entitled)), default=0
        ) * dps,
    }


def event_report(book: Book, event: Dividend) -> dict:
    """Score every policy on one dividend event."""
    dps = event.dps_cents
    entitled = entitled_positions(book, event)
    register = settled_positions(book, event.record_day)
    night_before = settled_positions(book, event.record_day - 1)
    t2 = owned_positions(book, event.record_day - 2)

    crossing = crossing_trades(book, event)
    receivable = [0] * book.holders
    payable = [0] * book.holders
    gross_qty = 0
    for t in crossing:
        receivable[t.buyer] += t.qty
        payable[t.seller] += t.qty
        gross_qty += t.qty
    after_due_bills = [
        r + receivable[h] - payable[h] for h, r in enumerate(register)
    ]
    net_qty = [receivable[h] - payable[h] for h in range(book.holders)]
    netting_payments = sum(1 for x in net_qty if x > 0)
    netting_qty = sum(x for x in net_qty if x > 0)
    last_cum_qty = sum(t.qty for t in book.trades if t.day == event.record_day - 1)

    positions = {
        "register_only": register,
        "night_before": night_before,
        "t2_entitlement": t2,
        "trade_date": entitled,
        "due_bill_register": after_due_bills,
    }
    scored = {}
    for name in POLICIES:
        m = mismatch(positions[name], entitled, dps)
        scored[name] = {
            "misallocated_cents": m["over_cents"],
            "over_cents": m["over_cents"],
            "under_cents": m["under_cents"],
            "over_holders": m["over_holders"],
            "under_holders": m["under_holders"],
            "worst_recipient_cents": m["worst_recipient_cents"],
            "over_ids": m["over_ids"],
            "under_ids": m["under_ids"],
            "paid_cents": sum(positions[name]) * dps,
        }

    identity_breaks = sum(
        1 for h in range(book.holders)
        if entitled[h] != register[h] + receivable[h] - payable[h]
    )
    return {
        "event": event.index,
        "ex_day": event.ex_day,
        "record_day": event.record_day,
        "payable_day": event.payable_day,
        "ex_date": book.calendar[event.ex_day].isoformat(),
        "record_date": book.calendar[event.record_day].isoformat(),
        "payable_date": book.calendar[event.payable_day].isoformat(),
        "dps_cents": dps,
        "declared_cents": book.shares * dps,
        "last_cum_day_qty": last_cum_qty,
        "due_bill_count": len(crossing),
        "due_bill_cents": gross_qty * dps,
        "due_bill_shares": gross_qty,
        "netting_payments": netting_payments,
        "netting_cents": netting_qty * dps,
        "netting_saving_cents": (gross_qty - netting_qty) * dps,
        "policies": scored,
        "identity_breaks": identity_breaks,
        "entitled_sum": sum(entitled),
        "register_sum": sum(register),
    }


def run_all(book: Book) -> dict:
    """Run every policy over every dividend and aggregate."""
    details = [event_report(book, e) for e in book.dividends]

    totals = {}
    for name in POLICIES:
        misallocated = sum(d["policies"][name]["misallocated_cents"] for d in details)
        holder_events = sum(
            d["policies"][name]["over_holders"] + d["policies"][name]["under_holders"]
            for d in details
        )
        recipients: set[int] = set()
        for d in details:
            recipients.update(d["policies"][name]["over_ids"])
            recipients.update(d["policies"][name]["under_ids"])
        totals[name] = {
            "policy": name,
            "misallocated_cents": misallocated,
            "wrong_recipients": len(recipients),
            "wrong_holder_events": holder_events,
            "worst_recipient_cents": max(
                (d["policies"][name]["worst_recipient_cents"] for d in details),
                default=0,
            ),
            "payment_events": sum(
                1 for d in details
                if d["policies"][name]["misallocated_cents"] > 0
            ),
        }
    totals["trade_date"]["cash_advanced_cents"] = sum(
        d["due_bill_cents"] for d in details
    )
    for name in POLICIES:
        totals[name].setdefault("cash_advanced_cents", 0)

    declared = sum(d["declared_cents"] for d in details)
    invariants = {
        "share_conservation_breaks": sum(
            1 for d in details
            if d["entitled_sum"] != book.shares or d["register_sum"] != book.shares
        ),
        "due_bill_identity_breaks": sum(d["identity_breaks"] for d in details),
        "paid_conservation_breaks": sum(
            1 for d in details for name in POLICIES
            if d["policies"][name]["paid_cents"] != d["declared_cents"]
        ),
        "over_under_breaks": sum(
            1 for d in details for name in POLICIES
            if d["policies"][name]["over_cents"] != d["policies"][name]["under_cents"]
        ),
        "non_failed_crossing_trades": sum(
            1 for t in book.trades
            if not t.failed and any(
                t.day <= e.record_day - 1 and t.settle_day > e.record_day
                for e in book.dividends
            )
        ),
        "due_bill_register_residual_cents": totals["due_bill_register"]["misallocated_cents"],
        "trade_date_residual_cents": totals["trade_date"]["misallocated_cents"],
    }

    return {
        "events": details,
        "policy_totals": totals,
        "declared_cents": declared,
        "due_bills": {
            "obligations": sum(d["due_bill_count"] for d in details),
            "gross_cents": sum(d["due_bill_cents"] for d in details),
            "net_payments": sum(d["netting_payments"] for d in details),
            "net_cents": sum(d["netting_cents"] for d in details),
            "netting_saving_cents": sum(d["netting_saving_cents"] for d in details),
        },
        "invariants": invariants,
    }
