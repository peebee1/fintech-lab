"""Deterministic synthetic alert book.

Everything here is generated from a seed. There is no network, no wall clock and
no real account: the amounts, scores and labels are synthetic and labelled as
such in the README.
"""

from __future__ import annotations

import math
import random
from typing import Dict, List

from .model import CLASSES, Alert

DEFAULT_SEED = 41
DEFAULT_DAYS = 120
DEFAULT_PER_DAY = 60


def _weekday_load(day: int) -> float:
    """Alerts follow the payment week. Day 0 is a Monday."""
    return 1.0 if day % 7 < 5 else 0.45


def _class_draw(rng: random.Random) -> str:
    roll = rng.random()
    acc = 0.0
    for name, spec in CLASSES.items():
        acc += spec["share"]
        if roll <= acc:
            return name
    return "structuring"


def _score(rng: random.Random, klass: str, suspicious: bool) -> float:
    """A tempered model score.

    Suspicious alerts skew high and clean alerts skew low, with overlap, so no
    ordering can separate them. A score of 0.9 is evidence, not proof.
    """
    if suspicious:
        base = rng.betavariate(5.0, 2.2)
    else:
        base = rng.betavariate(2.0, 5.0)
    shift = {"payment_hold": 0.10, "mule_network": 0.06, "geo_anomaly": 0.0,
             "velocity": -0.02, "structuring": 0.0}[klass]
    value = base + shift + rng.normalvariate(0.0, 0.06)
    return round(min(0.999, max(0.001, value)), 4)


def _review_minutes(rng: random.Random, klass: str) -> int:
    spec = CLASSES[klass]
    value = spec["review"] * math.exp(rng.normalvariate(0.0, 0.28))
    return int(min(150, max(6, round(value))))


def _arrivals(rng: random.Random, days: int, per_day: int) -> List[int]:
    """Detection days for every alert, including ring bursts."""
    counts = [0] * days
    for day in range(days):
        load = _weekday_load(day) * per_day
        counts[day] = max(0, int(round(load * rng.uniform(0.82, 1.18))))

    # A mule ring is a burst: several days of elevated alert volume in one book.
    bursts = max(1, days // 24)
    for _ in range(bursts):
        start = rng.randrange(0, max(1, days - 4))
        size = int(per_day * rng.uniform(0.9, 1.8))
        for offset in range(3):
            if start + offset < days:
                counts[start + offset] += size

    days_out: List[int] = []
    for day, count in enumerate(counts):
        days_out.extend([day] * count)
    return days_out


def build_book(seed: int = DEFAULT_SEED, days: int = DEFAULT_DAYS,
               per_day: int = DEFAULT_PER_DAY) -> List[Alert]:
    """Build a shuffled, numbered alert book.

    Records are generated without ids, shuffled, then numbered. Generation order
    carries the label (suspicious records are drawn against the same random
    stream), so numbering before the shuffle would hand the label to any policy
    that breaks a tie on id.
    """
    if days < 3:
        raise ValueError("need at least 3 days")
    rng = random.Random(seed)
    days_of = _arrivals(rng, days, per_day)

    drafts: List[dict] = []
    for day in days_of:
        klass = _class_draw(rng)
        suspicious = rng.random() < CLASSES[klass]["suspicious"]
        score = _score(rng, klass, suspicious)
        amount = round(math.exp(CLASSES[klass]["mu"] + rng.normalvariate(0.0, 0.7)), 2)
        minutes = _review_minutes(rng, klass)
        drafts.append({
            "day": day,
            "klass": klass,
            "clock": CLASSES[klass]["clock"],
            "score": score,
            "amount": amount,
            "suspicious": suspicious,
            "minutes": minutes,
        })

    rng.shuffle(drafts)
    book: List[Alert] = []
    for seq, draft in enumerate(drafts):
        book.append(Alert(id=seq, seq=seq, **draft))
    return book


def class_mix(book: List[Alert]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for alert in book:
        out[alert.klass] = out.get(alert.klass, 0) + 1
    return dict(sorted(out.items()))


def book_totals(book: List[Alert]) -> dict:
    suspicious = sum(1 for a in book if a.suspicious)
    return {
        "alerts": len(book),
        "days": max(a.day for a in book) + 1,
        "suspicious": suspicious,
        "suspicious_rate": round(suspicious / len(book), 4) if book else 0.0,
        "value": round(sum(a.amount for a in book), 2),
        "class_mix": class_mix(book),
    }
