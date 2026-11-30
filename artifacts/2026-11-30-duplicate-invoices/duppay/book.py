"""A synthetic accounts payable book with injected duplicate invoices.

Every invoice is a record an AP clerk could post and pay. Some invoices repeat:
a vendor resends one, a clerk re-keys one under a new number, or a fraudster
opens a supplier record on a real vendor's bank account and bills the same
amount. The generator knows which record is the duplicate, so recall is
measured against ground truth, not against a rule that assumes its own answer.

Money is integer cents. No network, no wall clock: all dates are offsets from
day zero, and the same seed returns the same book.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

HORIZON_DAYS = 180
DUPLICATE_RATE_BPS = 150
DUPLICATE_CLASSES = ("exact_resend", "rekeyed_number", "cross_supplier")

FIRST = [
    "Northwind", "Cobalt", "Meridian", "Halden", "Vantage", "Rowan", "Ardent",
    "Kestrel", "Lumen", "Oakline", "Palewood", "Quarry", "Sable", "Ternhill",
    "Umber", "Verano", "Westmere", "Yarrow", "Zephyr", "Ashby", "Bellamy",
    "Cedar", "Dunmore", "Elmwood",
]
SECOND = [
    "Components", "Logistics", "Systems", "Partners", "Industrial", "Supply",
    "Services", "Works", "Materials", "Packaging", "Engineering", "Freight",
    "Controls", "Fabrication", "Chemicals", "Print", "Optics", "Textiles",
    "Metals", "Utilities",
]
RECURRING_REFS = [
    "Monthly hosting and support",
    "Rent, unit 4",
    "Software subscription",
    "Waste collection",
    "Building service charge",
    "Telecom lease",
]
ONE_OFF_REFS = [
    "Goods received, batch {n}",
    "Repair order {n}",
    "Site visit {n}",
    "Consumables {n}",
    "Spare parts {n}",
]
CONTRACTOR_REFS = [
    "Consulting days {n}",
    "Contract engineering {n}",
    "Support hours {n}",
]
BEC_REF = "Updated remittance details"


@dataclass(frozen=True)
class Invoice:
    id: int
    supplier_id: int
    supplier_name: str
    bank_account: str
    number: str
    invoice_day: int
    received_day: int
    amount_cents: int
    po: str | None
    reference: str
    style: str
    is_fraud_supplier: bool = False


@dataclass
class Book:
    invoices: list[Invoice]
    duplicates: dict[int, tuple[int, str]]
    suppliers: list[dict] = field(default_factory=list)

    @property
    def total_cents(self) -> int:
        return sum(inv.amount_cents for inv in self.invoices)

    @property
    def duplicate_cents(self) -> int:
        return sum(self.invoices[i].amount_cents for i in self.duplicates)

    def class_totals(self) -> dict[str, int]:
        out = {name: 0 for name in DUPLICATE_CLASSES}
        for dup_id, (_orig, klass) in self.duplicates.items():
            out[klass] += self.invoices[dup_id].amount_cents
        return out


def _lognormal_cents(rng: random.Random, mu: float = 12.54, sigma: float = 0.85) -> int:
    value = rng.lognormvariate(mu, sigma)
    return max(2_500, min(4_000_000, int(round(value))))


def _supplier_names(rng: random.Random, count: int) -> list[str]:
    names: list[str] = []
    while len(names) < count:
        name = f"{rng.choice(FIRST)} {rng.choice(SECOND)} {rng.randrange(100, 999):03d}"
        if name not in names:
            names.append(name)
    return names


def generate_book(
    seed: int = 20261130,
    duplicate_rate_bps: int = DUPLICATE_RATE_BPS,
    supplier_count: int = 900,
) -> Book:
    """Build the book, inject duplicates, then shuffle before numbering ids.

    Ids are assigned after a shuffle so that a rule which breaks ties by id
    cannot accidentally know which record is the duplicate.
    """
    rng = random.Random(seed)
    names = _supplier_names(rng, supplier_count + 60)

    # 900 suppliers draw from 840 accounts, so about 60 share a bank account
    # with another supplier. Shared accounts are normal (parent and subsidiary,
    # shared service centre) and are the hard negatives for any bank keyed rule.
    account_pool = [f"ACCT-{n:06d}" for n in range(840)]
    rng.shuffle(account_pool)
    suppliers: list[dict] = []
    for i in range(supplier_count):
        style = "recurring" if rng.random() < 0.20 else (
            "contractor" if rng.random() < 0.31 else "one_off"
        )
        suppliers.append(
            {
                "id": i,
                "name": names[i],
                "bank": account_pool[i % len(account_pool)],
                "style": style,
                "fraud": False,
                # A standing bill keeps its wording every month.
                "ref": rng.choice(RECURRING_REFS) if style == "recurring" else None,
            }
        )

    invoices: list[Invoice] = []
    counter = 0

    def add(supplier: dict, day: int, amount: int, style: str, number: str | None = None,
            po: str | None = None, reference: str | None = None,
            invoice_day: int | None = None) -> Invoice:
        nonlocal counter
        received = min(HORIZON_DAYS - 1, day + rng.choice([0, 1, 1, 2, 3, 5]))
        inv_day = received if invoice_day is None else invoice_day
        if style == "recurring":
            ref = reference or supplier.get("ref") or rng.choice(RECURRING_REFS)
        elif style == "contractor":
            ref = reference or rng.choice(CONTRACTOR_REFS).format(n=rng.randrange(1, 99))
        else:
            ref = reference or rng.choice(ONE_OFF_REFS).format(n=rng.randrange(1, 999))
        inv = Invoice(
            id=-1,
            supplier_id=supplier["id"],
            supplier_name=supplier["name"],
            bank_account=supplier["bank"],
            number=number or f"INV-{supplier['id']:04d}-{counter:06d}",
            invoice_day=inv_day,
            received_day=received,
            amount_cents=amount,
            po=po,
            reference=ref,
            style=style,
            is_fraud_supplier=supplier["fraud"],
        )
        counter += 1
        return inv

    for sup in suppliers:
        style = sup["style"]
        if style == "recurring":
            base = _lognormal_cents(rng, mu=11.4, sigma=0.55)
            exact = rng.random() < 0.6
            for month in range(6):
                amount = base if exact else int(round(base * rng.uniform(0.97, 1.03)))
                po = f"PO-{sup['id']:04d}-9001" if rng.random() < 0.3 else None
                invoices.append(
                    add(sup, day=month * 30 + rng.randrange(1, 5), amount=amount,
                        style=style, po=po)
                )
        elif style == "contractor":
            for _ in range(rng.randint(5, 40)):
                po = f"PO-{sup['id']:04d}-{rng.randrange(1, 60):04d}" if rng.random() < 0.7 else None
                invoices.append(
                    add(sup, day=rng.randrange(HORIZON_DAYS), amount=_lognormal_cents(rng),
                        style=style, po=po)
                )
        else:
            for _ in range(rng.randint(12, 90)):
                po = f"PO-{sup['id']:04d}-{rng.randrange(1, 900):04d}" if rng.random() < 0.6 else None
                invoices.append(
                    add(sup, day=rng.randrange(HORIZON_DAYS), amount=_lognormal_cents(rng),
                        style=style, po=po)
                )

    # Fraudster supplier records sit on a real vendor's bank account. Each also
    # submits one or two ordinary invoices, so a rule that flags every payment to
    # a new supplier is flagging new suppliers, not duplicates.
    victims = [s for s in suppliers if s["style"] != "recurring"]
    rng.shuffle(victims)
    victim_ids: set[int] = set()
    fraud_bank: dict[str, list[dict]] = {}
    for i in range(60):
        victim = victims[i]
        fraud = {
            "id": supplier_count + i,
            "name": names[supplier_count + i],
            "bank": victim["bank"],
            "style": "one_off",
            "fraud": True,
        }
        suppliers.append(fraud)
        victim_ids.add(victim["id"])
        fraud_bank.setdefault(fraud["bank"], []).append(fraud)
        for k in range(rng.randint(1, 2)):
            invoices.append(
                add(fraud, day=rng.randrange(20, HORIZON_DAYS - 25),
                    amount=_lognormal_cents(rng), style="one_off",
                    reference=f"Goods received, batch {rng.randrange(1, 999)}")
            )

    # Only originals that leave room for a later record can seed a duplicate.
    target = max(1, len(invoices) * duplicate_rate_bps // 10_000)
    eligible = [inv for inv in invoices if inv.received_day <= HORIZON_DAYS - 26]
    cross_pool = [inv for inv in eligible if inv.supplier_id in victim_ids]
    common_pool = [inv for inv in eligible if inv.supplier_id not in victim_ids]
    n_cross = min(len(cross_pool), target * 20 // 100)
    n_exact = min(len(common_pool), target * 46 // 100)
    n_rekey = min(len(common_pool) - n_exact, target - n_cross - n_exact)
    picked = rng.sample(common_pool, n_exact + n_rekey)
    chosen = [(inv, "exact_resend") for inv in picked[:n_exact]]
    chosen += [(inv, "rekeyed_number") for inv in picked[n_exact:]]
    chosen += [(inv, "cross_supplier") for inv in rng.sample(cross_pool, n_cross)]

    dup_rows: list[tuple[Invoice, str]] = []  # (duplicate record, class)
    for original, klass in chosen:
        # Three in four duplicates arrive inside ten days. The rest arrive after
        # a month, which is the case a 30 day window on the rule cannot see.
        lag = rng.randint(1, 10) if rng.random() < 0.75 else rng.randint(35, 70)
        sup = next(s for s in suppliers if s["id"] == original.supplier_id)
        if klass == "exact_resend":
            dup = add(sup, day=original.received_day + lag,
                      amount=original.amount_cents, style=sup["style"],
                      number=original.number, po=original.po,
                      reference=original.reference,
                      invoice_day=original.invoice_day)
        elif klass == "rekeyed_number":
            dup = add(sup, day=original.received_day + lag,
                      amount=original.amount_cents, style=sup["style"],
                      number=f"INV-{sup['id']:04d}-9{counter:05d}",
                      po=original.po, reference=original.reference)
        else:
            candidates = fraud_bank.get(original.bank_account) or []
            if not candidates:
                continue
            fraud = rng.choice(candidates)
            dup = add(fraud, day=original.received_day + lag,
                      amount=original.amount_cents, style="one_off",
                      number=f"INV-{fraud['id']:04d}-8{counter:05d}",
                      reference=BEC_REF)
        dup_rows.append((dup, klass))
        invoices.append(dup)

    # Shuffle before numbering so an id tie break carries no information.
    rng.shuffle(invoices)
    old_to_new = {id(inv): i for i, inv in enumerate(invoices)}
    numbered = [
        Invoice(
            id=i, supplier_id=inv.supplier_id, supplier_name=inv.supplier_name,
            bank_account=inv.bank_account, number=inv.number,
            invoice_day=inv.invoice_day, received_day=inv.received_day,
            amount_cents=inv.amount_cents, po=inv.po, reference=inv.reference,
            style=inv.style, is_fraud_supplier=inv.is_fraud_supplier,
        )
        for i, inv in enumerate(invoices)
    ]
    duplicates: dict[int, tuple[int, str]] = {}
    for dup, klass in dup_rows:
        duplicates[old_to_new[id(dup)]] = (0, klass)

    # Find each duplicate's original: the same supplier and amount strictly
    # earlier in the book, preferring the record the generator copied.
    for dup_id, (_zero, klass) in list(duplicates.items()):
        dup = numbered[dup_id]
        prior = [
            inv for inv in numbered
            if inv.supplier_id == dup.supplier_id
            and inv.amount_cents == dup.amount_cents
            and inv.received_day < dup.received_day
            and inv.id != dup_id
        ]
        if klass == "cross_supplier":
            prior = [
                inv for inv in numbered
                if inv.bank_account == dup.bank_account
                and inv.amount_cents == dup.amount_cents
                and inv.received_day < dup.received_day
                and inv.id != dup_id
            ]
        if not prior:
            raise AssertionError(
                f"duplicate id {dup.id} class {klass} supplier {dup.supplier_id} "
                f"amount {dup.amount_cents} day {dup.received_day} has no original"
            )
        original = max(prior, key=lambda inv: inv.received_day)
        duplicates[dup_id] = (original.id, klass)

    return Book(invoices=numbered, duplicates=duplicates, suppliers=suppliers)
