"""The bench: one deterministic dict, every check, and results that stay put."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fxsettle.bench import run
from fxsettle.book import build_book
from fxsettle.cli import write_results
from fxsettle.policies import hold_short


def test_the_bench_is_identical_on_a_second_run():
    assert run() == run()


def test_every_check_passes():
    data = run()
    failed = [name for name, ok in data["checks"].items() if not ok]
    assert failed == []


def test_cover_removes_exposure_and_keeps_the_funding_need():
    rows = {row["key"]: row for row in run()["policies"]}
    assert rows["pvp_all"]["exposure_cents_minutes"] == 0
    assert rows["pvp_all"]["default_loss_cents"] == 0
    assert rows["pvp_all"]["peak_funding_cents"] > 0
    assert rows["pvp_all"]["fee_cents"] > rows["pvp_forced_only"]["fee_cents"] > 0


def test_the_residual_is_the_exact_set_a_hold_cannot_fix():
    book_rows = run()["residual"]
    assert len(book_rows) == 1 and book_rows[0]["pair"] == "USD/INR"
    assert sum(row["trades"] for row in book_rows) == sum(
        1 for trade in build_book().trades if hold_short(trade)
    )


def test_the_gap_proxy_over_covers_the_forced_set():
    selection = run()["selection"]
    for row in selection:
        assert row["missed"] == 0
        assert row["wasted"] > row["both"]


def test_paying_later_inside_the_window_always_reduces_exposure():
    sweep = run()["run_offset_sweep"]
    values = [row["exposure_cents_minutes"] for row in sweep]
    assert values == sorted(values, reverse=True)
    assert values[0] > values[-1]


def test_results_are_written_without_touching_the_committed_tree(tmp_path):
    write_results(tmp_path, run())
    first_json = (tmp_path / "summary.json").read_bytes()
    first_md = (tmp_path / "summary.md").read_bytes()
    write_results(tmp_path, run())
    assert (tmp_path / "summary.json").read_bytes() == first_json
    assert (tmp_path / "summary.md").read_bytes() == first_md
    assert json.loads(first_json)["checks"]


def test_the_book_does_not_depend_on_string_hash_order():
    # The generator once iterated a set of currency codes, so PYTHONHASHSEED
    # changed the order of the random draws and the book changed with it.
    outputs = []
    for seed in ("0", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed, PYTHONPATH=str(ROOT))
        proc = subprocess.run(
            [sys.executable, "-m", "fxsettle.cli", "show", "--json"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        outputs.append(proc.stdout)
    assert outputs[0] == outputs[1]
