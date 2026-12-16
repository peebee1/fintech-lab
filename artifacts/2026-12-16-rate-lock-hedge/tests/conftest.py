"""Fixtures for the rate lock hedge suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (str(ROOT), str(Path(__file__).resolve().parent)):
    if path not in sys.path:
        sys.path.insert(0, path)

from ratelock.bench import run  # noqa: E402
from ratelock.book import build_book  # noqa: E402
from ratelock.simulate import make_path, resolve_exits  # noqa: E402


@pytest.fixture(scope="session")
def small_book():
    return build_book(seed=11, days=30, per_day=8)


@pytest.fixture(scope="session")
def small_path():
    return make_path(500, 75)


@pytest.fixture(scope="session")
def small_exits(small_book, small_path):
    return resolve_exits(small_book, small_path)


@pytest.fixture(scope="session")
def small_bench():
    return run(seed=11, days=30, per_day=8, paths=8, path_seed_base=600)
