"""Fixtures for the due bill suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from duebill.bench import run_bench  # noqa: E402
from duebill.book import build_book  # noqa: E402

SMALL = dict(n_holders=60, n_days=400, shares=6_000_000)


@pytest.fixture(scope="session")
def book():
    return build_book(seed=20270101, **SMALL)


@pytest.fixture(scope="session")
def summary():
    return run_bench(seed=20270101, **SMALL)


@pytest.fixture(scope="session")
def full_summary():
    return run_bench()
