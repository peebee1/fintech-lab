"""CLI writes deterministic results and resolves the default path late."""

from __future__ import annotations

import json
from pathlib import Path

from avails import cli
from avails.bench import render_markdown

ROOT = Path(__file__).resolve().parents[1]


def test_custom_directory_does_not_touch_the_default(tmp_path, monkeypatch):
    sentinel = tmp_path / "default-results"
    monkeypatch.setattr(cli, "RESULTS", sentinel)
    json_path, md_path = cli.write_results(tmp_path / "custom")
    assert json_path == tmp_path / "custom" / "summary.json" and md_path.is_file()
    assert not sentinel.exists()
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["meta"]["seed"] == 20261218 and len(data["policies"]) == 7


def test_default_results_path_resolves_inside_the_call(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "RESULTS", tmp_path / "default")
    json_path, md_path = cli.write_results()
    assert json_path == tmp_path / "default" / "summary.json" and md_path.is_file()


def test_two_writes_are_byte_identical_and_main_exits_zero(tmp_path, capsys):
    first = cli.write_results(tmp_path / "one", seed=11)
    second = cli.write_results(tmp_path / "two", seed=11)
    assert all(a.read_bytes() == b.read_bytes() for a, b in zip(first, second))
    assert cli.main(["bench", "--out", str(tmp_path / "main")]) == 0
    assert "wrote" in capsys.readouterr().out
    assert (tmp_path / "main" / "summary.json").is_file()


def test_committed_results_match_a_fresh_bench(summary):
    committed = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
    assert committed == json.loads(json.dumps(summary, sort_keys=True))
    committed_md = (ROOT / "results" / "summary.md").read_text(encoding="utf-8")
    assert committed_md == render_markdown(committed)
