"""Synthetic charged-off account book. No real customer data.

Each account is drawn once from the seed at the moment it is charged off: a face
balance, a recovery score band, a contract limitation period, a settlement
fraction and one stream of monthly uniforms. Every policy replays the same
uniforms, so two policies differ only in the action they take, never in the
draws behind them.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

SEED = 20261225
N_ACCOUNTS = 15000
HORIZON_MONTHS = 120
DELINQUENCY_MONTHS = 6

# Written-contract limitation period in years, and its share of the book.
TERM_YEARS = ((3, 0.15), (4, 0.25), (5, 0.35), (6, 0.15), (10, 0.10))

# Recovery score band 1 (weakest) to 5 (strongest), with its mean hazard multiplier.
BAND_MULT = (0.55, 0.80, 1.00, 1.25, 1.60)
BAND_WEIGHTS = (0.15, 0.20, 0.30, 0.20, 0.15)
LATENT_SIGMA = 0.35

SETTLE_RANGE = (0.35, 0.75)
FACE_MEDIAN_CENTS = 150000
FACE_SIGMA = 0.85
FACE_FLOOR_CENTS = 20000
FACE_CAP_CENTS = 6000000


@dataclass(frozen=True)
class Account:
    id: int
    face_cents: int
    band: int
    term_years: int
    months_to_sol: int
    settle_pct: float
    latent_mult: float
    draws: bytes


@dataclass
class Book:
    seed: int
    accounts: list[Account]

    def stats(self) -> dict:
        faces = sorted(a.face_cents for a in self.accounts)
        n = len(faces)
        mid = n // 2
        median = faces[mid] if n % 2 else (faces[mid - 1] + faces[mid]) / 2
        bands = {str(b): 0 for b in range(1, 6)}
        terms = {str(y): 0 for y, _ in TERM_YEARS}
        for a in self.accounts:
            bands[str(a.band)] += 1
            terms[str(a.term_years)] += 1
        sol = sorted(a.months_to_sol for a in self.accounts)
        return {
            "accounts": n,
            "seed": self.seed,
            "total_face_cents": sum(faces),
            "mean_face_cents": round(sum(faces) / n, 2),
            "median_face_cents": median,
            "bands": bands,
            "terms": terms,
            "months_to_sol_min": sol[0],
            "months_to_sol_median": sol[mid],
            "months_to_sol_max": sol[-1],
            "mean_settle_pct": round(sum(a.settle_pct for a in self.accounts) / n, 4),
            "mean_latent_mult": round(sum(a.latent_mult for a in self.accounts) / n, 4),
        }


def _weighted(rng: random.Random, pairs) -> int:
    r = rng.random()
    upto = 0.0
    for value, weight in pairs:
        upto += weight
        if r <= upto:
            return value
    return pairs[-1][0]


def build_book(seed: int = SEED, n_accounts: int = N_ACCOUNTS) -> Book:
    rng = random.Random(seed)
    accounts = []
    band_pairs = list(zip(range(1, 6), BAND_WEIGHTS))
    for i in range(1, n_accounts + 1):
        face = int(round(FACE_MEDIAN_CENTS * math.exp(rng.gauss(0.0, FACE_SIGMA))))
        face = max(FACE_FLOOR_CENTS, min(FACE_CAP_CENTS, face))
        band = _weighted(rng, band_pairs)
        latent = BAND_MULT[band - 1] * math.exp(
            rng.gauss(0.0, LATENT_SIGMA) - 0.5 * LATENT_SIGMA ** 2
        )
        settle = round(rng.uniform(*SETTLE_RANGE), 4)
        term = _weighted(rng, list(TERM_YEARS))
        draws = rng.randbytes(2 * HORIZON_MONTHS)
        accounts.append(
            Account(
                id=i,
                face_cents=face,
                band=band,
                term_years=term,
                months_to_sol=term * 12 - DELINQUENCY_MONTHS,
                settle_pct=settle,
                latent_mult=round(latent, 6),
                draws=draws,
            )
        )
    return Book(seed=seed, accounts=accounts)
