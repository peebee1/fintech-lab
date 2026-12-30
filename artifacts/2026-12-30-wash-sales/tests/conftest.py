"""Fixtures for the wash sale suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wash.bench import run_bench  # noqa: E402
from wash.book import build_book  # noqa: E402


@pytest.fixture(scope="session")
def book():
    return build_book(seed=20261230, n_taxpayers=60, n_days=520)


@pytest.fixture(scope="session")
def summary():
    return run_bench()
