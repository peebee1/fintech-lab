"""Candidate rules for duplicate invoices, scored on pairs, not on gut feel.

Five policies, cheapest first:

- ``number_only``: the same supplier bills the same invoice number twice.
- ``amount_30d``: the same supplier bills the same amount within 30 days.
- ``bank_amount_30d``: the same bank account is billed the same amount within
  30 days, which is the only cheap amount rule that can see a fraudster
  supplier record.
- ``bank_multi_payee``: every invoice on a bank account that carries more than
  one supplier record, which is the blunt version of a bank detail control.
- ``composite``: a weighted pair score over number, amount, date gap, reference
  text, shared bank account and the multi payee flag, with a threshold.

Every rule looks backwards only: the prior invoice must have arrived on an
earlier day, so a rule can never flag the first record of a pair. Scores are
integer basis points, so two runs produce identical output.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .book import Invoice

BPS = 10_000

W_NUMBER = 3_000
W_AMOUNT = 2_500
W_DAY = 1_500
W_REF = 1_000
W_BANK = 500
W_MULTI_PAYEE = 1_500
W_RECURRING = 2_500  # subtracted for a pair inside a standing monthly series

RULES = ("number_only", "amount_30d", "bank_amount_30d", "bank_multi_payee", "composite")


@dataclass(frozen=True)
class Flag:
    invoice_id: int
    rule: str
    score_bps: int
    prior_id: int | None


@dataclass(frozen=True)
class Scored:
    invoice_id: int
    score_bps: int
    prior_id: int


def _norm_number(value: str) -> str:
    text = "".join(ch for ch in value.upper() if ch.isalnum())
    return text[3:] if text.startswith("INV") else text


def ref_tokens(value: str) -> frozenset[str]:
    return frozenset(re.findall(r"[a-z]{3,}", value.lower()))


def _ref_similarity_bps(a: frozenset[str], b: frozenset[str]) -> int:
    if not a or not b:
        return 0
    return len(a & b) * BPS // len(a | b)


def _amount_score(gap_cents: int, amount_cents: int) -> int:
    if gap_cents == 0:
        return W_AMOUNT
    gap_bps = gap_cents * BPS // max(1, amount_cents)
    if gap_bps >= 200:
        return 0
    return W_AMOUNT * (200 - gap_bps) // 200


def _day_score(days: int) -> int:
    if days >= 45:
        return 0
    return W_DAY * (45 - days) // 45


def multi_payee_banks(book) -> set[str]:
    """Bank accounts that carry invoices from more than one supplier record."""
    seen: dict[str, set[int]] = {}
    for inv in book.invoices:
        seen.setdefault(inv.bank_account, set()).add(inv.supplier_id)
    return {bank for bank, ids in seen.items() if len(ids) > 1}


def pair_score(inv: Invoice, prior: Invoice, tokens_a: frozenset[str], tokens_b: frozenset[str],
               shared: set[str], prior_is_series: bool = False) -> int:
    """Score one invoice against one earlier invoice, integer basis points.

    ``prior_is_series`` is true when the earlier invoice is itself the second
    or later month of a standing bill, which is the only case where a monthly
    gap is evidence of a subscription rather than a duplicate. A single 30 day
    gap between two records is not enough: a re-sent invoice a month later
    looks exactly like that pair.
    """
    days = max(0, inv.received_day - prior.received_day)
    gap = abs(inv.amount_cents - prior.amount_cents)
    ref_sim = _ref_similarity_bps(tokens_a, tokens_b)
    score = 0
    if _norm_number(inv.number) == _norm_number(prior.number):
        score += W_NUMBER
    score += _amount_score(gap, inv.amount_cents)
    score += _day_score(days)
    score += W_REF * ref_sim // BPS
    if inv.bank_account == prior.bank_account:
        score += W_BANK
        if inv.bank_account in shared:
            score += W_MULTI_PAYEE
    monthly = days >= 25 and min(days % 30, 30 - days % 30) <= 5
    if (
        prior_is_series
        and inv.supplier_id == prior.supplier_id
        and gap * BPS <= 200 * max(1, inv.amount_cents)
        and monthly
        and ref_sim >= 5_000
    ):
        score -= W_RECURRING
    return max(0, min(BPS, score))


def score_pairs(book, window_days: int = 120) -> dict[int, Scored]:
    """Score every invoice against earlier candidates, keep the best pair."""
    shared = multi_payee_banks(book)
    by_number: dict[tuple[int, str], list[Invoice]] = {}
    by_supplier_amount: dict[tuple[int, int], list[Invoice]] = {}
    by_bank_amount: dict[tuple[str, int], list[Invoice]] = {}
    tokens = {inv.id: ref_tokens(inv.reference) for inv in book.invoices}
    best: dict[int, Scored] = {}
    series_cache: dict[int, bool] = {}

    def is_series(prior: Invoice) -> bool:
        """True if the earlier record is itself one month after a matching bill."""
        cached = series_cache.get(prior.id)
        if cached is not None:
            return cached
        rows = by_supplier_amount.get((prior.supplier_id, prior.amount_cents), [])
        found = any(25 <= prior.received_day - earlier.received_day <= 35 for earlier in rows)
        series_cache[prior.id] = found
        return found

    for inv in sorted(book.invoices, key=lambda i: (i.received_day, i.id)):
        candidates: dict[int, Invoice] = {}
        for prior in by_number.get((inv.supplier_id, _norm_number(inv.number)), []):
            if inv.received_day - prior.received_day <= window_days:
                candidates[prior.id] = prior
        for prior in by_supplier_amount.get((inv.supplier_id, inv.amount_cents), []):
            if inv.received_day - prior.received_day <= window_days:
                candidates[prior.id] = prior
        for prior in by_bank_amount.get((inv.bank_account, inv.amount_cents), []):
            if inv.received_day - prior.received_day <= window_days:
                candidates[prior.id] = prior

        top: Scored | None = None
        for prior in candidates.values():
            score = pair_score(
                inv, prior, tokens[inv.id], tokens[prior.id], shared, is_series(prior)
            )
            if top is None or score > top.score_bps:
                top = Scored(inv.id, score, prior.id)
        if top is not None:
            best[inv.id] = top

        by_number.setdefault((inv.supplier_id, _norm_number(inv.number)), []).append(inv)
        by_supplier_amount.setdefault((inv.supplier_id, inv.amount_cents), []).append(inv)
        by_bank_amount.setdefault((inv.bank_account, inv.amount_cents), []).append(inv)
    return best


def flags_for(book, rule: str, scored: dict[int, Scored], threshold_bps: int = 5_000) -> dict[int, Flag]:
    """Return invoice_id -> Flag for one rule, in one forward pass."""
    if rule == "composite":
        return {
            inv_id: Flag(inv_id, rule, row.score_bps, row.prior_id)
            for inv_id, row in scored.items()
            if row.score_bps >= threshold_bps
        }
    if rule == "bank_multi_payee":
        shared = multi_payee_banks(book)
        return {
            inv.id: Flag(inv.id, rule, 0, None)
            for inv in book.invoices
            if inv.bank_account in shared
        }

    out: dict[int, Flag] = {}
    index: dict[tuple, list[Invoice]] = {}
    window = None if rule == "number_only" else 30
    for inv in sorted(book.invoices, key=lambda i: (i.received_day, i.id)):
        if rule == "number_only":
            key: tuple = (inv.supplier_id, _norm_number(inv.number))
        elif rule == "amount_30d":
            key = (inv.supplier_id, inv.amount_cents)
        else:
            key = (inv.bank_account, inv.amount_cents)
        hit = None
        for prior in reversed(index.get(key, [])):
            if window is None or inv.received_day - prior.received_day <= window:
                hit = prior
                break
        if hit is not None:
            out[inv.id] = Flag(inv.id, rule, 0, hit.id)
        index.setdefault(key, []).append(inv)
    return out
