"""Fixtures for the funds availability suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from avails.bench import run_bench  # noqa: E402
from avails.book import build_book  # noqa: E402


@pytest.fixture(scope="session")
def small_book():
    return build_book(seed=7, n_accounts=40, n_deposits=240, days=20)


@pytest.fixture(scope="session")
def summary():
    return run_bench()
