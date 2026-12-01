"""Offline tests for tools/repo_meta.py.

No network: drift() is pure, and the live fetch is exercised by hand with --live.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import repo_meta  # noqa: E402


def entry(name: str = "demo", desc: str | None = None, topics: list[str] | None = None) -> dict:
    return {
        "repo": name,
        "description": desc if desc is not None else "A test repo that measures one thing and says so plainly.",
        "topics": topics if topics is not None else ["fintech", "payments", "python"],
    }


def test_committed_state_is_valid() -> None:
    problems = repo_meta.validate(repo_meta.load())
    assert problems == [], problems


def test_short_description_is_rejected() -> None:
    problems = repo_meta.validate({"repos": [entry(desc="too short")]})
    assert any("chars" in p for p in problems)


def test_em_dash_is_rejected() -> None:
    desc = "A repo about settlement \u2014 and the dash that is not allowed here at all."
    problems = repo_meta.validate({"repos": [entry(desc=desc)]})
    assert any("dash" in p for p in problems)


def test_topic_rules() -> None:
    assert any("lowercase" in p for p in repo_meta.validate({"repos": [entry(topics=["Fintech", "payments", "python"])]} ))
    assert any("2 topics" in p or "need 3" in p for p in repo_meta.validate({"repos": [entry(topics=["fintech", "payments"])]}))
    assert any("duplicate" in p for p in repo_meta.validate({"repos": [entry(topics=["fintech", "fintech", "python"])]}))
    assert any("duplicate repo" in p for p in repo_meta.validate({"repos": [entry(), entry()]}))


def test_drift_on_clean_state_is_empty() -> None:
    desired = {"repos": [entry(), entry(name="second", topics=["llm", "agents", "python"])]}
    observed = {r["repo"]: {"description": r["description"], "topics": r["topics"]} for r in desired["repos"]}
    assert repo_meta.drift(desired, observed) == []


def test_drift_ignores_topic_order() -> None:
    desired = {"repos": [entry(topics=["fintech", "payments", "python"])]}
    observed = {"demo": {"description": entry()["description"], "topics": ["python", "fintech", "payments"]}}
    assert repo_meta.drift(desired, observed) == []


def test_drift_names_missing_and_extra_topics() -> None:
    desired = {"repos": [entry(topics=["fintech", "payments", "python"])]}
    observed = {"demo": {"description": entry()["description"], "topics": ["fintech", "agents", "payments"]}}
    reported = repo_meta.drift(desired, observed)
    assert len(reported) == 1
    assert "missing python" in reported[0]
    assert "extra agents" in reported[0]


def test_drift_catches_description_change_and_absent_repo() -> None:
    desired = {"repos": [entry(), entry(name="gone")]}
    observed = {"demo": {"description": "Something else entirely, written later.", "topics": entry()["topics"]}}
    reported = repo_meta.drift(desired, observed)
    assert any("description differs" in r for r in reported)
    assert any("not found on GitHub" in r for r in reported)


def test_drift_is_deterministic() -> None:
    desired = {"repos": [entry(topics=["fintech", "payments", "python"])]}
    observed = {"demo": {"description": "x" * 50, "topics": ["zebra", "yak", "xenon"]}}
    first, second = repo_meta.drift(desired, observed), repo_meta.drift(desired, observed)
    assert first == second
    assert json.loads(json.dumps(first)) == first


def clean_observed(desired: dict) -> dict:
    return {r["repo"]: {"description": r["description"], "topics": r["topics"]} for r in desired["repos"]}


def test_public_repo_that_nobody_declared_is_drift() -> None:
    """The defect: a repo promoted today passed --live because the walk was one sided."""
    desired = {"repos": [entry()]}
    observed = clean_observed(desired)
    reported = repo_meta.drift(desired, observed, ["demo", "promoted-today"])
    assert reported == ["promoted-today: public on GitHub but not declared"]


def test_excluded_repo_with_a_reason_is_not_drift() -> None:
    desired = {
        "repos": [entry()],
        "excluded": [{"repo": "scratch-fork", "reason": "someone else's project, forked for one patch"}],
    }
    assert repo_meta.drift(desired, clean_observed(desired), ["demo", "scratch-fork"]) == []


def test_stale_exclusion_is_drift() -> None:
    """An exemption for a repo that is gone rots into a permanent gap in the check."""
    desired = {
        "repos": [entry()],
        "excluded": [{"repo": "deleted-repo", "reason": "retired project, kept private forever"}],
    }
    (reported,) = repo_meta.drift(desired, clean_observed(desired), ["demo"])
    assert reported == "deleted-repo: excluded but not public on GitHub"


def test_exclusion_rules_are_validated() -> None:
    bad = {"repos": [entry()], "excluded": [{"repo": "demo", "reason": "declared and excluded both at once"}]}
    assert any("both declared and excluded" in p for p in repo_meta.validate(bad))
    silent = {"repos": [entry()], "excluded": [{"repo": "scratch"}]}
    assert any("written reason" in p for p in repo_meta.validate(silent))
    assert repo_meta.validate({"repos": [entry()], "excluded": []}) == []


def completed(returncode: int = 0, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(["gh"], returncode, stdout, stderr)


def test_list_public_filters_private_and_sorts() -> None:
    payload = json.dumps(
        [
            {"name": "zeta", "isPrivate": False},
            {"name": "hidden", "isPrivate": True},
            {"name": "alpha", "isPrivate": False},
        ]
    )

    def run(*args: str, **_: object) -> subprocess.CompletedProcess:
        assert args[:2] == ("repo", "list")
        return completed(0, payload)

    assert repo_meta.list_public("someone", run=run) == ["alpha", "zeta"]


def test_list_public_failure_raises_instead_of_returning_nothing() -> None:
    """An expired token is not a verdict that the account has no repos."""
    def run(*args: str, **_: object) -> subprocess.CompletedProcess:
        return completed(1, "", "gh: HTTP 401: Bad credentials")

    try:
        repo_meta.list_public("someone", run=run)
    except repo_meta.SurfaceError as exc:
        assert "401" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("a failed listing must not pass silently")


def test_live_without_a_verdict_exits_1(monkeypatch, capsys) -> None:
    def boom(*args: str, **_: object) -> list[str]:
        raise repo_meta.SurfaceError("cannot list repos for peebee1: HTTP 403 rate limit")

    monkeypatch.setattr(repo_meta, "list_public", boom)
    assert repo_meta.main(["--live"]) == 1
    out = capsys.readouterr().out
    assert "no verdict" in out
    assert "live ok" not in out


def test_fetch_live_separates_a_gone_repo_from_an_unreadable_one(tmp_path, monkeypatch) -> None:
    state = tmp_path / "repo_meta.json"
    state.write_text(json.dumps({"repos": [entry(name="here"), entry(name="renamed")]}))
    monkeypatch.setattr(repo_meta, "STATE", state)

    def run(*args: str, **_: object) -> subprocess.CompletedProcess:
        if args[1].endswith("/renamed"):
            return completed(1, "", "gh: Not Found (HTTP 404)")
        if args[1].endswith("/topics"):
            return completed(0, json.dumps({"names": ["fintech", "payments", "python"]}))
        return completed(0, json.dumps({"description": entry()["description"]}))

    observed = repo_meta.fetch_live(run=run)
    assert observed["renamed"] is None
    assert observed["here"]["topics"] == ["fintech", "payments", "python"]

    def throttled(*args: str, **_: object) -> subprocess.CompletedProcess:
        return completed(1, "", "gh: API rate limit exceeded (HTTP 403)")

    try:
        repo_meta.fetch_live(run=throttled)
    except repo_meta.SurfaceError as exc:
        assert "rate limit" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("a throttled read must not be read as a deleted repo")
