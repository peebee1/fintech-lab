"""Fixtures for the alert triage suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (str(ROOT), str(Path(__file__).resolve().parent)):
    if path not in sys.path:
        sys.path.insert(0, path)

from alerttriage.bench import run  # noqa: E402
from alerttriage.book import build_book  # noqa: E402


@pytest.fixture(scope="session")
def small_book():
    return build_book(seed=11, days=40, per_day=30)


@pytest.fixture(scope="session")
def bench():
    return run()
