"""Build the synthetic book: 1,100 vendors, 18,000 invoices, injected diversions.

Every row is labelled. Legit bank changes and fraudulent bank changes look identical
in the inbox, which is the point: the only difference a control can use is whether it
verified the change out of band.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace
from typing import Optional

from .model import Payment, Supplier, Theft

STEMS = (
    "north", "harbor", "summit", "river", "atlas", "iron", "cedar", "quantum", "pioneer",
    "bright", "stone", "clear", "east", "west", "nova", "delta", "granite", "hollow",
    "meridian", "orbit", "pine", "copper", "silver", "aurora", "cascade", "hudson", "linden",
    "marble", "nimbus", "onyx", "pacific", "quarry", "redwood", "sable", "tundra", "umber",
    "valley", "willow", "yarrow", "zephyr",
)
SECTORS = (
    "components", "logistics", "packaging", "supply", "systems", "industries", "laboratories",
    "materials", "services", "manufacturing", "print", "textiles", "chemicals", "tooling",
    "electronics", "plastics", "metals", "paper", "glass", "rubber", "fasteners", "coatings",
    "equipment", "parts", "products", "works", "group", "trading",
)
LEGAL = ("inc", "ltd", "llc", "gmbh", "co", "corp")
THIRD_PARTY_MAIL = ("gmail.com", "outlook.com", "secure-mail.net", "billing-desk.co")
FICTIONAL = (
    ("Apex Freight Partners", "apex-freight-partners.com"),
    ("Blue Ridge Consulting", "blueridge-consulting.net"),
    ("Cobalt Data Services", "cobalt-data.services"),
    ("Everline Industrial", "everline-industrial.com"),
    ("Fairmont Compliance", "fairmont-compliance.co"),
    ("Granite Bay Logistics", "granitebay-logistics.com"),
)
CLASSES = (
    ("lookalike_domain", 42),
    ("display_spoof", 24),
    ("compromised_mailbox", 36),
    ("new_payee", 18),
)
SPLITS = {
    "lookalike_domain": (1, 1, 2),
    "display_spoof": (1, 1, 1),
    "compromised_mailbox": (2, 2, 3),
    "new_payee": (1, 1, 1),
}


@dataclass(frozen=True)
class Book:
    seed: int
    horizon_days: int
    suppliers: tuple[Supplier, ...]
    payments: tuple[Payment, ...]
    thefts: tuple[Theft, ...]

    @property
    def supplier_by_id(self) -> dict[str, Supplier]:
        return {s.sid: s for s in self.suppliers}

    @property
    def known_domains(self) -> frozenset[str]:
        out = set()
        for s in self.suppliers:
            out.add(s.domain)
            if s.subsidiary_domain:
                out.add(s.subsidiary_domain)
        return frozenset(out)

    @property
    def fraud_value_cents(self) -> int:
        return sum(t.intended_cents for t in self.thefts)

    @property
    def legit_value_cents(self) -> int:
        return sum(p.amount_cents for p in self.payments if not p.is_fraud)

    @property
    def total_value_cents(self) -> int:
        return sum(p.amount_cents for p in self.payments)


def _lookalike(domain: str, known: set[str], rng: random.Random) -> str:
    stem, _, tld = domain.partition(".")
    ops = (
        lambda s: s.replace("-", ""),
        lambda s: s[:4] + "-" + s[4:] if len(s) > 5 else s + "-x",
        lambda s: s.replace("m", "rn", 1),
        lambda s: s.replace("rn", "m", 1),
        lambda s: s + "-billing",
    )
    for op in rng.sample(list(ops), len(ops)):
        candidate = f"{op(stem)}.{tld}"
        if candidate not in known and candidate != domain:
            return candidate
    suffix = "co" if tld == "com" else "com"
    return f"{stem}-pay.{suffix}"


def build_book(
    seed: int = 20261202,
    horizon_days: int = 180,
    supplier_count: int = 1100,
    invoices: int = 18000,
) -> Book:
    rng = random.Random(seed)
    per_day = invoices // horizon_days

    suppliers: list[Supplier] = []
    combos = [(a, b) for a in STEMS for b in SECTORS][:supplier_count]
    late = set(rng.sample(range(supplier_count), 160))
    for i, (stem, sector) in enumerate(combos):
        sid = f"S{i + 1:04d}"
        suppliers.append(
            Supplier(
                sid=sid,
                name=f"{stem.title()} {sector.title()}",
                domain=f"{stem}-{sector}.com",
                subsidiary_domain=f"{stem}-{sector}-eu.com" if i % 4 == 0 else None,
                portal_domain=f"{stem}-{sector}-ap.com" if i % 20 == 0 else None,
                account=f"ACCT-{4000 + i}",
                discount=i % 10 < 3,
                onboard_day=rng.randrange(0, 150) if i in late else 0,
                stale_phone=i % 20 == 0,
            )
        )

    by_id = {s.sid: s for s in suppliers}
    payments: list[Payment] = []
    # Vendors already on the master at day 0 are not first-time payees. Only the
    # vendors onboarded inside the window carry a first payment.
    paid: set[str] = {s.sid for s in suppliers if s.onboard_day == 0}

    for day in range(horizon_days):
        made = 0
        attempts = 0
        while made < per_day and attempts < per_day * 20:
            attempts += 1
            s = rng.choice(suppliers)
            if day < s.onboard_day:
                continue
            amount = int(rng.lognormvariate(math.log(480000), 0.85))
            amount = max(50_000, min(12_000_000, (amount // 100) * 100))
            use_portal = s.portal_domain is not None and rng.random() < 0.12
            use_sub = s.subsidiary_domain is not None and rng.random() < 0.18
            if use_portal:
                sender = s.portal_domain
            elif use_sub:
                sender = s.subsidiary_domain
            else:
                sender = s.domain
            name = s.name if rng.random() > 0.2 else f"{s.name} Accounts Payable"
            first = s.sid not in paid
            paid.add(s.sid)
            payments.append(
                Payment(
                    pid=f"P{len(payments) + 1:06d}",
                    supplier_id=s.sid,
                    payee_name=name,
                    sender_domain=sender or s.domain,
                    account=s.account,
                    amount_cents=amount,
                    issue_day=day,
                    scheduled_day=day + 10 if s.discount else day + 28,
                    due_day=day + 30,
                    discount_deadline=day + 10 if s.discount else None,
                    bank_changed=False,
                    days_since_bank_change=None,
                    first_payment=first,
                    urgent=False,
                    in_thread=True,
                    is_fraud=False,
                    fraud_class=None,
                    theft_id=None,
                    callback_catches=True,
                )
            )
            made += 1

    # Legit bank changes: 120 vendors change account, announced from their own domain.
    index: dict[str, list[int]] = {}
    for i, p in enumerate(payments):
        index.setdefault(p.supplier_id, []).append(i)
    eligible = [s for s in suppliers if s.onboard_day == 0]
    for _ in range(120):
        s = rng.choice(eligible)
        day = rng.randrange(0, horizon_days - 12)
        new_account = f"ACCT-{s.sid}-N{day}"
        for i in index.get(s.sid, []):
            p = payments[i]
            if day <= p.issue_day <= day + 10:
                payments[i] = replace(
                    p,
                    account=new_account,
                    bank_changed=True,
                    days_since_bank_change=p.issue_day - day,
                )

    # Injected diversions.
    known = {s.domain for s in suppliers} | {
        s.subsidiary_domain for s in suppliers if s.subsidiary_domain
    }
    thefts: list[Theft] = []
    fraud_rows: list[Payment] = []
    for cls, count in CLASSES:
        for _ in range(count):
            theft_id = f"T{len(thefts) + 1:02d}"
            victim = rng.choice(suppliers)
            intended = int(rng.lognormvariate(math.log(2_000_000), 0.5))
            intended = max(500_000, min(6_000_000, (intended // 100) * 100))
            splits = rng.choice(SPLITS[cls])
            day = rng.randrange(0, horizon_days - 5)
            if cls == "new_payee":
                name, domain = rng.choice(FICTIONAL)
                supplier_id = ""
                bank_changed, first = False, True
            else:
                name, domain = victim.name, victim.domain
                supplier_id = victim.sid
                bank_changed, first = True, False
            if cls == "lookalike_domain":
                domain = _lookalike(victim.domain, known, rng)
            elif cls == "display_spoof":
                domain = rng.choice(THIRD_PARTY_MAIL)
            base = intended // splits
            # The callback reaches the number on file unless that number is stale. A
            # first-time payee has no number on file, so one attempt in twenty lands
            # on a number the attacker supplied.
            catches = (not victim.stale_phone) if cls != "new_payee" else len(thefts) % 20 != 0
            for k in range(splits):
                amount = base if k < splits - 1 else intended - base * (splits - 1)
                fraud_rows.append(
                    Payment(
                        pid=f"P{len(payments) + len(fraud_rows) + 1:06d}",
                        supplier_id=supplier_id,
                        payee_name=name,
                        sender_domain=domain,
                        account=f"ACCT-F{len(thefts) + 1:03d}",
                        amount_cents=amount,
                        issue_day=day,
                        scheduled_day=day + 28,
                        due_day=day + 30,
                        discount_deadline=None,
                        bank_changed=bank_changed,
                        days_since_bank_change=0 if bank_changed else None,
                        first_payment=first,
                        urgent=rng.random() < 0.6,
                        in_thread=cls == "compromised_mailbox",
                        is_fraud=True,
                        fraud_class=cls,
                        theft_id=theft_id,
                        callback_catches=catches,
                    )
                )
            thefts.append(Theft(theft_id, cls, intended, splits))

    all_payments = tuple(payments + fraud_rows)
    return Book(
        seed=seed,
        horizon_days=horizon_days,
        suppliers=tuple(suppliers),
        payments=all_payments,
        thefts=tuple(thefts),
    )


def legal_name(name: str) -> str:
    """Normalize a vendor name for comparison, dropping legal suffixes."""

    parts = [
        chunk
        for chunk in "".join(c.lower() if c.isalnum() else " " for c in name).split()
        if chunk not in LEGAL
    ]
    return " ".join(parts)
