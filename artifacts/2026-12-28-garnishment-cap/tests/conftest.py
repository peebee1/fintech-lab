"""Fixtures for the wage garnishment suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from garnish.bench import run_bench  # noqa: E402
from garnish.book import build_book  # noqa: E402
from garnish.rules import floor_cents  # noqa: E402


@pytest.fixture(scope="session")
def book():
    return build_book(seed=3, n_workers=120, weeks=12)


@pytest.fixture(scope="session")
def summary():
    return run_bench()


@pytest.fixture(scope="session")
def floor():
    return floor_cents()
