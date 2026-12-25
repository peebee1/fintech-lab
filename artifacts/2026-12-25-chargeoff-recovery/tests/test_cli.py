"""The CLI writes results to the directory it is given, and the default resolves late."""

from __future__ import annotations

import inspect
import json

from chargeoff import cli
from chargeoff.bench import run_bench
from chargeoff.book import SEED


def fast(seed=SEED):
    return run_bench(seed=seed, n_accounts=220, sweep=False, robustness=False)


def test_default_directory_is_resolved_inside_the_call():
    default = inspect.signature(cli.write_results).parameters["directory"].default
    assert default is None


def test_write_results_is_byte_identical_across_two_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "run_bench", fast)
    first = cli.write_results(tmp_path / "a")
    second = cli.write_results(tmp_path / "b")
    for one, two in zip(first, second):
        assert one.read_bytes() == two.read_bytes()
    payload = json.loads((tmp_path / "a" / "summary.json").read_text(encoding="utf-8"))
    assert payload["seed"] == SEED
    assert payload["invariants"]["max_state_error"] == 0
    assert "## Ladder, same book" in (tmp_path / "a" / "summary.md").read_text(encoding="utf-8")


def test_main_bench_writes_into_the_requested_out(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "run_bench", fast)
    code = cli.main(["bench", "--out", str(tmp_path / "out")])
    assert code == 0
    assert (tmp_path / "out" / "summary.json").is_file()
    assert (tmp_path / "out" / "summary.md").is_file()
    assert "wrote" in capsys.readouterr().out
