#!/usr/bin/env python3
"""Quality gate for an artifact or a repo directory.

Binary checks from RUBRIC.md section 1. Exit code 0 means shippable.
Exit code 1 means park it, do not push.

Usage:
    python3 tools/gate.py artifacts/2026-10-23-recon
    python3 tools/gate.py artifacts/2026-10-23-recon --json
    python3 tools/gate.py --ledger            # published test counts vs the suites
    python3 tools/gate.py --ledger state/ledger.json --json
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import repro  # noqa: E402

SKIP_DIRS = {".venv", "__pycache__", ".git", "node_modules", ".pytest_cache", ".mypy_cache"}
TEXT_SUFFIXES = {".py", ".md", ".json", ".toml", ".yaml", ".yml", ".txt", ".cfg", ".sh", ".html", ".csv"}
BINARY_PROBE = 8192

REQUIRED_SECTIONS = {
    "problem": r"^#{2,3}\s*.*\bproblem\b",
    "why": r"^#{2,3}\s*.*\b(why it matters|why)\b",
    "design": r"^#{2,3}\s*.*\b(design|how it works|approach)\b",
    "run": r"^#{2,3}\s*.*\b(run|quickstart|usage|getting started)\b",
    "results": r"^#{2,3}\s*.*\b(results|measurements|numbers)\b",
    "limits": r"^#{2,3}\s*.*\b(limits|limitations|what this does not do)\b",
    "next": r"^#{2,3}\s*.*\b(next|roadmap|what i would do next)\b",
}

SECRET_PATTERNS = [
    (r"sk-[A-Za-z0-9]{20,}", "OpenAI style key"),
    (r"ghp_[A-Za-z0-9]{20,}", "GitHub personal token"),
    (r"github_pat_[A-Za-z0-9_]{20,}", "GitHub fine grained token"),
    (r"AKIA[0-9A-Z]{16}", "AWS access key"),
    (r"xox[baprs]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key block"),
    (r"(?i)(api[_-]?key|secret|password)\s*[:=]\s*['\"][A-Za-z0-9/+_\-]{16,}['\"]", "hardcoded credential"),
    (r"(?i)bearer\s+[A-Za-z0-9\-._~+/]{24,}", "hardcoded bearer token"),
]


def looks_text(path: Path) -> bool:
    """Text vs binary from the bytes, not from the name."""
    try:
        with path.open("rb") as handle:
            return b"\x00" not in handle.read(BINARY_PROBE)
    except OSError:
        return False


def iter_files(base: Path):
    """Every text file under base, whatever it is called.

    This used to be decided by an extension allow list, and suffix is empty for
    `.env` and for `Makefile` (Path(".env").suffix == "") while `.env.local`
    carries `.local`. So the three names check_secrets exists to catch were
    dropped before the check could see them, and its own env file branch was
    unreachable code. A NUL probe on the first 8 KB separates text from binaries.
    """
    for path in sorted(base.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and looks_text(path):
            yield path


def check_readme(base: Path) -> tuple[bool, str]:
    readme = base / "README.md"
    if not readme.exists():
        return False, "no README.md"
    text = readme.read_text(encoding="utf-8", errors="ignore")
    missing = [
        name for name, pattern in REQUIRED_SECTIONS.items()
        if not re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    ]
    if missing:
        return False, f"README missing sections: {', '.join(missing)}"
    return True, "README has all required sections"


def check_secrets(base: Path) -> tuple[bool, str]:
    hits = []
    for path in iter_files(base):
        if path.name == ".env" or path.name.startswith(".env."):
            hits.append(f"{path.relative_to(base)} (env file)")
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for pattern, label in SECRET_PATTERNS:
            if re.search(pattern, text):
                hits.append(f"{path.relative_to(base)} ({label})")
    if hits:
        return False, "possible secrets: " + ", ".join(hits[:5])
    return True, "no secrets found"


def check_size(base: Path) -> tuple[bool, str]:
    loc = 0
    for path in base.rglob("*.py"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        loc += len(path.read_text(encoding="utf-8", errors="ignore").splitlines())
    if loc > 1500:
        return False, f"{loc} python lines, over the 1500 cap (split the idea)"
    return True, f"{loc} python lines"


def check_results(base: Path) -> tuple[bool, str]:
    for candidate in repro.OUTPUT_DIRS:
        directory = base / candidate
        if directory.is_dir() and any(p.is_file() for p in directory.rglob("*")):
            return True, f"measured output in {candidate}/"
    return False, "no results/, bench/, or eval/ output committed"


def check_reproducible(base: Path) -> tuple[bool, str]:
    """A committed number nobody re-derives is a number that can drift silently."""
    ok, detail = check_results(base)
    if not ok:
        return ok, detail
    entry = repro.entry_for(base, repro.load_manifest())
    if entry is None:
        return False, (
            f"{detail}, but no entry in tools/repro_manifest.json, "
            "so the committed numbers are never re-derived from code"
        )
    report = repro.reproduce(base, entry)
    if not report.ok:
        return False, "results do not reproduce: " + "; ".join(report.failures[:3])
    drift = f", {len(report.drift)} timing values drift" if report.drift else ""
    vol = f", {report.volatile} declared volatile" if report.volatile else ""
    return True, f"{detail}, {report.compared} files re-derived from code{vol}{drift}"


def _import_patterns(name: str) -> list[str]:
    """Line patterns that name module `name` in an import. Fallback for unparseable files.

    G6 matched only `import name` and `from name import ...`. The same module
    written `from urllib import request`, and a constant string handed to
    import_module or __import__, both passed the no-network gate, and no test
    exercised the check at all. The patterns still read only the token directly
    after import or from, so `import json, requests` and `import os; import
    requests` slipped past them, and a docstring line that began with `import
    requests` was read as an import.
    """
    escaped = re.escape(name)
    patterns = [rf"^[ \t]*(?:import|from)[ \t]+{escaped}\b"]
    if "." in name:
        package, _, leaf = name.partition(".")
        patterns.append(
            rf"^[ \t]*from[ \t]+{re.escape(package)}[ \t]+import[ \t]+[\(\w, \t]*\b{re.escape(leaf)}\b"
        )
    patterns.append(rf"\b(?:import_module|__import__)[ \t]*\([ \t]*['\"]{escaped}['\"]")
    return patterns


def _python_modules(text: str) -> set[str] | None:
    """Every module path a Python file imports, from the parse tree.

    A line regex cannot tell an import from a docstring, and it reads only the
    first name after `import`. The tree has both: Import covers `import json,
    requests`, ImportFrom covers `from urllib import request` and `from http
    import client`, and a call to import_module or __import__ with a constant
    string is read as the module it names. Returns None when the file does not
    parse, so the caller falls back to the line patterns.
    """
    try:
        tree = ast.parse(text.lstrip("\ufeff"))
    except (SyntaxError, ValueError):
        return None
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                continue  # relative import of a module inside the artifact
            base = node.module or ""
            if base:
                found.add(base)
            for alias in node.names:
                if alias.name != "*":
                    found.add(f"{base}.{alias.name}" if base else alias.name)
        elif isinstance(node, ast.Call):
            func = node.func
            called = (
                func.id if isinstance(func, ast.Name)
                else func.attr if isinstance(func, ast.Attribute)
                else ""
            )
            if called in {"import_module", "__import__"} and node.args:
                first = node.args[0]
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    found.add(first.value)
    return found


def _python_import_hits(text: str, banned: tuple[str, ...]) -> list[str]:
    """Which banned modules a Python file imports, by tree first and patterns second."""
    modules = _python_modules(text)
    if modules is None:
        return [
            name for name in banned
            if any(re.search(pattern, text, re.MULTILINE) for pattern in _import_patterns(name))
        ]
    return [
        name for name in banned
        if any(module == name or module.startswith(name + ".") for module in modules)
    ]


JS_SUFFIXES = {".js", ".mjs"}
MARKUP_SUFFIXES = {".html", ".htm"}
JS_NETWORK = [
    (r"\bfetch\s*\(", "fetch()"),
    (r"\bXMLHttpRequest\b", "XMLHttpRequest"),
    (r"\bnew\s+WebSocket\s*\(", "WebSocket"),
    (r"\bnew\s+EventSource\s*\(", "EventSource"),
    (r"\bnavigator\.sendBeacon\s*\(", "sendBeacon"),
]
MARKUP_REMOTE = [
    (r"<script[^>]*\bsrc\s*=\s*['\"]https?://", "remote script"),
    (r"<link[^>]*\bhref\s*=\s*['\"]https?://", "remote stylesheet"),
]


def _js_imports(text: str) -> list[str]:
    """Bare and remote module specifiers in a JS module.

    A relative path, an absolute path and a node: builtin resolve offline, the same
    way stdlib Python does. Any other specifier names a package or a host, which is
    the vendor dependency G6 bans.
    """
    out: list[str] = []
    pattern = r"""(?:\bfrom\s*|\bimport\s*\(?\s*)['"]([^'"]+)['"]"""
    for match in re.finditer(pattern, text):
        spec = match.group(1)
        if not spec.startswith((".", "/", "node:")):
            if spec not in out:
                out.append(spec)
    return out


def check_portable(base: Path) -> tuple[bool, str]:
    """A demo that needs the network is a demo that stops working. Tests and runtime only.

    The walk read *.py only, so the ES modules and page an artifact ships were never
    opened: the UI artifact's 5 front end files, the same module its pytest drives
    through node, passed G6 with a fetch() in them. Python imports, JS network calls
    and imports, and remote script tags are all read now.
    """
    banned = (
        "requests", "httpx", "aiohttp", "urllib.request", "http.client", "urllib3",
        "socket", "boto3", "openai", "anthropic",
    )
    hits = []
    for path in sorted(base.rglob("*")):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
            continue
        suffix = path.suffix.lower()
        if suffix != ".py" and suffix not in JS_SUFFIXES and suffix not in MARKUP_SUFFIXES:
            continue
        rel = path.relative_to(base).as_posix()
        text = path.read_text(encoding="utf-8", errors="ignore")
        if suffix == ".py":
            for name in _python_import_hits(text, banned):
                hits.append(f"{rel}:{name}")
        elif suffix in JS_SUFFIXES:
            for pattern, label in JS_NETWORK:
                if re.search(pattern, text):
                    hits.append(f"{rel}:{label}")
            for spec in _js_imports(text):
                hits.append(f"{rel}:{spec}")
        else:
            for pattern, label in MARKUP_REMOTE:
                if re.search(pattern, text, re.IGNORECASE):
                    hits.append(f"{rel}:{label}")
    if hits:
        return False, "network or vendor dependency: " + ", ".join(hits[:4])
    return True, "no network or vendor dependencies in code"


PYTEST_FLAGS = ["-o", "addopts=--import-mode=importlib", "-q"]

COUNT_PATTERNS = {
    "passed": re.compile(r"(\d+) passed"),
    "failed": re.compile(r"(\d+) failed"),
    "skipped": re.compile(r"(\d+) skipped"),
    "errors": re.compile(r"(\d+) errors?"),
}


def summary_line(text: str) -> str:
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    return lines[-1] if lines else ""


def parse_summary(line: str) -> dict[str, int]:
    """Read the counts out of a pytest summary line.

    The gate compares two runs to catch nondeterminism, so it has to compare
    counts, not text: the duration on the summary line differs every run. It
    also has to see the counts at all. The lab sets `addopts = "-q"`, so a
    second `-q` stacked it into `-qq` and the summary line disappeared, which
    left the gate comparing progress dots and reporting them as its result.
    """
    return {
        name: int(match.group(1)) if (match := pattern.search(line)) else 0
        for name, pattern in COUNT_PATTERNS.items()
    }


def pytest_run(base: Path, extra: list[str] | None = None) -> tuple[int, str]:
    proc = subprocess.run(
        ["uv", "run", "--project", str(ROOT), "pytest", *PYTEST_FLAGS, *(extra or []), str(base)],
        cwd=ROOT, capture_output=True, text=True, timeout=600,
    )
    return proc.returncode, proc.stdout + proc.stderr


def run_tests(base: Path) -> tuple[bool, str]:
    if not (base / "tests").is_dir():
        return False, "no tests/ directory"

    runs: list[dict[str, int]] = []
    for attempt in (1, 2):
        code, text = pytest_run(base)
        counts = parse_summary(summary_line(text))
        if code != 0:
            return False, f"tests failed on run {attempt}: {summary_line(text) or 'no summary line'}"
        if not any(counts.values()):
            return False, f"run {attempt} collected nothing: {summary_line(text) or 'no summary line'}"
        runs.append(counts)

    first, second = runs
    if first != second:
        return False, f"nondeterministic counts: {first} on run 1, {second} on run 2"
    return True, (
        f"{first['passed']} passed, {first['failed']} failed, {first['skipped']} skipped, "
        "identical on both runs"
    )


def collect_tests(base: Path) -> tuple[int | None, str]:
    """How many tests does this directory collect? No run, no side effects."""
    proc = subprocess.run(
        ["uv", "run", "--project", str(ROOT), "pytest", *PYTEST_FLAGS, "--collect-only", str(base)],
        cwd=ROOT, capture_output=True, text=True, timeout=600,
    )
    text = proc.stdout + proc.stderr
    match = re.search(r"(\d+) tests? collected", text)
    if match:
        return int(match.group(1)), ""
    if proc.returncode == 5:
        return 0, ""  # pytest's own "no tests collected"
    return None, summary_line(text) or f"pytest exited {proc.returncode}"


def check_ledger(ledger_path: Path | None = None) -> tuple[bool, list[str], str]:
    """Compare every test count the dashboard publishes with the suite it describes.

    The dashboard prints "N passed" for every ship, read from state/ledger.json,
    and no committed command had ever read that number back. The count in a
    ledger entry is typed by whoever wrote the entry, so a suite that grew, a
    file that stopped collecting, or a copy and paste from the previous ship all
    publish silently. This collects each suite and names the drift.
    """
    path = ledger_path or ROOT / "state" / "ledger.json"
    ledger = json.loads(path.read_text(encoding="utf-8"))
    failures: list[str] = []
    published: set[str] = set()
    claimed_by: dict[str, str] = {}
    agreed = 0
    total = 0

    for entry in ledger.get("shipped", []):
        rel = entry.get("path", "")
        if not rel.startswith("artifacts/"):
            # A build row that names no artifact is not a row to skip: it is a
            # ship counted in the dashboard with no suite and no number. This
            # loop used to skip it before recording the id, so a phantom build
            # passed here while the ledger published one more ship than it
            # could collect tests for.
            if entry.get("lane") == "build":
                failures.append(
                    f"{entry['id']}: build ship has no artifact path under artifacts/, "
                    "so no suite is checked for it"
                )
            continue
        key = rel.rstrip("/")
        published.add(key)
        if key in claimed_by:
            # Two rows, two ids, one directory: each row was checked on its own
            # and both passed, so the published ship count went up by one while
            # the artifacts tree did not. The detail line even read more
            # agreeing counts than published paths.
            failures.append(
                f"{entry['id']}: points at {key}, already published by "
                f"{claimed_by[key]}, so one artifact is counted twice"
            )
            continue
        claimed_by[key] = entry["id"]
        base = (ROOT / rel).resolve()
        recorded = (entry.get("tests") or {}).get("passed")
        if not base.is_dir():
            failures.append(f"{entry['id']}: directory {rel.rstrip('/')} does not exist")
            continue
        if recorded is None:
            failures.append(f"{entry['id']}: no tests.passed recorded, so nothing is published to check")
            continue
        collected, error = collect_tests(base)
        if collected is None:
            failures.append(f"{entry['id']}: collection failed: {error}")
            continue
        total += collected
        if collected != recorded:
            failures.append(
                f"{entry['id']}: ledger publishes {recorded} tests, suite collects {collected}"
            )
        else:
            agreed += 1

    artifacts_root = ROOT / "artifacts"
    on_disk = (
        {f"artifacts/{p.name}" for p in artifacts_root.iterdir() if p.is_dir()}
        if artifacts_root.is_dir() else set()
    )
    for orphan in sorted(on_disk - published):
        failures.append(f"{orphan}: artifact directory has no ledger entry")

    detail = (
        f"{agreed} of {len(published)} published counts agree, "
        f"{total} artifact tests collected"
    )
    return not failures, failures, detail


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", help="artifact directory, or the ledger file with --ledger")
    ap.add_argument("--ledger", nargs="?", const="", default=None,
                    help="check the test counts published in state/ledger.json against the suites")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.ledger is not None:
        ledger_path = Path(args.ledger).expanduser() if args.ledger else None
        ok, failures, detail = check_ledger(ledger_path)
        if args.json:
            print(json.dumps(
                {
                    "ledger": str(ledger_path or ROOT / "state" / "ledger.json"),
                    "passed": ok,
                    "detail": detail,
                    "failures": failures,
                },
                indent=2,
            ))
        else:
            print(f"{'PASS' if ok else 'FAIL'}  ledger counts  {detail}")
            for item in failures:
                print(f"      {item}")
        sys.exit(0 if ok else 1)

    if not args.path:
        ap.error("give an artifact directory, or --ledger")

    base = Path(args.path).expanduser().resolve()
    if not base.is_dir():
        sys.exit(f"not a directory: {base}")

    checks = [
        ("G1 runnable", lambda: (True, "checked by G2 and the README run section")),
        ("G2 tested", lambda: run_tests(base)),
        ("G3 measured", lambda: check_reproducible(base)),
        ("G4 honest", lambda: check_secrets(base)),
        ("G5 documented", lambda: check_readme(base)),
        ("G6 portable", lambda: check_portable(base)),
        ("G7 scoped", lambda: check_size(base)),
    ]

    results = []
    for name, fn in checks:
        try:
            ok, detail = fn()
        except subprocess.TimeoutExpired:
            ok, detail = False, "timed out"
        results.append({"gate": name, "ok": ok, "detail": detail})

    passed = all(r["ok"] for r in results)
    if args.json:
        print(json.dumps({"path": str(base), "passed": passed, "results": results}, indent=2))
    else:
        for r in results:
            print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['gate']:<14} {r['detail']}")
        print(f"\n{'SHIPPABLE' if passed else 'PARK IT'}: {base.name}")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
