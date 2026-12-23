"""Fixtures for the posting order suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from posting.bench import run_bench  # noqa: E402
from posting.book import build_book  # noqa: E402
from posting.ledger import prepare  # noqa: E402


@pytest.fixture(scope="session")
def book():
    return build_book(seed=11, n_accounts=40, days=60)


@pytest.fixture(scope="session")
def prepared(book):
    return prepare(book)


@pytest.fixture(scope="session")
def summary():
    return run_bench(seed=5, n_accounts=60, days=90)
