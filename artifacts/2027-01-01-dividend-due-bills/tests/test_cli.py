"""CLI: results land where asked, the default resolves inside the call."""

from __future__ import annotations

import json
from pathlib import Path

from duebill import cli


def test_write_results_twice_into_tmp_path_is_byte_identical(tmp_path):
    first = tmp_path / "one"
    second = tmp_path / "two"
    for directory in (first, second):
        cli.write_results(directory)
    for name in ("summary.json", "summary.md"):
        assert (first / name).read_bytes() == (second / name).read_bytes()
        assert (first / name).exists()


def test_default_results_is_resolved_at_call_time(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "RESULTS", tmp_path)
    cli.write_results()
    assert (tmp_path / "summary.json").is_file()
    data = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert "policies" in data and "invariants" in data


def test_main_writes_both_files(tmp_path):
    code = cli.main(["bench", "--out", str(tmp_path)])
    assert code == 0
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert "due_bills" in summary
    text = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "# Dividend due bills" in text
    assert "| register_only |" in text


def test_main_with_no_arguments_runs_the_bench(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "RESULTS", tmp_path)
    assert cli.main([]) == 0
    assert (tmp_path / "summary.json").is_file()
