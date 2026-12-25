"""Fixtures for the charge-off recovery suite."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chargeoff.bench import run_bench  # noqa: E402
from chargeoff.book import build_book  # noqa: E402


@pytest.fixture(scope="session")
def small_book():
    return build_book(seed=7, n_accounts=500)


@pytest.fixture(scope="session")
def summary():
    return run_bench(seed=11, n_accounts=600, sweep=False, robustness=False)


@pytest.fixture(scope="session")
def committed():
    return json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
