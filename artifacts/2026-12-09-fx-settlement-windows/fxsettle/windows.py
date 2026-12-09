"""Real time gross settlement windows, in minutes from 00:00 UTC.

Hours are published operating hours, rounded to the nearest half hour and
frozen here so the model does not read a clock or a web page. A payment
currency can only settle inside its own window, which is the whole reason a
two legged FX trade has a gap at all.
"""

from __future__ import annotations

# (open, close) in minutes UTC.
WINDOWS: dict[str, tuple[int, int]] = {
    "JPY": (0, 480),      # BOJ-NET, 09:00 to 17:00 JST
    "USD": (60, 1320),    # Fedwire, 01:00 to 22:00 UTC
    "INR": (210, 660),    # RBI RTGS, 09:00 to 16:30 IST
    "EUR": (360, 1020),   # TARGET2, 06:00 to 17:00 UTC
    "GBP": (360, 1020),   # CHAPS, 06:00 to 17:00 UTC
}

CURRENCIES = tuple(WINDOWS)

# Annual probability of default per counterparty, basis points. A book of
# investment grade bank names. Injected, not estimated.
PD_CHOICES_BPS = (3, 4, 5, 6, 8, 10, 12, 16, 20)

LGD_PCT = 60


def window(ccy: str) -> tuple[int, int]:
    return WINDOWS[ccy]


def opening(ccy: str) -> int:
    return WINDOWS[ccy][0]


def closing(ccy: str) -> int:
    return WINDOWS[ccy][1]


def length(ccy: str) -> int:
    lo, hi = WINDOWS[ccy]
    return hi - lo


def overlap(a: str, b: str) -> tuple[int, int]:
    """Minutes during which both currencies can settle. Empty if hi <= lo."""
    lo = max(opening(a), opening(b))
    hi = min(closing(a), closing(b))
    return lo, hi


def hhmm(minutes: int) -> str:
    minutes = max(0, min(minutes, 24 * 60 - 1))
    return f"{minutes // 60:02d}:{minutes % 60:02d}"
