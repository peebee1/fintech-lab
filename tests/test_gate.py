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


def test_a_build_row_with_no_artifact_path_is_named(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "collect_tests", lambda base: (5, ""))
    ledger = ledger_with(tmp_path, [
        {"id": "phantom", "lane": "build", "path": "", "tests": {"passed": 12}},
    ])
    ok, failures, _ = gate.check_ledger(ledger)
    assert not ok
    assert (
        "phantom: build ship has no artifact path under artifacts/, "
        "so no suite is checked for it"
    ) in failures


def test_a_build_row_with_a_missing_path_key_is_named(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    ledger = ledger_with(tmp_path, [{"id": "phantom", "lane": "build"}])
    ok, failures, _ = gate.check_ledger(ledger)
    assert not ok
    assert any("phantom: build ship has no artifact path" in f for f in failures)


def test_a_harden_row_with_no_artifact_path_is_still_skipped(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    ledger = ledger_with(tmp_path, [
        {"id": "h-fix", "lane": "harden", "path": "", "tests": {"passed": 5}},
        {"id": "h-tool", "lane": "harden", "path": "tools/repro.py", "tests": {"passed": 5}},
    ])
    ok, failures, detail = gate.check_ledger(ledger)
    assert ok, failures
    assert "0 of 0" in detail


def test_a_missing_published_count_fails(tmp_path, monkeypatch) -> None:
    (tmp_path / "artifacts" / "x").mkdir(parents=True)
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "collect_tests", lambda base: (9, ""))
    ledger = ledger_with(tmp_path, [{"id": "x", "path": "artifacts/x/", "tests": {}}])
    ok, failures, _ = gate.check_ledger(ledger)
    assert not ok
    assert any("no tests.passed recorded" in f for f in failures)


def test_two_ledger_rows_claiming_one_artifact_fail(tmp_path, monkeypatch) -> None:
    (tmp_path / "artifacts" / "x").mkdir(parents=True)
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "collect_tests", lambda base: (31, ""))
    ledger = ledger_with(tmp_path, [
        {"id": "x", "path": "artifacts/x/", "tests": {"passed": 31}},
        {"id": "x-again", "path": "artifacts/x", "tests": {"passed": 31}},
    ])
    ok, failures, detail = gate.check_ledger(ledger)
    assert not ok
    assert (
        "x-again: points at artifacts/x, already published by x, "
        "so one artifact is counted twice"
    ) in failures
    assert detail == "1 of 1 published counts agree, 31 artifact tests collected"


def test_every_artifact_is_in_the_ledger_and_has_a_suite() -> None:
    ledger = json.loads((ROOT / "state" / "ledger.json").read_text(encoding="utf-8"))
    builds = [entry for entry in ledger["shipped"] if entry.get("lane") == "build"]
    published = {entry.get("path", "").rstrip("/") for entry in builds}
    on_disk = {f"artifacts/{p.name}" for p in (ROOT / "artifacts").iterdir() if p.is_dir()}
    assert published == on_disk
    assert len(builds) == len(on_disk), "a build ship with no artifact directory is counted"
    assert all((ROOT / rel / "tests").is_dir() for rel in published)


def scan_artifact(tmp_path: Path) -> Path:
    art = tmp_path / "art"
    (art / "tests").mkdir(parents=True)
    (art / "README.md").write_text("# art\n", encoding="utf-8")
    return art


def fake_token(prefix: str, body: str) -> str:
    """Built from parts so this file never holds a literal the gate hunts."""
    return "".join((prefix, body))


def test_a_committed_dotenv_fails_the_secret_scan(tmp_path) -> None:
    art = scan_artifact(tmp_path)
    (art / ".env").write_text("SOME_KEY=notarealkeyvalue123456\n", encoding="utf-8")
    ok, detail = gate.check_secrets(art)
    assert not ok
    assert ".env (env file)" in detail


def test_a_dotenv_variant_fails_the_secret_scan(tmp_path) -> None:
    art = scan_artifact(tmp_path)
    (art / ".env.local").write_text("SOME_KEY=notarealkeyvalue123456\n", encoding="utf-8")
    ok, detail = gate.check_secrets(art)
    assert not ok
    assert ".env.local (env file)" in detail


def test_a_token_in_an_extensionless_file_is_found(tmp_path) -> None:
    art = scan_artifact(tmp_path)
    token = fake_token("ghp_", "a" * 36)
    (art / ".npmrc").write_text(f"//registry.npmjs.org/:_authToken={token}\n", encoding="utf-8")
    ok, detail = gate.check_secrets(art)
    assert not ok
    assert "npmrc" in detail


def test_a_binary_file_is_not_read_as_text(tmp_path) -> None:
    art = scan_artifact(tmp_path)
    (art / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + bytes(range(64)))
    names = {p.name for p in gate.iter_files(art)}
    assert "logo.png" not in names
    assert "README.md" in names


def test_a_clean_dotfile_does_not_fail_the_scan(tmp_path) -> None:
    art = scan_artifact(tmp_path)
    (art / ".gitignore").write_text("__pycache__/\n.venv/\n", encoding="utf-8")
    ok, detail = gate.check_secrets(art)
    assert ok, detail


def test_a_secret_in_ordinary_python_is_still_found(tmp_path) -> None:
    art = scan_artifact(tmp_path)
    token = fake_token("sk-", "b" * 32)
    (art / "client.py").write_text(f'KEY = "{token}"\n', encoding="utf-8")
    ok, detail = gate.check_secrets(art)
    assert not ok
    assert "client.py" in detail


def portability_artifact(tmp_path: Path, source: str) -> Path:
    art = tmp_path / "art"
    (art / "tests").mkdir(parents=True, exist_ok=True)
    (art / "mod.py").write_text(source, encoding="utf-8")
    return art


def test_g6_names_the_dotted_import_form(tmp_path) -> None:
    ok, detail = gate.check_portable(portability_artifact(tmp_path, "import urllib.request\n"))
    assert not ok
    assert "mod.py:urllib.request" in detail


def test_g6_names_the_from_package_import_submodule_form(tmp_path) -> None:
    """`from urllib import request` is the same module as `import urllib.request`."""
    ok, detail = gate.check_portable(portability_artifact(tmp_path, "from urllib import request\n"))
    assert not ok
    assert "mod.py:urllib.request" in detail


@pytest.mark.parametrize(
    "call",
    [
        "importlib.import_module('requests')",
        '__import__("requests")',
        "importlib.import_module('urllib.request')",
    ],
)
def test_g6_names_a_dynamic_import_from_a_constant_string(tmp_path, call: str) -> None:
    source = f"import importlib\n\nclient = {call}\n"
    ok, detail = gate.check_portable(portability_artifact(tmp_path, source))
    assert not ok
    assert "mod.py:" in detail


def test_g6_still_passes_stdlib_urllib_neighbours(tmp_path) -> None:
    """The fix may not ban the urllib package: url parsing is stdlib and offline."""
    source = "from urllib.parse import urlparse\nimport json\n\nprint(urlparse('https://x').hostname)\n"
    ok, detail = gate.check_portable(portability_artifact(tmp_path, source))
    assert ok, detail


def test_g6_does_not_fire_on_a_comment(tmp_path) -> None:
    source = "# old code used from urllib import request\nimport json\n"
    ok, detail = gate.check_portable(portability_artifact(tmp_path, source))
    assert ok, detail


def test_g6_reads_a_second_module_on_the_same_import_line(tmp_path) -> None:
    """The line patterns read the token after `import` and stopped at the comma."""
    ok, detail = gate.check_portable(portability_artifact(tmp_path, "import json, requests\n"))
    assert not ok
    assert "mod.py:requests" in detail


def test_g6_reads_two_import_statements_on_one_line(tmp_path) -> None:
    ok, detail = gate.check_portable(portability_artifact(tmp_path, "import os; import requests\n"))
    assert not ok
    assert "mod.py:requests" in detail


@pytest.mark.parametrize(
    "source, label",
    [
        ("import http.client\n", "http.client"),
        ("from http import client\n", "http.client"),
        ("import socket\n", "socket"),
        ("from requests.adapters import HTTPAdapter\n", "requests"),
    ],
)
def test_g6_names_the_stdlib_http_stack_and_dotted_from_imports(
    tmp_path, source: str, label: str
) -> None:
    ok, detail = gate.check_portable(portability_artifact(tmp_path, source))
    assert not ok
    assert f"mod.py:{label}" in detail


def test_g6_does_not_read_an_import_in_a_docstring(tmp_path) -> None:
    """A usage example in a docstring is text, not an import."""
    source = '"""\nUsage:\n\n    import requests\n"""\nimport json\n'
    ok, detail = gate.check_portable(portability_artifact(tmp_path, source))
    assert ok, detail


def test_g6_still_passes_a_relative_import_named_like_a_banned_package(tmp_path) -> None:
    source = "from . import requests\nfrom .requests import get\nimport json\n"
    ok, detail = gate.check_portable(portability_artifact(tmp_path, source))
    assert ok, detail


def test_g6_falls_back_to_line_patterns_when_the_file_does_not_parse(tmp_path) -> None:
    source = "import requests\nthis line is not python (\n"
    ok, detail = gate.check_portable(portability_artifact(tmp_path, source))
    assert not ok
    assert "mod.py:requests" in detail
    ok, detail = gate.check_portable(portability_artifact(tmp_path, "import json\nnot python (\n"))
    assert ok, detail


def test_every_committed_artifact_still_passes_g6() -> None:
    """Tightening the import patterns may not fail any ship already in the lab."""
    artifacts = sorted(p for p in (ROOT / "artifacts").iterdir() if p.is_dir())
    assert artifacts
    failing = []
    for art in artifacts:
        ok, detail = gate.check_portable(art)
        if not ok:
            failing.append(f"{art.name}: {detail}")
    assert failing == []


def front_end_artifact(tmp_path: Path, name: str, source: str) -> Path:
    art = tmp_path / "art"
    (art / "tests").mkdir(parents=True, exist_ok=True)
    (art / name).write_text(source, encoding="utf-8")
    return art


@pytest.mark.parametrize(
    "call, label",
    [
        ("await fetch('https://api.example.com/v1/prices')", "fetch()"),
        ("const xhr = new XMLHttpRequest()", "XMLHttpRequest"),
        ("const ws = new WebSocket('wss://stream.example.com')", "WebSocket"),
        ("const es = new EventSource('/events')", "EventSource"),
        ("navigator.sendBeacon('/log', 'x')", "sendBeacon"),
    ],
)
def test_g6_reads_a_network_call_in_the_shipped_javascript(tmp_path, call: str, label: str) -> None:
    """The ES module an artifact ships is code the gate must read, not only *.py."""
    art = front_end_artifact(tmp_path, "ui.mjs", f"export function run() {{\n  {call}\n}}\n")
    ok, detail = gate.check_portable(art)
    assert not ok
    assert f"ui.mjs:{label}" in detail


def test_g6_names_a_vendor_package_imported_by_the_javascript(tmp_path) -> None:
    art = front_end_artifact(tmp_path, "app.js", "import OpenAI from 'openai';\n")
    ok, detail = gate.check_portable(art)
    assert not ok
    assert "app.js:openai" in detail


def test_g6_names_a_remote_module_import(tmp_path) -> None:
    art = front_end_artifact(
        tmp_path, "app.mjs", "import { x } from 'https://cdn.example.com/lib.mjs';\n"
    )
    ok, detail = gate.check_portable(art)
    assert not ok
    assert "https://cdn.example.com/lib.mjs" in detail


def test_g6_names_a_remote_script_or_stylesheet_in_the_page(tmp_path) -> None:
    page = (
        '<script src="https://cdn.example.com/app.js"></script>\n'
        '<link rel="stylesheet" href="https://cdn.example.com/app.css">\n'
    )
    ok, detail = gate.check_portable(front_end_artifact(tmp_path, "index.html", page))
    assert not ok
    assert "index.html:remote script" in detail
    assert "index.html:remote stylesheet" in detail


def test_g6_still_passes_local_and_node_imports(tmp_path) -> None:
    """A relative import, a node builtin and a local script tag all resolve offline."""
    art = front_end_artifact(
        tmp_path,
        "policy.mjs",
        "import { evaluate } from './policy.mjs';\n"
        "import { readFileSync } from 'node:fs';\n"
        "export const page = '<a href=\"https://github.com/peebee1/fintech-lab\">code</a>';\n",
    )
    (art / "index.html").write_text(
        '<script type="module" src="./policy.mjs"></script>\n', encoding="utf-8"
    )
    ok, detail = gate.check_portable(art)
    assert ok, detail

