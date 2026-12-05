"""The gate has to read the counts it runs, not the progress bar it prints.

The lab's pytest config sets `addopts = "-q"`, so gate.py's own `-q` stacked into
`-qq` and the summary line vanished: every gate report showed a row of dots as the
test result, the determinism check compared two progress bars, and the "N passed"
the dashboard publishes for each ship was never read by any command.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import gate  # noqa: E402

PASSING = "................................................  [100%]\n48 passed in 0.77s\n"
PASSING_SLOW = "................................................  [100%]\n48 passed in 9.12s\n"
NARROWER = "..............................  [100%]\n30 passed, 18 skipped in 0.61s\n"


@pytest.fixture()
def artifact(tmp_path: Path) -> Path:
    art = tmp_path / "art"
    (art / "tests").mkdir(parents=True)
    return art


def fake_runs(monkeypatch, outputs: list[tuple[int, str]]) -> None:
    queue = iter(outputs)
    monkeypatch.setattr(gate, "pytest_run", lambda base, extra=None: next(queue))


def test_summary_counts_are_parsed() -> None:
    assert gate.parse_summary(gate.summary_line(PASSING)) == {
        "passed": 48, "failed": 0, "skipped": 0, "errors": 0
    }


def test_a_failure_count_is_read() -> None:
    counts = gate.parse_summary("1 failed, 47 passed in 0.90s")
    assert counts["failed"] == 1
    assert counts["passed"] == 47


def test_a_slow_rerun_is_not_nondeterminism(monkeypatch, artifact) -> None:
    fake_runs(monkeypatch, [(0, PASSING), (0, PASSING_SLOW)])
    ok, detail = gate.run_tests(artifact)
    assert ok, detail
    assert "48 passed" in detail
    assert "identical on both runs" in detail


def test_a_count_that_changes_between_runs_fails(monkeypatch, artifact) -> None:
    fake_runs(monkeypatch, [(0, PASSING), (0, NARROWER)])
    ok, detail = gate.run_tests(artifact)
    assert not ok
    assert "nondeterministic counts" in detail
    assert "48" in detail and "30" in detail


def test_a_run_that_collects_nothing_fails(monkeypatch, artifact) -> None:
    fake_runs(monkeypatch, [(0, "no tests ran in 0.01s\n")])
    ok, detail = gate.run_tests(artifact)
    assert not ok
    assert "collected nothing" in detail


def ledger_with(tmp_path: Path, entries: list[dict]) -> Path:
    path = tmp_path / "ledger.json"
    path.write_text(json.dumps({"version": 1, "shipped": entries}), encoding="utf-8")
    return path


def test_published_count_that_does_not_match_the_suite_is_named(tmp_path, monkeypatch) -> None:
    (tmp_path / "artifacts" / "x").mkdir(parents=True)
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "collect_tests", lambda base: (30, ""))
    ledger = ledger_with(tmp_path, [
        {"id": "x", "path": "artifacts/x/", "tests": {"passed": 48}},
    ])
    ok, failures, detail = gate.check_ledger(ledger)
    assert not ok
    assert "x: ledger publishes 48 tests, suite collects 30" in failures
    assert "0 of 1" in detail


def test_agreeing_counts_pass(tmp_path, monkeypatch) -> None:
    (tmp_path / "artifacts" / "x").mkdir(parents=True)
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "collect_tests", lambda base: (31, ""))
    ledger = ledger_with(tmp_path, [
        {"id": "x", "path": "artifacts/x/", "tests": {"passed": 31}},
    ])
    ok, failures, detail = gate.check_ledger(ledger)
    assert ok, failures
    assert "1 of 1 published counts agree" in detail
    assert "31 artifact tests collected" in detail


def test_an_orphan_artifact_directory_fails(tmp_path, monkeypatch) -> None:
    (tmp_path / "artifacts" / "built-but-not-recorded").mkdir(parents=True)
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "collect_tests", lambda base: (5, ""))
    ledger = ledger_with(tmp_path, [])
    ok, failures, _ = gate.check_ledger(ledger)
    assert not ok
    assert any("has no ledger entry" in f for f in failures)


def test_a_ledger_path_that_does_not_exist_is_named(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "collect_tests", lambda base: (5, ""))
    ledger = ledger_with(tmp_path, [
        {"id": "gone", "path": "artifacts/gone/", "tests": {"passed": 5}},
    ])
    ok, failures, _ = gate.check_ledger(ledger)
    assert not ok
    assert "gone: directory artifacts/gone does not exist" in failures


def test_a_missing_published_count_fails(tmp_path, monkeypatch) -> None:
    (tmp_path / "artifacts" / "x").mkdir(parents=True)
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "collect_tests", lambda base: (9, ""))
    ledger = ledger_with(tmp_path, [{"id": "x", "path": "artifacts/x/", "tests": {}}])
    ok, failures, _ = gate.check_ledger(ledger)
    assert not ok
    assert any("no tests.passed recorded" in f for f in failures)


def test_every_artifact_is_in_the_ledger_and_has_a_suite() -> None:
    ledger = json.loads((ROOT / "state" / "ledger.json").read_text(encoding="utf-8"))
    published = {
        entry["path"].rstrip("/")
        for entry in ledger["shipped"]
        if entry.get("path", "").startswith("artifacts/")
    }
    on_disk = {f"artifacts/{p.name}" for p in (ROOT / "artifacts").iterdir() if p.is_dir()}
    assert published == on_disk
    assert all((ROOT / rel / "tests").is_dir() for rel in published)
