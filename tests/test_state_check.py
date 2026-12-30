"""The three state files describe the same work, and nothing had compared them.

The ledger is the public record. backlog.json and hardening.json are the queues that
feed it, and all three are edited by hand at the end of a run. They had drifted on 8
records: 2 build ids the ledger used that no queue item matched, 2 shipped queue items
with no ledger row, 1 harden id with no queue item and 3 shipped queue items with no
ledger row. These tests pin every rule the check applies, and a guard that fails if the
check is ever dropped from CI.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import state_check  # noqa: E402


def build_row(day="2026-12-01", id="thing", path="artifacts/2026-12-01-thing/", **extra):
    row = {
        "date": day,
        "id": id,
        "lane": "build",
        "title": "a build",
        "thesis": "a claim",
        "path": path,
        "theme": "money-movement",
        "score": 4.5,
        "tests": {"passed": 10, "failed": 0},
        "url": "",
        "promoted": False,
    }
    row.update(extra)
    return row


def harden_row(day="2026-12-01", id="h-thing", **extra):
    row = {
        "date": day,
        "id": id,
        "lane": "harden",
        "title": "a fix",
        "thesis": "a claim",
        "path": "",
        "theme": "quality",
        "score": None,
        "tests": {"passed": 1, "failed": 0},
        "url": "",
        "promoted": False,
    }
    row.update(extra)
    return row


def ledger(*rows, parked=None, failed=None):
    return {"shipped": list(rows), "parked": parked or [], "failed": failed or []}


def backlog(*items):
    return {"items": list(items)}


def backlog_item(id="thing", status="shipped", **extra):
    item = {"id": id, "title": "an idea", "status": status}
    item.update(extra)
    return item


def hardening(*items):
    return {"items": list(items)}


def hardening_item(id="h-thing", status="shipped", shipped="2026-12-01"):
    return {"id": id, "status": status, "shipped": shipped, "repo": "x", "title": "a fix"}


def test_committed_state_is_consistent():
    ledger_doc, backlog_doc, hardening_doc = state_check.load(ROOT / "state")
    assert state_check.state_problems(ledger_doc, backlog_doc, hardening_doc, root=ROOT) == []
    shipped = ledger_doc["shipped"]
    assert len(shipped) == 64
    assert sum(1 for s in shipped if s["lane"] == "build") == 36
    assert sum(1 for s in shipped if s["lane"] == "harden") == 28
    assert sum(1 for i in backlog_doc["items"] if i["status"] == "shipped") == 36
    assert sum(1 for i in hardening_doc["items"] if i["status"] == "shipped") == 28
    assert all(
        s.get("path", "").startswith("artifacts/")
        for s in shipped
        if s["lane"] == "build"
    )


def test_a_build_row_with_no_queue_item_is_named():
    problems = state_check.state_problems(ledger(build_row()), backlog(), hardening())
    assert any("thing" in p and "no shipped item in backlog.json" in p for p in problems)


def test_a_backlog_item_resolves_by_the_artifact_path_it_records():
    item = backlog_item(id="idea-six", artifact="artifacts/2026-12-01-thing/")
    assert state_check.state_problems(ledger(build_row()), backlog(item), hardening()) == []


def test_a_shipped_backlog_item_with_no_ledger_row_is_named():
    problems = state_check.state_problems(ledger(), backlog(backlog_item()), hardening())
    assert any("backlog" in p and "no build row" in p for p in problems)


def test_a_ledger_row_whose_queue_item_is_not_shipped_is_named():
    item = backlog_item(status="queued")
    problems = state_check.state_problems(ledger(build_row()), backlog(item), hardening())
    assert any("status queued, not shipped" in p for p in problems)


def test_a_date_mismatch_between_ledger_and_backlog_is_named():
    item = backlog_item(shipped="2026-11-30")
    problems = state_check.state_problems(ledger(build_row()), backlog(item), hardening())
    assert any("dated 2026-12-01" in p and "2026-11-30" in p for p in problems)


def test_a_harden_row_with_no_hardening_item_is_named():
    problems = state_check.state_problems(ledger(harden_row()), backlog(), hardening())
    assert any("h-thing" in p and "no item in hardening.json" in p for p in problems)


def test_a_shipped_hardening_item_with_no_ledger_row_is_named():
    problems = state_check.state_problems(
        ledger(), backlog(), hardening(hardening_item())
    )
    assert any("hardening" in p and "no harden row" in p for p in problems)


def test_a_harden_row_whose_item_is_still_queued_is_named():
    problems = state_check.state_problems(
        ledger(harden_row()), backlog(), hardening(hardening_item(status="queued"))
    )
    assert any("still queued" in p for p in problems)


def test_a_harden_date_mismatch_is_named():
    problems = state_check.state_problems(
        ledger(harden_row()), backlog(), hardening(hardening_item(shipped="2026-11-30"))
    )
    assert any("h-thing" in p and "2026-11-30" in p for p in problems)


def test_a_failed_or_parked_id_cannot_stay_queued():
    doc = ledger(failed=[{"id": "thing", "path": "artifacts/2026-12-01-thing/"}])
    item = backlog_item(status="queued")
    problems = state_check.state_problems(doc, backlog(item), hardening())
    assert any("offers it again" in p for p in problems)


def test_a_failed_harden_id_cannot_stay_queued():
    doc = ledger(failed=[{"id": "h-thing", "reason": "gate failed twice"}])
    problems = state_check.state_problems(doc, backlog(), hardening(hardening_item(status="queued")))
    assert any(
        p.startswith("hardening: h-thing is queued") and "offers it again" in p for p in problems
    )


def test_a_parked_harden_id_cannot_stay_proposed():
    doc = ledger(parked=[{"id": "h-thing", "reason": "no measurable claim"}])
    problems = state_check.state_problems(doc, backlog(), hardening(hardening_item(status="proposed")))
    assert any(
        p.startswith("hardening: h-thing is proposed") and "offers it again" in p for p in problems
    )


def test_a_failed_harden_item_marked_failed_is_consistent():
    doc = ledger(failed=[{"id": "h-thing", "reason": "gate failed twice"}])
    problems = state_check.state_problems(doc, backlog(), hardening(hardening_item(status="failed", shipped=None)))
    assert problems == []


def test_a_promoted_row_needs_a_url_and_a_date():
    row = build_row(promoted=True)
    problems = state_check.state_problems(ledger(row), backlog(backlog_item()), hardening())
    assert any("promoted without promoted_url" in p for p in problems)


def test_duplicate_id_and_backwards_date_are_named():
    rows = [build_row(day="2026-12-02"), build_row(day="2026-12-01")]
    items = [backlog_item(shipped="2026-12-02")]
    problems = state_check.state_problems(ledger(*rows), backlog(*items), hardening())
    assert any("duplicate id thing" in p for p in problems)
    assert any("date goes backwards" in p for p in problems)


def test_a_ledger_path_that_does_not_exist_is_named(tmp_path):
    row = build_row(path="artifacts/2026-12-01-gone/")
    item = backlog_item(artifact="artifacts/2026-12-01-gone/")
    problems = state_check.state_problems(
        ledger(row), backlog(item), hardening(), root=tmp_path
    )
    assert any("does not exist" in p for p in problems)


def test_a_build_row_with_no_artifact_path_is_named():
    row = build_row(path="")
    problems = state_check.state_problems(ledger(row), backlog(backlog_item()), hardening())
    assert any(
        "build ship thing has no artifact path" in p and "nothing publishes" in p
        for p in problems
    )


def test_a_build_row_missing_the_path_key_is_named():
    row = build_row()
    del row["path"]
    problems = state_check.state_problems(ledger(row), backlog(backlog_item()), hardening())
    assert any("build ship thing has no artifact path" in p for p in problems)


def test_a_build_row_pointing_outside_artifacts_is_named():
    row = build_row(path="tools/repro.py")
    problems = state_check.state_problems(ledger(row), backlog(backlog_item()), hardening())
    assert any(
        "points at tools/repro.py" in p and "not an artifact directory" in p
        for p in problems
    )


def test_two_build_rows_claiming_one_artifact_are_named():
    rows = [build_row(id="one"), build_row(id="two")]
    items = [
        backlog_item(id="one", artifact="artifacts/2026-12-01-thing/"),
        backlog_item(id="two", artifact="artifacts/2026-12-01-thing/"),
    ]
    problems = state_check.state_problems(ledger(*rows), backlog(*items), hardening())
    assert problems == [
        "ledger: build ships one, two all point at artifacts/2026-12-01-thing, "
        "so one artifact is counted 2 times"
    ]


def test_a_duplicate_id_in_the_backlog_queue_is_named():
    item = backlog_item(id="dup", status="queued")
    problems = state_check.state_problems(ledger(), backlog(item, dict(item)), hardening())
    assert any("backlog: id dup appears 2 times" in p for p in problems)


def test_a_duplicate_id_in_the_hardening_queue_is_named():
    item = hardening_item(id="h-dup", status="queued", shipped="")
    problems = state_check.state_problems(ledger(), backlog(), hardening(item, dict(item)))
    assert any("hardening: id h-dup appears 2 times" in p for p in problems)


def write_state(directory: Path, ledger_doc: dict, backlog_doc: dict, hardening_doc: dict):
    directory.mkdir(parents=True, exist_ok=True)
    for name, doc in (
        ("ledger.json", ledger_doc),
        ("backlog.json", backlog_doc),
        ("hardening.json", hardening_doc),
    ):
        (directory / name).write_text(json.dumps(doc, indent=2), encoding="utf-8")


def test_cli_exits_zero_on_consistent_state_and_one_on_drift(tmp_path, capsys):
    state = tmp_path / "state"
    (tmp_path / "artifacts" / "2026-12-01-thing").mkdir(parents=True)
    good = (
        ledger(build_row()),
        backlog(backlog_item()),
        hardening(),
    )
    write_state(state, *good)
    assert state_check.main(["--state", str(state)]) == 0
    assert "PASS  state  1 ships" in capsys.readouterr().out

    bad = (ledger(build_row(id="renamed")), backlog(backlog_item()), hardening())
    write_state(state, *bad)
    assert state_check.main(["--state", str(state)]) == 1
    out = capsys.readouterr().out
    assert "FAIL  state  2 disagreement(s)" in out
    assert "renamed" in out


def test_the_check_runs_in_ci():
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "tools/state_check.py" in workflow
