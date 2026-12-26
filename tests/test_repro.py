"""The reproducibility gate has to fail when a number is edited, not only when it is absent."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import repro  # noqa: E402

EMIT = '''\
import json
from pathlib import Path

out = Path("results")
out.mkdir(exist_ok=True)
(out / "summary.json").write_text(json.dumps({"net": 1234, "trades": 7}, indent=2) + "\\n")
(out / "timing.json").write_text(json.dumps({"modes": {"naive": 2.0, "reserve": 5.0}}, indent=2) + "\\n")
'''

ENTRY = {
    "steps": [
        {
            "argv": ["python", "emit.py"],
            "byte": ["results/summary.json"],
            "structure": ["results/timing.json"],
        }
    ]
}


def make_artifact(tmp_path: Path, name: str = "art") -> Path:
    art = tmp_path / name
    (art / "results").mkdir(parents=True)
    (art / "emit.py").write_text(EMIT, encoding="utf-8")
    (art / "results" / "summary.json").write_text(
        json.dumps({"net": 1234, "trades": 7}, indent=2) + "\n", encoding="utf-8"
    )
    (art / "results" / "timing.json").write_text(
        json.dumps({"modes": {"naive": 2.0, "reserve": 5.0}}, indent=2) + "\n", encoding="utf-8"
    )
    return art


def test_clean_artifact_reproduces(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    report = repro.reproduce(art, ENTRY)
    assert report.ok, report.failures
    assert report.compared == 2


def test_edited_number_fails(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    committed = art / "results" / "summary.json"
    committed.write_text(json.dumps({"net": 1235, "trades": 7}, indent=2) + "\n", encoding="utf-8")
    report = repro.reproduce(art, ENTRY)
    assert not report.ok
    assert "results/summary.json: committed file does not reproduce from code" in report.failures


def test_missing_key_in_timing_file_fails(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    timing = art / "results" / "timing.json"
    timing.write_text(json.dumps({"modes": {"naive": 2.0}}, indent=2) + "\n", encoding="utf-8")
    report = repro.reproduce(art, ENTRY)
    assert not report.ok
    assert any("unexpected keys in produced output: reserve" in f for f in report.failures)


def test_timing_value_drift_is_reported_not_gated(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    timing = art / "results" / "timing.json"
    timing.write_text(
        json.dumps({"modes": {"naive": 9.0, "reserve": 5.0}}, indent=2) + "\n", encoding="utf-8"
    )
    report = repro.reproduce(art, ENTRY)
    assert report.ok, report.failures
    assert any("modes.naive" in d for d in report.drift)


def test_produced_but_uncommitted_fails(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    (art / "results" / "timing.json").unlink()
    entry = {"steps": [dict(ENTRY["steps"][0], structure=[], byte=["results/timing.json"])]}
    report = repro.reproduce(art, entry)
    assert not report.ok
    assert "results/timing.json: produced but not committed" in report.failures


def test_committed_file_the_command_never_writes_fails(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    (art / "results" / "stale.json").write_text("{}\n", encoding="utf-8")
    entry = {"steps": [dict(ENTRY["steps"][0], structure=[], byte=["results/stale.json"])]}
    report = repro.reproduce(art, entry)
    assert not report.ok
    assert "results/stale.json: not produced by the command" in report.failures


def test_failing_command_is_not_a_pass(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    (art / "emit.py").write_text("raise SystemExit(3)\n", encoding="utf-8")
    report = repro.reproduce(art, ENTRY)
    assert not report.ok
    assert any("exited 3" in f for f in report.failures)


def test_reproduce_leaves_committed_files_untouched(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    before = {p.name: p.read_bytes() for p in (art / "results").iterdir()}
    repro.reproduce(art, ENTRY)
    after = {p.name: p.read_bytes() for p in (art / "results").iterdir()}
    assert before == after


def test_every_artifact_has_a_manifest_entry() -> None:
    manifest = repro.load_manifest()
    on_disk = sorted(p.name for p in (ROOT / "artifacts").iterdir() if p.is_dir())
    covered = sorted(Path(k).name for k in manifest)
    assert on_disk == covered, "artifacts without a repro entry, or entries for deleted artifacts"


def test_manifest_entries_point_at_real_outputs() -> None:
    manifest = repro.load_manifest()
    for key, entry in manifest.items():
        base = ROOT / key
        assert base.is_dir(), key
        for step in entry["steps"]:
            assert step["argv"], key
            for group in ("byte", "structure"):
                for rel in step.get(group, []):
                    assert (base / rel).is_file(), f"{key} {rel} listed as {group} but not committed"


@pytest.mark.parametrize("unknown", ["artifacts", "tools"])
def test_unknown_directory_has_no_entry(unknown: str) -> None:
    assert repro.entry_for(ROOT / unknown, repro.load_manifest()) is None


def test_gate_g3_fails_without_a_manifest_entry(tmp_path: Path) -> None:
    import gate

    art = tmp_path / "unlisted"
    (art / "results").mkdir(parents=True)
    (art / "results" / "summary.json").write_text("{}\n", encoding="utf-8")
    ok, detail = gate.check_reproducible(art)
    assert not ok
    assert "no entry in tools/repro_manifest.json" in detail


def test_gate_g3_fails_when_a_number_was_edited(tmp_path: Path) -> None:
    import gate

    art = make_artifact(tmp_path)
    monkeypatch_entry = dict(ENTRY)
    (art / "results" / "summary.json").write_text(
        json.dumps({"net": 9999, "trades": 7}, indent=2) + "\n", encoding="utf-8"
    )
    real_entry_for = gate.repro.entry_for
    gate.repro.entry_for = lambda base, manifest: monkeypatch_entry
    try:
        ok, detail = gate.check_reproducible(art)
    finally:
        gate.repro.entry_for = real_entry_for
    assert not ok
    assert "results do not reproduce" in detail


def test_committed_results_file_nobody_declares_fails(tmp_path: Path) -> None:
    """Listing a file is what gates it. An unlisted file is a number with no re-derivation."""
    art = make_artifact(tmp_path)
    (art / "results" / "summary.md").write_text("# rendered\n", encoding="utf-8")
    report = repro.reproduce(art, ENTRY)
    assert not report.ok
    assert any(
        "results/summary.md: committed in an output directory but no step declares it" in f
        for f in report.failures
    )


def test_declared_file_missing_from_disk_fails(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    (art / "results" / "timing.json").unlink()
    report = repro.reproduce(art, ENTRY)
    assert any(
        "results/timing.json: declared in the manifest but not committed" in f
        for f in report.failures
    )


def test_coverage_ignores_bytecode_in_results(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    (art / "results" / "__pycache__").mkdir()
    (art / "results" / "__pycache__" / "x.cpython-312.pyc").write_bytes(b"\x00")
    undeclared, missing = repro.coverage(art, ENTRY)
    assert undeclared == [] and missing == []


def test_coverage_sees_nested_results_directories(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    nested = art / "results" / "tables"
    nested.mkdir()
    (nested / "legs.csv").write_text("a,b\n", encoding="utf-8")
    undeclared, _ = repro.coverage(art, ENTRY)
    assert undeclared == ["results/tables/legs.csv"]


def test_gate_g3_fails_on_an_undeclared_results_file(tmp_path: Path) -> None:
    import gate

    art = make_artifact(tmp_path)
    (art / "results" / "summary.md").write_text("# rendered\n", encoding="utf-8")
    real_entry_for = gate.repro.entry_for
    gate.repro.entry_for = lambda base, manifest: ENTRY
    try:
        ok, detail = gate.check_reproducible(art)
    finally:
        gate.repro.entry_for = real_entry_for
    assert not ok
    assert "results/summary.md" in detail


def test_every_artifact_declares_every_committed_results_file() -> None:
    """The live guard: a new artifact cannot ship a results file nothing re-derives."""
    manifest = repro.load_manifest()
    problems = []
    for key, entry in manifest.items():
        undeclared, missing = repro.coverage(ROOT / key, entry)
        problems += [f"{key}{rel}" for rel in undeclared]
        problems += [f"{key}{rel} declared but absent" for rel in missing]
    assert problems == [], problems


def test_all_volatile_entry_compares_nothing_and_fails(tmp_path: Path) -> None:
    """The volatile class is for a timing column, not for the numbers the README quotes."""
    art = make_artifact(tmp_path)
    (art / "results" / "summary.json").write_text(
        json.dumps({"net": 999999, "trades": 7}, indent=2) + "\n", encoding="utf-8"
    )
    entry = {
        "steps": [
            {
                "argv": ["python", "emit.py"],
                "volatile": ["results/summary.json", "results/timing.json"],
            }
        ]
    }
    report = repro.reproduce(art, entry)
    assert not report.ok
    assert report.compared == 0
    assert any("no committed file is compared" in f for f in report.failures), report.failures


def test_manifest_entry_without_outputs_fails(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    report = repro.reproduce(art, {"steps": [{"argv": ["python", "emit.py"]}]})
    assert not report.ok
    assert any("manifest entry declares no outputs" in f for f in report.failures)


def test_missing_artifact_directory_is_reported_not_raised(tmp_path: Path) -> None:
    """A manifest key that outlived its directory used to crash `repro.py --all`."""
    report = repro.reproduce(
        tmp_path / "gone",
        {"steps": [{"argv": ["python", "emit.py"], "byte": ["results/summary.json"]}]},
        workdir=tmp_path / "work",
    )
    assert not report.ok
    assert report.failures == ["artifact directory does not exist"]


def test_gate_g3_fails_when_an_entry_compares_nothing(tmp_path: Path) -> None:
    import gate

    art = make_artifact(tmp_path)
    entry = {
        "steps": [
            {
                "argv": ["python", "emit.py"],
                "volatile": ["results/summary.json", "results/timing.json"],
            }
        ]
    }
    real_entry_for = gate.repro.entry_for
    gate.repro.entry_for = lambda base, manifest: entry
    try:
        ok, detail = gate.check_reproducible(art)
    finally:
        gate.repro.entry_for = real_entry_for
    assert not ok
    assert "no committed file is compared" in detail


def test_every_manifest_entry_compares_at_least_one_file() -> None:
    """The live guard: no artifact may declare its whole results set volatile."""
    problems = []
    for key, entry in repro.load_manifest().items():
        compared = sum(
            len(step.get("byte") or []) + len(step.get("structure") or [])
            for step in entry.get("steps") or []
        )
        if compared == 0:
            problems.append(key)
    assert problems == [], f"entries that compare nothing: {problems}"


@pytest.mark.parametrize("name", repro.OUTPUT_DIRS)
def test_coverage_walks_every_output_dir_the_gate_accepts(tmp_path: Path, name: str) -> None:
    """gate.check_results accepts results/, bench/ and eval/ as measured output.

    coverage() used to enumerate only results/, so a file committed under bench/ or
    eval/ that no manifest step declared was invisible to G3.
    """
    art = make_artifact(tmp_path / name)
    (art / name).mkdir(exist_ok=True)
    (art / name / "stray.json").write_text("{}\n", encoding="utf-8")
    undeclared, _ = repro.coverage(art, ENTRY)
    assert f"{name}/stray.json" in undeclared


def test_gate_g3_fails_on_an_undeclared_bench_file(tmp_path: Path) -> None:
    import gate

    art = make_artifact(tmp_path / "bench-art")
    (art / "bench").mkdir()
    (art / "bench" / "summary.json").write_text('{"net": 1}\n', encoding="utf-8")
    (art / "bench" / "stray.csv").write_text("a,b\n", encoding="utf-8")
    entry = {"steps": [{"argv": ["python", "emit.py"], "byte": ["bench/summary.json"]}]}
    real_entry_for = gate.repro.entry_for
    gate.repro.entry_for = lambda base, manifest: entry
    try:
        ok, detail = gate.check_reproducible(art)
    finally:
        gate.repro.entry_for = real_entry_for
    assert not ok
    assert "bench/stray.csv" in detail


def add_extra_output(art: Path, rel: str = "results/extra.json") -> None:
    """Point the artifact's command at a second results file nobody committed."""
    extra_parent = (art / rel).parent
    emit = (art / "emit.py").read_text(encoding="utf-8")
    emit += (
        "\n"
        f"extra = Path({str(extra_parent.relative_to(art))!r})\n"
        "extra.mkdir(parents=True, exist_ok=True)\n"
        f"(Path({rel!r})).write_text(json.dumps({{\"unpublished\": 99}}, indent=2) + \"\\n\")\n"
    )
    (art / "emit.py").write_text(emit, encoding="utf-8")


def test_file_the_command_writes_but_nobody_commits_fails(tmp_path: Path) -> None:
    """coverage() compares the committed tree with the manifest; the produced set was a third side.

    A command that starts writing a results file nobody commits leaves the published
    record incomplete, and neither the declared loops nor coverage() can see it.
    """
    art = make_artifact(tmp_path)
    add_extra_output(art)
    report = repro.reproduce(art, ENTRY)
    assert not report.ok
    assert (
        "results/extra.json: produced by the command but not committed, "
        "so the published results are incomplete"
    ) in report.failures, report.failures
    assert report.compared == 2


def test_gate_g3_fails_on_a_produced_but_uncommitted_file(tmp_path: Path) -> None:
    import gate

    art = make_artifact(tmp_path)
    add_extra_output(art)
    real_entry_for = gate.repro.entry_for
    gate.repro.entry_for = lambda base, manifest: ENTRY
    try:
        ok, detail = gate.check_reproducible(art)
    finally:
        gate.repro.entry_for = real_entry_for
    assert not ok
    assert "results/extra.json: produced by the command but not committed" in detail


def test_produced_file_in_a_nested_output_directory_is_caught(tmp_path: Path) -> None:
    art = make_artifact(tmp_path)
    add_extra_output(art, "bench/tables/legs.csv")
    report = repro.reproduce(art, ENTRY)
    assert not report.ok
    assert any(
        f.startswith("bench/tables/legs.csv: produced by the command but not committed")
        for f in report.failures
    ), report.failures


def test_an_undeclared_file_already_committed_is_reported_once(tmp_path: Path) -> None:
    """The mirror case must not double count: committed and produced is one undeclared file."""
    art = make_artifact(tmp_path)
    add_extra_output(art)
    (art / "results" / "extra.json").write_text('{"unpublished": 99}\n', encoding="utf-8")
    report = repro.reproduce(art, ENTRY)
    assert not report.ok
    undeclared = [f for f in report.failures if "no step declares it" in f]
    produced = [f for f in report.failures if "produced by the command" in f]
    assert len(undeclared) == 1 and produced == [], report.failures
