"""Rate paths, lock exits, the static hedge identity and the delta hedge.

The borrower holds a free option: they walk when the offered note rate improves
by more than their threshold. The lender's hedge is a short position in a
duration matched instrument, sized as a share of the pipeline.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from statistics import NormalDist

from .book import (
    THRESHOLD_CAP,
    THRESHOLD_FLOOR,
    THRESHOLD_MEDIAN,
    THRESHOLD_SIGMA,
)
from .model import (
    BASELINE_FALLOUT,
    DURATION,
    LOCK_DAYS,
    ORIGINATION_MARGIN,
    PATH_VOL_BP,
    SPREAD,
    Lock,
    norm_cdf,
)

PRIOR_QUANTILES = 32
POLICIES = ("unhedged", "full", "static_pull_through", "delta")
# Siegmund's continuity correction: a barrier watched once a day is crossed as
# if it stood 0.5826 daily standard deviations further away.
DISCRETE_SHIFT = 0.5826


def threshold_quantiles(n: int = PRIOR_QUANTILES) -> tuple[float, ...]:
    """Equal weight quantiles of the borrower threshold prior."""
    nd = NormalDist()
    mu = math.log(THRESHOLD_MEDIAN)
    out = []
    for k in range(n):
        s = math.exp(mu + THRESHOLD_SIGMA * nd.inv_cdf((k + 0.5) / n))
        out.append(min(max(s, THRESHOLD_FLOOR), THRESHOLD_CAP))
    return tuple(out)


class DeltaModel:
    """Probability a lock still closes, given the rate history and the prior.

    The lender never observes a borrower's threshold. It observes the offered
    rate path and whether the borrower has already left. Conditioning the prior
    on survival (threshold above the best improvement seen so far) and the
    remaining days to expiry gives a hedge ratio that falls as a rally deepens
    and rises as a selloff makes fallout less likely.
    """

    def __init__(self, quantiles: tuple[float, ...] | None = None,
                 vol_bp: float = PATH_VOL_BP, lock_days: int = LOCK_DAYS):
        self.quantiles = threshold_quantiles() if quantiles is None else quantiles
        self.vol = vol_bp / 100.0
        self.lock_days = lock_days
        self.cache: dict[tuple[float, float, int], float] = {}

    def baseline_stay(self, remaining: int) -> float:
        total = self.lock_days
        elapsed = total - remaining
        surv_end = max(1e-12, 1.0 - BASELINE_FALLOUT * elapsed / total)
        return 1.0 - (BASELINE_FALLOUT * remaining / total) / surv_end

    def survival(self, max_improvement: float, current_improvement: float,
                 remaining: int) -> float:
        key = (round(max_improvement, 2), round(current_improvement, 2), remaining)
        if key in self.cache:
            return self.cache[key]
        alive = [s for s in self.quantiles if s > max_improvement]
        if not alive or remaining <= 0:
            p = 0.0
        else:
            scale = self.vol * math.sqrt(remaining)
            shift = DISCRETE_SHIFT * self.vol
            stay = 0.0
            for s in alive:
                dist = s - current_improvement
                hit = 1.0 if dist <= 0 else 2.0 * norm_cdf(-(dist + shift) / scale)
                stay += 1.0 - min(1.0, hit)
            p = (stay / len(alive)) * self.baseline_stay(remaining)
        self.cache[key] = p
        return p


def expected_pull_through(model: DeltaModel | None = None,
                          lock_days: int = LOCK_DAYS) -> float:
    model = DeltaModel(lock_days=lock_days) if model is None else model
    return model.survival(0.0, 0.0, lock_days)


def make_path(seed: int, length: int, start: float = 4.30,
              vol_bp: float = PATH_VOL_BP) -> list[float]:
    """A deterministic daily 10 year yield path in percent, zero drift."""
    rng = random.Random(seed)
    rates = [start]
    for _ in range(1, length):
        nxt = rates[-1] + rng.gauss(0.0, vol_bp / 100.0)
        rates.append(max(0.5, nxt))
    return rates


@dataclass(frozen=True)
class Exit:
    lock: Lock
    exit_day: int
    closed: bool
    cause: str
    delta_pp: float


def resolve_exits(book: list[Lock], path: list[float],
                  lock_days: int = LOCK_DAYS) -> list[Exit]:
    """Walk every lock day by day: first rate breach, baseline event, or close."""
    exits: list[Exit] = []
    for lock in book:
        lock_rate = path[lock.day] + SPREAD
        rate_fall: int | None = None
        for offset in range(1, lock_days + 1):
            improvement = lock_rate - (path[lock.day + offset] + SPREAD)
            if improvement > lock.threshold:
                rate_fall = offset
                break
        life_fall = lock.baseline_exit
        candidates = [v for v in (rate_fall, life_fall, lock_days) if v is not None]
        offset = min(candidates)
        closed = rate_fall is None and life_fall is None
        cause = "closed" if closed else ("rate" if rate_fall == offset else "life")
        exits.append(Exit(
            lock=lock,
            exit_day=lock.day + offset,
            closed=closed,
            cause=cause,
            delta_pp=path[lock.day + offset] - path[lock.day],
        ))
    return exits


def exit_totals(exits: list[Exit], lock_days: int = LOCK_DAYS) -> dict:
    volume = sum(e.lock.amount for e in exits)
    closed = [e for e in exits if e.closed]
    closed_volume = sum(e.lock.amount for e in closed)
    return {
        "locks": len(exits),
        "closed": len(closed),
        "fell_rate": sum(1 for e in exits if e.cause == "rate"),
        "fell_life": sum(1 for e in exits if e.cause == "life"),
        "pull_through": closed_volume / volume if volume else 0.0,
        "margin": ORIGINATION_MARGIN * closed_volume,
    }


def affine_components(exits: list[Exit]) -> tuple[float, float]:
    """Total rate P&L at hedge ratio h is exactly base + h * unit, per path.

    Closed locks contribute (h - 1) * move, fallen locks contribute h * move,
    so the only h dependence is the sum of moves over every lock.
    """
    base = 0.0
    unit = 0.0
    for ex in exits:
        scale = ex.lock.amount * DURATION * ex.delta_pp / 100.0
        unit += scale
        if ex.closed:
            base -= scale
    return base, unit


def static_rate_pnl(exits: list[Exit], hedge_ratio: float) -> float:
    return sum(
        ((hedge_ratio - 1.0) * DURATION * ex.delta_pp / 100.0 * ex.lock.amount)
        if ex.closed else
        (hedge_ratio * DURATION * ex.delta_pp / 100.0 * ex.lock.amount)
        for ex in exits
    )


def static_margin(exits: list[Exit]) -> float:
    return sum(ORIGINATION_MARGIN * ex.lock.amount for ex in exits if ex.closed)


def daily_pnl(book: list[Lock], path: list[float], policy: str,
              model: DeltaModel | None = None, static_h: float | None = None,
              exits: list[Exit] | None = None, lock_days: int = LOCK_DAYS) -> list[float]:
    """Daily P&L series for one policy. Sum of the series is the book P&L."""
    if policy not in POLICIES:
        raise ValueError(f"unknown policy {policy!r}")
    model = DeltaModel(lock_days=lock_days) if model is None else model
    exits = resolve_exits(book, path, lock_days) if exits is None else exits
    if policy == "static_pull_through" and static_h is None:
        static_h = expected_pull_through(model, lock_days)
    series = [0.0] * len(path)
    for ex in exits:
        lock = ex.lock
        amount = lock.amount
        if policy == "delta":
            best = 0.0
            start_rate = path[lock.day]
            for day in range(lock.day, ex.exit_day):
                improvement = start_rate - path[day]
                if improvement > best:
                    best = improvement
                h = model.survival(best, improvement, lock.day + lock_days - day)
                move = path[day + 1] - path[day]
                series[day + 1] += h * amount * DURATION * move / 100.0
        else:
            h = {"unhedged": 0.0, "full": 1.0,
                 "static_pull_through": float(static_h or 0.0)}[policy]
            for day in range(lock.day, ex.exit_day):
                move = path[day + 1] - path[day]
                series[day + 1] += h * amount * DURATION * move / 100.0
        if ex.closed:
            series[ex.exit_day] += (
                -amount * DURATION * ex.delta_pp / 100.0
                + ORIGINATION_MARGIN * amount
            )
    return series


def analytic_option_value(book: list[Lock], vol_bp: float = PATH_VOL_BP,
                          lock_days: int = LOCK_DAYS, points: int = 24) -> float:
    """Expected value of the borrower's walk option, continuous monitoring.

    First passage time of a driftless Brownian motion to a barrier s away has
    density 2 * phi(u) over u in [u_T, inf) with u_T = s / (sigma sqrt(T)) and
    tau = s^2 / (sigma^2 u^2). Equal mass quantiles of that tail integrate the
    payoff s, discounted by the chance a life event happens first.
    """
    nd = NormalDist()
    sigma = vol_bp / 100.0
    total = 0.0
    for lock in book:
        s = lock.threshold
        u_t = s / (sigma * math.sqrt(lock_days))
        mass = 2.0 * norm_cdf(-u_t)
        if mass < 1e-15:
            continue
        stay = 0.0
        for k in range(points):
            w = mass * (k + 0.5) / points
            u = -nd.inv_cdf(w / 2.0)
            tau = min(float(lock_days), s * s / (sigma * sigma * u * u))
            elapsed = lock_days - tau
            surv_end = max(1e-12, 1.0 - BASELINE_FALLOUT * elapsed / lock_days)
            alive_then = 1.0 - (BASELINE_FALLOUT * tau / lock_days) / surv_end
            stay += max(0.0, alive_then)
        expected_pp = s * mass * stay / points
        total += expected_pp / 100.0 * DURATION * lock.amount
    return total
