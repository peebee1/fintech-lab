#!/usr/bin/env python3
"""Check that state/ledger.json, state/backlog.json and state/hardening.json agree.

The ledger is the public record of ships. The other two files are the queues that feed
it. All three are edited by hand at the end of a run and nothing had ever compared
them, so they had already drifted: two build ids in the ledger matched no queue item,
two queue items marked shipped had no ledger row, and one harden id in the ledger had
no queue item while three queue items had no ledger row. The dashboard, which counts
the ledger, therefore published 19 fixes while the hardening queue recorded 21 shipped,
and the selector could offer a backlog item already built under another id.

One id per ship, with two documented exceptions that exist in the committed record:
a backlog item keeps its idea id and resolves to a ledger build row by its `artifact`
path as well as by id, because ideas were renamed when they were built.

Usage:
    python3 tools/state_check.py                # exit 1 naming every disagreement
    python3 tools/state_check.py --json
    python3 tools/state_check.py --state DIR    # check another state directory
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANES = ("build", "harden")


def norm(path: str | None) -> str:
    return (path or "").rstrip("/")


def load(state: Path) -> tuple[dict, dict, dict]:
    return tuple(
        json.loads((state / name).read_text(encoding="utf-8"))
        for name in ("ledger.json", "backlog.json", "hardening.json")
    )


def backlog_matches(item: dict, row: dict) -> bool:
    """A queue item resolves to a ledger row by id, or by the artifact path it records."""
    if item.get("id") == row.get("id"):
        return True
    artifact = norm(item.get("artifact"))
    return bool(artifact) and artifact == norm(row.get("path"))


def closed_ids(ledger: dict) -> set[str]:
    out: set[str] = set()
    for key in ("parked", "failed"):
        for entry in ledger.get(key) or []:
            if isinstance(entry, dict) and entry.get("id"):
                out.add(entry["id"])
            elif isinstance(entry, str):
                out.add(entry)
    return out


def state_problems(
    ledger: dict, backlog: dict, hardening: dict, root: Path | None = None
) -> list[str]:
    """Every place the three state files disagree. Empty list means consistent."""
    problems: list[str] = []
    shipped = ledger.get("shipped") or []
    build_rows = [s for s in shipped if s.get("lane") == "build"]
    harden_rows = [s for s in shipped if s.get("lane") == "harden"]

    ids = [s.get("id") for s in shipped]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        problems.append(f"ledger: duplicate id {dup}")

    # Two rows under different ids can claim one artifact directory. Both checks
    # only looked at ids and at each path alone, so a second build row pointing
    # at an artifact another ship already claims passed state_check and
    # gate --ledger (which printed more agreeing counts than published paths)
    # while the dashboard counted one directory as two ships.
    cited = [norm(s.get("path")) for s in build_rows]
    for dup in sorted({p for p in cited if p and cited.count(p) > 1}):
        which = [s.get("id") for s in build_rows if norm(s.get("path")) == dup]
        problems.append(
            f"ledger: build ships {', '.join(which)} all point at {dup}, "
            f"so one artifact is counted {len(which)} times"
        )
    for row in shipped:
        if row.get("lane") not in LANES:
            problems.append(f"ledger: {row.get('id')} has unknown lane {row.get('lane')!r}")
    dates = [s.get("date", "") for s in shipped]
    for prev, cur in zip(dates, dates[1:]):
        if cur < prev:
            problems.append(f"ledger: date goes backwards at {cur} after {prev}")
    if root is not None:
        for row in shipped:
            rel = row.get("path")
            if rel and not (root / rel).exists():
                problems.append(f"ledger: {row.get('id')} points at {rel}, which does not exist")
        for entry in (ledger.get("parked") or []) + (ledger.get("failed") or []):
            if isinstance(entry, dict):
                rel = entry.get("path")
                if rel and not (root / rel).exists():
                    problems.append(
                        f"ledger: {entry.get('id')} parked at {rel}, which does not exist"
                    )

    # A build ship is a directory of code, a suite and a number. The path check
    # above only ran on a non-empty path (`if rel and ...`), so a build row with
    # no path at all passed here and gate.py --ledger skipped it like a harden
    # row: the dashboard counted it as a ship and nothing collected its suite.
    for row in build_rows:
        rel = norm(row.get("path"))
        if not rel:
            problems.append(
                f"ledger: build ship {row.get('id')} has no artifact path, "
                "so nothing publishes its code or its number"
            )
        elif not rel.startswith("artifacts/"):
            problems.append(
                f"ledger: build ship {row.get('id')} points at {rel}, "
                "not an artifact directory under artifacts/"
            )

    backlog_items = backlog.get("items") or []
    backlog_shipped = [i for i in backlog_items if i.get("status") == "shipped"]

    for row in build_rows:
        hits = [i for i in backlog_shipped if backlog_matches(i, row)]
        if not hits:
            wrong = [i for i in backlog_items if backlog_matches(i, row)]
            if wrong:
                problems.append(
                    f"ledger: build ship {row.get('id')} matches backlog item "
                    f"{wrong[0].get('id')} with status {wrong[0].get('status')}, not shipped"
                )
            else:
                problems.append(
                    f"ledger: build ship {row.get('id')} has no shipped item in backlog.json"
                )
            continue
        item = hits[0]
        when = item.get("shipped")
        if when and when != row.get("date"):
            problems.append(
                f"ledger: {row.get('id')} dated {row.get('date')}, "
                f"backlog item {item.get('id')} says {when}"
            )
    for item in backlog_shipped:
        if not any(backlog_matches(item, row) for row in build_rows):
            problems.append(
                f"backlog: {item.get('id')} is shipped but the ledger has no build row for it"
            )

    harden_items = hardening.get("items") or []
    # One id, one row, in both queues: a duplicated id in either queue passed this
    # check and the selector offered the same item twice.
    for name, items in (("backlog", backlog_items), ("hardening", harden_items)):
        qids = [i.get("id") for i in items]
        for dup in sorted({i for i in qids if i and qids.count(i) > 1}):
            problems.append(
                f"{name}: id {dup} appears {qids.count(dup)} times, "
                "so the queue offers one item under two rows"
            )
    harden_by_id = {i.get("id"): i for i in harden_items}
    for row in harden_rows:
        item = harden_by_id.get(row.get("id"))
        if item is None:
            problems.append(
                f"ledger: harden ship {row.get('id')} has no item in hardening.json"
            )
            continue
        if item.get("status") != "shipped":
            problems.append(
                f"ledger: harden ship {row.get('id')} is still {item.get('status')} "
                "in hardening.json"
            )
            continue
        when = item.get("shipped")
        if when and when != row.get("date"):
            problems.append(
                f"ledger: {row.get('id')} dated {row.get('date')}, "
                f"hardening item says {when}"
            )
    for item in harden_items:
        if item.get("status") != "shipped":
            continue
        if not any(row.get("id") == item.get("id") for row in harden_rows):
            problems.append(
                f"hardening: {item.get('id')} is shipped but the ledger has no harden row for it"
            )

    already_closed = closed_ids(ledger)
    for item in backlog_items:
        if item.get("status") in {"queued", "proposed"} and item.get("id") in already_closed:
            problems.append(
                f"backlog: {item.get('id')} is {item.get('status')} and also recorded "
                "as parked or failed in the ledger, so the selector offers it again"
            )
    # The same rule on the hardening queue. It was applied to backlog only, so a
    # harden pick whose gate failed twice stayed queued in hardening.json, the
    # selector offered it again on the next harden day, and this check passed the
    # whole time. One id cannot be both closed in the ledger and open in a queue.
    for item in harden_items:
        if item.get("status") in {"queued", "proposed"} and item.get("id") in already_closed:
            problems.append(
                f"hardening: {item.get('id')} is {item.get('status')} and also recorded "
                "as parked or failed in the ledger, so the selector offers it again"
            )

    for row in shipped:
        if row.get("promoted") and not (row.get("promoted_url") and row.get("promoted_date")):
            problems.append(
                f"ledger: {row.get('id')} is marked promoted without promoted_url "
                "and promoted_date"
            )

    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--state", default=None, help="directory holding the three state files")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    state = Path(args.state).expanduser().resolve() if args.state else ROOT / "state"
    root = state.parent
    ledger, backlog, hardening = load(state)
    problems = state_problems(ledger, backlog, hardening, root=root)

    shipped = ledger.get("shipped") or []
    detail = (
        f"{len(shipped)} ships "
        f"({sum(1 for s in shipped if s.get('lane') == 'build')} build, "
        f"{sum(1 for s in shipped if s.get('lane') == 'harden')} harden), "
        f"{sum(1 for i in backlog.get('items') or [] if i.get('status') == 'shipped')} "
        "backlog shipped, "
        f"{sum(1 for i in hardening.get('items') or [] if i.get('status') == 'shipped')} "
        "hardening shipped"
    )
    if args.json:
        print(json.dumps({"ok": not problems, "detail": detail, "problems": problems}, indent=2))
    elif problems:
        print(f"FAIL  state  {len(problems)} disagreement(s)")
        for item in problems:
            print(f"      {item}")
    else:
        print(f"PASS  state  {detail}")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
