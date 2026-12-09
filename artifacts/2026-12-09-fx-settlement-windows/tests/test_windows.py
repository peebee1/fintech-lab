"""Settlement windows and the overlap arithmetic every policy leans on."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fxsettle.windows import closing, hhmm, length, opening, overlap


def test_published_windows():
    assert opening("JPY") == 0 and closing("JPY") == 480
    assert opening("USD") == 60 and closing("USD") == 1320
    assert opening("INR") == 210 and closing("INR") == 660


def test_overlap_is_the_shared_hours():
    assert overlap("JPY", "USD") == (60, 480)
    assert overlap("USD", "INR") == (210, 660)
    assert overlap("EUR", "GBP") == (360, 1020)
    assert overlap("JPY", "EUR") == (360, 480)


def test_the_rupee_window_closes_before_new_york_gets_going():
    # The whole artifact rests on this shape: INR closes at 11:00 UTC, while
    # USD keeps settling until 22:00. A dollar receipt can therefore land after
    # the rupee leg has closed for the value date.
    assert closing("INR") < closing("USD")
    assert closing("INR") - opening("USD") == 600


def test_lengths_and_clock_format():
    assert length("JPY") == 480
    assert length("INR") == 450
    assert hhmm(0) == "00:00"
    assert hhmm(403) == "06:43"
