"""Shared fixtures. The book, its scores and the bench are built once per session."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest

from duppay.bench import run
from duppay.book import generate_book
from duppay.rules import score_pairs


@pytest.fixture(scope="session")
def book():
    return generate_book()


@pytest.fixture(scope="session")
def scored(book):
    return score_pairs(book)


@pytest.fixture(scope="session")
def summary():
    return run()
