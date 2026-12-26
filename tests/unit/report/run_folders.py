"""Synthetic run folders for the ``qa-agent analyze`` tests (no real data, no network).

``make_backup`` writes a frozen-backup layout (``<root>/MANIFEST.sha256`` + ``runs/<id>/…``,
the same shape as ``evidence-archive/``) for the four Academy policy checks. Every name, path,
SHA and message is synthetic.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import quoteattr

REPO = "example-owner/example-repo"
HEAD = "c0ffee" + "1" * 34  # 40 hex
RUN_ID = 9000001

VITEST_FILE = "src/features/sample/SamplePage.test.tsx"
VITEST_FAIL = "SamplePage > shows the saved value"
PG_ENV_CASE = "test_db_roundtrip"


@dataclass
class Case:
    classname: str
    name: str
    failure: str | None = None  # failure message; the stack repeats it with a file line
    skipped: bool = False


def junit(cases: list[Case]) -> bytes:
    failures = sum(1 for c in cases if c.failure is not None)
    skipped = sum(1 for c in cases if c.skipped)
    rows = []
    for c in cases:
        attrs = f'classname={quoteattr(c.classname)} name={quoteattr(c.name)} time="0.01"'
        if c.failure is not None:
            stack = f"AssertionError: {c.failure}\n    at {c.classname}:12:5"
            rows.append(
                f"<testcase {attrs}><failure message={quoteattr(c.failure)} "
                f'type="AssertionError">{stack}</failure></testcase>'
            )
        elif c.skipped:
            rows.append(f"<testcase {attrs}><skipped/></testcase>")
        else:
            rows.append(f"<testcase {attrs}/>")
    body = "".join(rows)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<testsuites tests="{len(cases)}" failures="{failures}" errors="0">'
        f'<testsuite name="s" tests="{len(cases)}" failures="{failures}" errors="0" '
        f'skipped="{skipped}">{body}</testsuite></testsuites>'
    ).encode()


def passing_files() -> dict[str, list[Case]]:
    """Check file -> cases; every check passes (required modules included)."""
    return {
        "pytest-unit.xml": [Case("tests.test_unit_sample", "test_ok")],
        "pytest-postgres.xml": [
            Case("tests.test_auth_rbac_integration", "test_rbac"),
            Case("tests.test_postgres_integration", PG_ENV_CASE),
        ],
        "vitest.xml": [
            Case(VITEST_FILE, "SamplePage > renders"),
            Case(VITEST_FILE, VITEST_FAIL),
        ],
        "playwright.xml": [Case("sample.spec.ts", "user can sign in")],
    }


ARTIFACT_OF = {
    "pytest-unit.xml": "junit-backend",
    "pytest-postgres.xml": "junit-backend",
    "vitest.xml": "junit-frontend",
    "playwright.xml": "junit-e2e",
}
JOB_OF = {"junit-backend": "Backend", "junit-frontend": "Frontend", "junit-e2e": "E2E"}
STEPS = {
    "Backend": ["Set up job", "Run unit tests", "Run integration tests"],
    "Frontend": ["Set up job", "Run Vitest"],
    "E2E": ["Set up job", "Run Playwright E2E"],
}


@dataclass
class RunSpec:
    files: dict[str, list[Case]] = field(default_factory=passing_files)
    raw_files: dict[str, bytes] = field(default_factory=dict)  # file -> bytes (overrides)
    artifacts: bool = True  # False: no artifact uploaded (looks expired in a backup)
    run_id: int = RUN_ID
    head: str = HEAD
    url_repo: str = REPO
    log_lines: list[str] = field(default_factory=list)  # extra synthetic step output lines
    # ROLE.txt content. A synthetic run is not GT-REAL (FU-011): ``--llm bemyagent`` refuses
    # FAIL / RERUN. None: no ROLE.txt at all.
    role: str | None = "SYNTHETIC"


def _failing_jobs(spec: RunSpec) -> set[str]:
    jobs = set()
    for file, cases in spec.files.items():
        if any(c.failure is not None for c in cases) or file in spec.raw_files:
            jobs.add(JOB_OF[ARTIFACT_OF[file]])
    return jobs


def _run_json(spec: RunSpec) -> dict[str, object]:
    failing = _failing_jobs(spec)
    jobs = []
    for n, (job, steps) in enumerate(STEPS.items(), start=1):
        bad = job in failing
        jobs.append(
            {
                "databaseId": 100 + n,
                "name": job,
                "status": "completed",
                "conclusion": "failure" if bad else "success",
                "startedAt": "2026-01-01T00:00:00Z",
                "completedAt": "2026-01-01T00:05:00Z",
                "steps": [
                    {
                        "number": i,
                        "name": s,
                        "status": "completed",
                        "conclusion": "failure" if bad and i == len(steps) else "success",
                    }
                    for i, s in enumerate(steps, start=1)
                ],
            }
        )
    return {
        "attempt": 1,
        "conclusion": "failure" if failing else "success",
        "headSha": spec.head,
        "headBranch": "main",
        "event": "push",
        "createdAt": "2026-01-01T00:00:00Z",
        "url": f"https://github.com/{spec.url_repo}/actions/runs/{spec.run_id}",
        "jobs": jobs,
    }


def _log(spec: RunSpec) -> str:
    lines = []
    for job, steps in STEPS.items():
        for step in steps:
            lines.append(f"{job}\t{step}\t2026-01-01T00:00:01.0000000Z start {step}")
    lines.append(f"Frontend\tRun Vitest\t2026-01-01T00:00:02.0000000Z FAIL {VITEST_FAIL}")
    for n, line in enumerate(spec.log_lines, start=3):
        lines.append(f"Frontend\tRun Vitest\t2026-01-01T00:00:{n:02d}.0000000Z {line}")
    return "\n".join(lines) + "\n"


def make_backup(root: Path, spec: RunSpec | None = None) -> Path:
    """Write a backup root with one run; returns the run folder ``<root>/runs/<id>``."""
    spec = spec or RunSpec()
    run = root / "runs" / str(spec.run_id)
    files: dict[str, bytes] = {
        "run.json": json.dumps(_run_json(spec), indent=2).encode(),
        "log-attempt1.txt": _log(spec).encode(),
    }
    if spec.role is not None:
        files["ROLE.txt"] = f"{spec.role}\n".encode()
    if spec.artifacts:
        for file, cases in spec.files.items():
            data = spec.raw_files.get(file, junit(cases))
            files[f"artifacts/{ARTIFACT_OF[file]}-1/{file}"] = data
    lines = []
    for rel, data in sorted(files.items()):
        path = run / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        lines.append(f"{hashlib.sha256(data).hexdigest()} *runs/{spec.run_id}/{rel}")
    # LF on every platform, so GNU ``sha256sum -c`` reads it too (REV-024 N-13).
    (root / "MANIFEST.sha256").write_bytes(("\n".join(sorted(lines)) + "\n").encode("utf-8"))
    return run


def failing_spec(*, env_failure: bool = False) -> RunSpec:
    """Vitest fails with no rule (an LLM target); optionally a postgres case fails with an
    environment signature (decided by a rule, AC-014)."""
    files = passing_files()
    files["vitest.xml"][1].failure = "expected 'saved' to be 'draft'"
    if env_failure:
        files["pytest-postgres.xml"][1].failure = "could not connect: Connection refused"
    return RunSpec(files=files)


class FakeDiff:
    """DiffSource stand-in: no changed files, and every test file exists at head."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def changed_files(self, base: str, head: str) -> list:
        self.calls.append(("changed_files", head))
        return []

    def file_text(self, ref: str, path: str) -> str | None:
        self.calls.append(("file_text", path))
        return "\n".join(
            f"it('{VITEST_FAIL.split(' > ')[1]}')" if n == 12 else f"// line {n}"
            for n in range(1, 40)
        )
