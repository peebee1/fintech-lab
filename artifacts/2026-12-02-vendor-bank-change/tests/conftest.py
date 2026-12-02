"""Shared fixtures. The book and the bench are built once per session."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest

from bankchange.bench import run
from bankchange.book import build_book


@pytest.fixture(scope="session")
def book():
    return build_book()


@pytest.fixture(scope="session")
def summary():
    return run()
