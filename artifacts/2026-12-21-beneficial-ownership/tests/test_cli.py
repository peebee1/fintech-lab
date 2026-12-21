"""The CLI writes results to the directory it is given, and the default resolves late."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

from ownergraph import cli
from ownergraph.book import SEED


def test_default_directory_is_resolved_inside_the_call():
    default = inspect.signature(cli.write_results).parameters["directory"].default
    assert default is None


def test_write_results_is_byte_identical_across_two_runs(tmp_path):
    first = cli.write_results(tmp_path / "a")
    second = cli.write_results(tmp_path / "b")
    for one, two in zip(first, second):
        assert one.read_bytes() == two.read_bytes()
    payload = json.loads((tmp_path / "a" / "summary.json").read_text(encoding="utf-8"))
    assert payload["seed"] == SEED
    assert payload["rules"][-1]["recall_pct"] == 100.0
    assert "Beneficial ownership" in (tmp_path / "a" / "summary.md").read_text(encoding="utf-8")


def test_main_bench_writes_into_the_requested_out(tmp_path, capsys):
    code = cli.main(["bench", "--out", str(tmp_path / "out")])
    assert code == 0
    assert (tmp_path / "out" / "summary.json").is_file()
    assert "wrote" in capsys.readouterr().out
