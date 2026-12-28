"""The CLI writes results where told and nowhere else."""

from __future__ import annotations

import inspect
import json

from garnish import cli


def test_write_results_lands_in_the_given_directory(tmp_path):
    json_path, md_path = cli.write_results(tmp_path / "run", seed=11)
    assert json_path.parent == tmp_path / "run"
    assert md_path.parent == tmp_path / "run"
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["seed"] == 11
    assert "Policy ladder" in md_path.read_text(encoding="utf-8")


def test_two_writes_to_disk_are_byte_identical(tmp_path):
    first_json, first_md = cli.write_results(tmp_path / "a", seed=11)
    second_json, second_md = cli.write_results(tmp_path / "b", seed=11)
    assert first_json.read_bytes() == second_json.read_bytes()
    assert first_md.read_bytes() == second_md.read_bytes()


def test_the_default_directory_resolves_inside_the_call():
    signature = inspect.signature(cli.write_results)
    assert signature.parameters["directory"].default is None


def test_cli_bench_out_writes_to_out(tmp_path, capsys):
    code = cli.main(["bench", "--out", str(tmp_path), "--seed", "11"])
    assert code == 0
    assert (tmp_path / "summary.json").is_file()
    assert (tmp_path / "summary.md").is_file()
    assert str(tmp_path) in capsys.readouterr().out


def test_cli_rejects_an_unknown_command():
    try:
        cli.main(["nope"])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("unknown command should exit 2")
