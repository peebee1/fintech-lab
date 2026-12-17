"""The dashboard is a record of the ledger, not a read of the wall clock.

Rendered on the ship date the committed dashboard said a 3 day streak. Rendered two
days later the same ledger said 0, and CI compares the committed text, so the lab went
red one day after every ship with no code change. These tests pin the fix: the streak
is measured to the last ship, and the dashboard may not call today().
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import render_readme  # noqa: E402


def ship(day: str, title: str = "a ship") -> dict:
    return {
        "date": day,
        "title": title,
        "thesis": "a claim",
        "lane": "build",
        "tests": {"passed": 1, "failed": 0},
        "score": 4.5,
        "path": "artifacts/x/",
        "url": "",
    }


class NoClock(date):
    """A date type whose today() fails, so any wall clock read is visible."""

    @classmethod
    def today(cls):  # noqa: D102
        raise AssertionError("the dashboard read the wall clock")


def test_streak_runs_to_the_last_ship_not_to_today():
    ships = [ship("2026-11-30"), ship("2026-12-01"), ship("2026-12-02")]
    assert render_readme.streak(ships, date(2026, 12, 2)) == (3, 3)
    # The old behaviour, kept as a measurement: the same record decays to zero.
    assert render_readme.streak(ships, date(2026, 12, 4)) == (0, 3)


def test_dashboard_never_reads_today(monkeypatch):
    ships = [ship("2026-12-01"), ship("2026-12-02")]
    monkeypatch.setattr(render_readme, "date", NoClock)
    text = render_readme.dashboard({"shipped": ships})
    assert "2 day streak" in text
    assert "as of 2026-12-02" in text


def test_dashboard_is_identical_when_rendered_later(monkeypatch):
    ships = [ship("2026-11-30"), ship("2026-12-01"), ship("2026-12-02")]
    first = render_readme.dashboard({"shipped": ships})
    monkeypatch.setattr(render_readme, "date", NoClock)
    again = render_readme.dashboard({"shipped": ships})
    assert first == again


def test_a_gap_ends_the_streak_at_one():
    text = render_readme.dashboard({"shipped": [ship("2026-11-28"), ship("2026-12-02")]})
    assert "1 day streak" in text
    assert "best 1" in text
    assert "as of 2026-12-02" in text


def test_empty_ledger_renders_without_a_clock(monkeypatch):
    monkeypatch.setattr(render_readme, "date", NoClock)
    text = render_readme.dashboard({"shipped": []})
    assert "0 ships" in text
    assert "streak" in text


def test_committed_ledger_renders_and_names_its_date():
    ledger = json.loads((ROOT / "state" / "ledger.json").read_text())
    text = render_readme.dashboard(ledger)
    last = render_readme.last_ship_date(ledger["shipped"])
    assert last is not None
    assert f"as of {last.isoformat()}" in text
    assert text == render_readme.dashboard(ledger)


def test_a_failed_hardening_item_renders_with_its_status(monkeypatch):
    doc = {"items": [
        {"id": "h-a", "repo": "x", "title": "a fix", "defect": "a defect",
         "impact": 4, "confidence": 5, "effort": 1, "status": "shipped"},
        {"id": "h-b", "repo": "y", "title": "a broken fix", "defect": "a defect",
         "impact": 4, "confidence": 5, "effort": 1, "status": "failed"},
    ]}
    monkeypatch.setattr(render_readme, "load", lambda name: doc)
    text = render_readme.render_hardening()
    assert "## Closed" in text
    assert "| failed | y | a broken fix |" in text
    assert "| shipped | x | a fix |" in text
    assert "## Done" not in text
