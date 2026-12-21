"""Fixtures for the beneficial ownership suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ownergraph.bench import run_bench  # noqa: E402
from ownergraph.book import build_book  # noqa: E402


@pytest.fixture(scope="session")
def book():
    return build_book(seed=11, n_customers=60, n_persons=120)


@pytest.fixture(scope="session")
def summary():
    return run_bench()
