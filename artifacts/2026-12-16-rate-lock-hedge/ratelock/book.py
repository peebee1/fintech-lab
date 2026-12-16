"""The synthetic rate lock book: drawn once from a seed, then frozen."""

from __future__ import annotations

import math
import random
from statistics import median

from .model import BASELINE_FALLOUT, LOCK_DAYS, Lock

DEFAULT_SEED = 7
DEFAULT_DAYS = 75
DEFAULT_PER_DAY = 16

AMOUNT_MEDIAN = 340_000.0
AMOUNT_SIGMA = 0.42
AMOUNT_FLOOR = 80_000.0
AMOUNT_CAP = 1_600_000.0

THRESHOLD_MEDIAN = 0.50
THRESHOLD_SIGMA = 0.55
THRESHOLD_FLOOR = 0.10
THRESHOLD_CAP = 3.0

NOTE = "Synthetic rate lock book. No borrower, lender or market data."


def build_book(seed: int = DEFAULT_SEED, days: int = DEFAULT_DAYS,
               per_day: int = DEFAULT_PER_DAY, lock_days: int = LOCK_DAYS) -> list[Lock]:
    """Draw a deterministic lock book. Same seed, same locks, byte for byte."""
    rng = random.Random(seed)
    locks: list[Lock] = []
    for day in range(days):
        for _ in range(per_day):
            raw_amount = rng.lognormvariate(math.log(AMOUNT_MEDIAN), AMOUNT_SIGMA)
            amount = min(max(raw_amount, AMOUNT_FLOOR), AMOUNT_CAP)
            raw_threshold = rng.lognormvariate(math.log(THRESHOLD_MEDIAN), THRESHOLD_SIGMA)
            threshold = min(max(raw_threshold, THRESHOLD_FLOOR), THRESHOLD_CAP)
            baseline = rng.randint(1, lock_days) if rng.random() < BASELINE_FALLOUT else None
            locks.append(Lock(
                day=day,
                amount=float(round(amount)),
                threshold=round(threshold, 3),
                baseline_exit=baseline,
            ))
    return locks


def book_totals(book: list[Lock]) -> dict:
    volume = sum(lock.amount for lock in book)
    amounts = [lock.amount for lock in book]
    thresholds = [lock.threshold for lock in book]
    day_values = sorted({lock.day for lock in book})
    return {
        "locks": len(book),
        "days": (day_values[-1] - day_values[0] + 1) if day_values else 0,
        "per_day": round(len(book) / max(1, len(day_values)), 2) if day_values else 0.0,
        "volume": round(volume, 2),
        "mean_amount": round(volume / len(book), 2) if book else 0.0,
        "median_amount": round(median(amounts), 2) if amounts else 0.0,
        "mean_threshold_pp": round(sum(thresholds) / len(thresholds), 4) if thresholds else 0.0,
        "median_threshold_pp": round(median(thresholds), 4) if thresholds else 0.0,
        "share_threshold_le_25bp": round(
            sum(1 for t in thresholds if t <= 0.25) / len(thresholds), 4) if thresholds else 0.0,
        "baseline_fallout": BASELINE_FALLOUT,
        "baseline_life_events": sum(1 for lock in book if lock.baseline_exit is not None),
        "note": NOTE,
    }
