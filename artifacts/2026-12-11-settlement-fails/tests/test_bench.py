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

from settlefail.bench import measure, run
from settlefail.cli import write_results
from settlefail.policies import Policy

RESULTS = ROOT / "results"


def by_key(data):
    return {row["key"]: row for row in data["policies"]}


def test_the_bench_is_identical_on_a_second_run():
    assert run() == run()


def test_every_check_passes(bench):
    failed = [name for name, ok in bench["checks"].items() if not ok]
    assert failed == []


def test_the_rows_are_comparable_on_the_same_fails(bench):
    keys = by_key(bench)
    assert {row["fails"] for row in bench["policies"]} == {bench["book"]["fails"]}
    assert keys["passive"]["fail_days"] >= keys["composite"]["fail_days"]


def test_oracle_is_the_floor(bench):
    keys = by_key(bench)
    assert keys["oracle_floor"]["total_cents"] == 0
    assert all(row["total_cents"] >= 0 for row in bench["policies"])


def test_partial_release_is_the_cheapest_single_lever(bench):
    keys = by_key(bench)
    saved = keys["passive"]["total_cents"] - keys["partial"]["total_cents"]
    assert saved > keys["passive"]["total_cents"] // 2
    assert keys["partial"]["ops_cents"] < saved // 10


def test_composite_removes_most_of_the_bill(bench):
    keys = by_key(bench)
    saved = keys["passive"]["total_cents"] - keys["composite"]["total_cents"]
    assert saved * 100 > keys["passive"]["total_cents"] * 80
    assert keys["composite"]["total_cents"] > 0


def test_the_passive_bill_is_mostly_carry(bench):
    keys = by_key(bench)
    passive = keys["passive"]
    assert passive["funding_cents"] > passive["penalty_cents"]


def test_the_buy_in_binds_and_costs_more_than_it_stops(bench):
    keys = by_key(bench)
    bought = keys["buyin_partial"]
    assert bought["bought_in"] > 0
    stopped = (
        keys["partial"]["penalty_cents"] + keys["partial"]["funding_cents"]
    ) - (bought["penalty_cents"] + bought["funding_cents"])
    assert bought["buy_in_cents"] > stopped


def test_the_composite_never_reaches_the_buy_in_deadline(bench):
    assert by_key(bench)["composite"]["bought_in"] == 0


def test_capacity_sweep_is_monotone_and_bounded(bench):
    totals = [row["total_cents"] for row in bench["capacity_sweep"]]
    assert totals == sorted(totals, reverse=True)
    assert bench["capacity_sweep"][0]["actions"] == 0
    assert bench["capacity_sweep"][-1]["actions"] > bench["capacity_sweep"][0]["actions"]


def test_the_first_six_touches_a_day_capture_most_of_the_value(bench):
    sweep = bench["capacity_sweep"]
    zero, six, top = sweep[0]["total_cents"], sweep[3]["total_cents"], sweep[-1]["total_cents"]
    assert (zero - six) * 100 > (zero - top) * 70


def test_no_spread_in_the_sweep_makes_the_buy_in_pay(bench):
    keys = by_key(bench)
    partial_total = keys["partial"]["total_cents"]
    rows = bench["spread_sweep"]
    assert len({row["bought_in"] for row in rows}) == 1
    assert all(row["total_cents"] > partial_total for row in rows)
    costs = [row["buy_in_cents"] for row in rows]
    assert costs == sorted(costs)


def test_size_aware_queue_order_is_what_matters(bench):
    keys = by_key(bench)
    rows = {row["priority"]: row for row in bench["priority_sweep"]}
    assert rows["exposure"]["total_cents"] < rows["arrival"]["total_cents"]
    assert rows["exposure"]["total_cents"] <= rows["largest"]["total_cents"] * 101 // 100


def test_the_results_dict_holds_no_floats(bench):
    def walk(node):
        if isinstance(node, dict):
            for value in node.values():
                yield from walk(value)
        elif isinstance(node, list):
            for value in node:
                yield from walk(value)
        else:
            yield node

    assert [value for value in walk(bench) if isinstance(value, float)] == []


def test_write_results_is_byte_identical_on_a_second_write(tmp_path):
    write_results(tmp_path)
    first = (tmp_path / "summary.json").read_bytes()
    write_results(tmp_path)
    assert (tmp_path / "summary.json").read_bytes() == first
    assert write_results(tmp_path) == tmp_path


def test_writing_to_a_given_directory_leaves_the_committed_results_alone(tmp_path):
    before = (RESULTS / "summary.json").read_bytes()
    write_results(tmp_path)
    assert (RESULTS / "summary.json").read_bytes() == before


def test_a_policy_with_no_chase_equals_the_zero_capacity_row(bench):
    keys = by_key(bench)
    zero = Policy("zero", "zero", partial=True, recall=True)
    row = measure(bench_book(), zero)
    assert row["total_cents"] == bench["capacity_sweep"][0]["total_cents"]


def bench_book():
    from settlefail.book import build_book
    return build_book()


def test_the_documented_command_prints_the_same_dict():
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    proc = subprocess.run(
        [sys.executable, "-m", "settlefail.cli", "show", "--json"],
        cwd=ROOT, capture_output=True, text=True, env=env, timeout=300,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data == run()
