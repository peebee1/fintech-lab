"""Wash sale cost basis engine, plus seven variants that each break one rule.

IRC section 1091: a loss on the sale of stock is disallowed if substantially
identical stock is acquired within the 61 day window that runs 30 days before
and 30 days after the sale. The disallowed loss is added to the basis of the
replacement shares and the replacement share's holding period includes the
sold share's. Replacement inside an IRA is disallowed with no basis step up.

Conventions this engine pins, because the statute leaves them open:
  * lots are consumed first in, first out by acquisition day;
  * replacement acquisitions are consumed earliest first, one share per sold
    share, up to the number of shares sold;
  * a share acquired in the window that is itself sold in the same sale cannot
    replace itself;
  * long term means held 365 days or more at the sale.
"""

from __future__ import annotations

from dataclasses import dataclass

WINDOW_DAYS = 30
LONG_TERM_DAYS = 365
RATE_BP = 4080


@dataclass(frozen=True)
class Policy:
    name: str
    label: str
    enabled: bool = True
    window_before: int = WINDOW_DAYS
    window_after: int = WINDOW_DAYS
    whole_only: bool = False
    add_basis: bool = True
    tack: bool = True
    ira_rule: str = "permanent"
    ira_blind: bool = False


STATUTORY = Policy(
    "statutory",
    "Statutory: 61 day window, partial matching, basis step up, holding tack, IRA permanent",
)

POLICIES = (
    Policy("ignore", "No wash sale rule", enabled=False),
    Policy("forward_only", "Looks forward only, day 0 to day 30", window_before=0),
    Policy("whole_only", "Disallows only a full replacement", whole_only=True),
    Policy("ira_blind", "Sees the taxable account only", ira_blind=True),
    Policy("no_basis_add", "Disallows the loss, drops the basis step up", add_basis=False),
    Policy("no_tack", "Adds basis, does not tack the holding period", tack=False),
    Policy("ira_as_deferred", "IRA replacement treated as deferred basis", ira_rule="defer"),
    STATUTORY,
)


@dataclass
class Lot:
    id: int
    account: str
    day: int
    shares: int
    basis: int
    hold_start: int
    bump: int = 0
    used: int = 0


@dataclass
class Chunk:
    basis: int
    take: int
    gain: int
    long_term: bool
    hold_start: int
    acq_day: int
    bump_take: int = 0
    disallowed: int = 0
    matched: int = 0


@dataclass
class Tally:
    sales: int = 0
    loss_sales: int = 0
    shares_sold: int = 0
    disallowed_shares: int = 0
    realized_economic: int = 0
    disallowed: int = 0
    permanent: int = 0
    basis_added: int = 0
    dropped: int = 0
    recovered: int = 0
    detected_sales: int = 0
    label_sales: int = 0
    labeled_exact: int = 0
    label_share_diff: int = 0
    losses_allowed: int = 0
    gains: int = 0
    long_term: int = 0
    short_term: int = 0
    tack_flips: int = 0


def blank_classes(book) -> dict:
    return {
        name: {"sales": 0, "loss_sales": 0, "expected_shares": 0, "matched_shares": 0,
               "disallowed": 0, "detected": 0}
        for name in book.classes
    }


def _split_basis(lot: Lot, lots: list[Lot], take: int, loss_ps: int,
                 tack_start: int | None, seq: list[int]) -> None:
    """Move `take` shares out of `lot` as a new lot carrying the wash basis."""
    new_basis = lot.basis + loss_ps
    new_bump = lot.bump + loss_ps
    new_hold = lot.hold_start if tack_start is None else min(lot.hold_start, tack_start)
    if take == lot.shares and lot.used == 0:
        lot.basis, lot.bump, lot.hold_start = new_basis, new_bump, new_hold
        lot.used += take
        return
    lot.shares -= take
    seq[0] += 1
    lots.append(Lot(seq[0], lot.account, lot.day, take, new_basis, new_hold,
                    new_bump, used=take))


def _match(lots: list[Lot], sale, chunks: list[Chunk], policy: Policy, tally: Tally,
           seq: list[int]) -> int:
    loss_chunks = [c for c in chunks if c.gain < 0]
    if not loss_chunks:
        return 0
    lo = sale.day - policy.window_before
    hi = sale.day + policy.window_after
    cands: list[Lot] = []
    for lot in lots:
        if lot.account == "ira" and policy.ira_blind:
            continue
        if lo <= lot.day <= hi and lot.shares - lot.used > 0:
            cands.append(lot)
    cands.sort(key=lambda x: (x.day, x.id))
    if policy.whole_only and sum(l.shares - l.used for l in cands) < sale.shares:
        return 0
    pending = [[c, c.take] for c in loss_chunks]
    p = 0
    matched = 0
    for lot in cands:
        while lot.shares - lot.used > 0 and p < len(pending):
            chunk, need = pending[p]
            take = min(lot.shares - lot.used, need)
            loss_ps = chunk.basis - sale.price
            amount = loss_ps * take
            chunk.disallowed += amount
            chunk.matched += take
            matched += take
            if lot.account == "ira" and policy.ira_rule == "permanent":
                tally.permanent += amount
                lot.used += take
            elif policy.add_basis:
                tally.basis_added += amount
                _split_basis(lot, lots, take, loss_ps,
                             chunk.hold_start if policy.tack else None, seq)
            else:
                tally.dropped += amount
                lot.used += take
            pending[p][1] -= take
            if pending[p][1] == 0:
                p += 1
    return matched


def _sale(lots: list[Lot], sale, policy: Policy, tally: Tally, classes: dict,
          seq: list[int]) -> None:
    tally.sales += 1
    row = classes[sale.cls]
    row["sales"] += 1
    remaining = sale.shares
    chunks: list[Chunk] = []
    for lot in sorted((l for l in lots if l.account == "tax" and l.day <= sale.day
                       and l.shares > 0), key=lambda l: (l.day, l.id)):
        if remaining == 0:
            break
        take = min(lot.shares, remaining)
        lot.shares -= take
        remaining -= take
        chunks.append(Chunk(lot.basis, take, (sale.price - lot.basis) * take,
                            (sale.day - lot.hold_start) >= LONG_TERM_DAYS,
                            lot.hold_start, lot.day, lot.bump * take))
    if remaining:
        raise AssertionError(f"sale {sale.seq} sells more shares than held")
    tally.shares_sold += sale.shares
    tally.realized_economic += sum(c.gain + c.bump_take for c in chunks)
    is_loss = any(c.gain < 0 for c in chunks)
    if is_loss:
        tally.loss_sales += 1
        row["loss_sales"] += 1
    expected = min(sale.shares, sale.window_shares) if is_loss else 0
    if expected > 0:
        tally.label_sales += 1
    row["expected_shares"] += expected
    matched = 0
    if policy.enabled and is_loss:
        matched = _match(lots, sale, chunks, policy, tally, seq)
    disallowed = sum(c.disallowed for c in chunks)
    if disallowed > 0:
        tally.detected_sales += 1
        row["detected"] += 1
    tally.disallowed += disallowed
    tally.disallowed_shares += matched
    row["matched_shares"] += matched
    row["disallowed"] += disallowed
    if matched == expected:
        tally.labeled_exact += 1
    tally.label_share_diff += abs(matched - expected)
    tally.recovered += sum(c.bump_take for c in chunks)
    flipped = False
    for c in chunks:
        if (c.hold_start < c.acq_day
                and (sale.day - c.hold_start) >= LONG_TERM_DAYS
                and (sale.day - c.acq_day) < LONG_TERM_DAYS):
            flipped = True
        recognized = c.gain + c.disallowed
        if recognized < 0:
            tally.losses_allowed -= recognized
        else:
            tally.gains += recognized
        if c.long_term:
            tally.long_term += recognized
        else:
            tally.short_term += recognized
    tally.tack_flips += int(flipped)


def run(book, policy: Policy) -> dict:
    tally = Tally()
    classes = blank_classes(book)
    lots_by_key: dict[tuple[int, str], list[Lot]] = {}
    seq = [0]
    for t in book.trades:
        if t.side != "buy":
            continue
        seq[0] += 1
        lots_by_key.setdefault((t.taxpayer, t.sec), []).append(
            Lot(seq[0], t.account, t.day, t.shares, t.price, t.day))
    sales_by_key: dict[tuple[int, str], list] = {}
    for s in book.sales:
        sales_by_key.setdefault((s.taxpayer, s.sec), []).append(s)
    for key, sales in sales_by_key.items():
        lots = lots_by_key.get(key, [])
        for sale in sorted(sales, key=lambda x: (x.day, x.seq)):
            _sale(lots, sale, policy, tally, classes, seq)
    open_bump = sum(l.bump * l.shares for lots in lots_by_key.values() for l in lots)
    net = tally.long_term + tally.short_term
    tax = round(net * RATE_BP / 10_000)
    return {
        "policy": policy.name,
        "label": policy.label,
        "sales": tally.sales,
        "loss_sales": tally.loss_sales,
        "shares_sold": tally.shares_sold,
        "realized_economic": tally.realized_economic,
        "disallowed": tally.disallowed,
        "disallowed_shares": tally.disallowed_shares,
        "permanent": tally.permanent,
        "basis_added": tally.basis_added,
        "dropped": tally.dropped,
        "recovered": tally.recovered,
        "open_bump": open_bump,
        "detected_sales": tally.detected_sales,
        "label_sales": tally.label_sales,
        "labeled_exact": tally.labeled_exact,
        "label_share_diff": tally.label_share_diff,
        "losses_allowed": tally.losses_allowed,
        "gains": tally.gains,
        "long_term": tally.long_term,
        "short_term": tally.short_term,
        "net_taxable": net,
        "tax_cents": tax,
        "tack_flips": tally.tack_flips,
        "classes": classes,
    }
