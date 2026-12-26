"""Synthetic run folders, labels and fakes for the evaluation runner tests (T-207b).

No real data and no network: a collected "lab" RawStore (``collection.json`` + JUnit + GitHub
per-step log files), a frozen "archive" backup (``MANIFEST.sha256`` + ``runs/<id>/`` +
``ROLE.txt``), labels whose ``run_ref`` points at them, a fake ChangeSource and a recording fake
provider. Every name, SHA, path and message is synthetic.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.sax.saxutils import quoteattr

from qa_agent.collect.collector import (
    CollectionIndex,
    IndexArtifact,
    IndexAttempt,
    IndexJob,
    IndexStep,
    render_index,
)
from qa_agent.collect.diff_source import ChangedFile
from qa_agent.collect.raw_store import RawStore
from qa_agent.eval.changes import METHOD_PR, BaseResult
from qa_agent.eval.dataset import freeze
from qa_agent.eval.runs import RunFacts
from qa_agent.llm.fake import FakeProvider, ok

ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "config" / "policy.academy.toml"
SANITIZER = ROOT / "config" / "sanitizer.toml"
LAB_REPO = "example-owner/example-lab"
SUT_REPO = "example-owner/example-sut"
HEAD = "c0ffee" + "2" * 34
BASE = "ba5e00" + "3" * 34
VITEST_FILE = "src/features/sample/SamplePage.test.tsx"
VITEST_FAIL = "SamplePage > shows the saved value"
VITEST_KEY = f"{VITEST_FILE}::{VITEST_FAIL}"
PG_CLASS = "tests.test_postgres_integration"
PG_CASE = "test_db_roundtrip"
PG_KEY = f"{PG_CLASS}::{PG_CASE}"
CHANGED = "frontend/src/features/sample/SamplePage.tsx"
EXTRA_PREFIX = "SamplePage > extra case "

STEPS = {
    "Backend": ["Set up job", "Run unit tests", "Run integration tests"],
    "Frontend": ["Set up job", "Run Vitest"],
    "E2E": ["Set up job", "Run Playwright E2E"],
}
ARTIFACT_OF = {
    "pytest-unit.xml": "junit-backend",
    "pytest-postgres.xml": "junit-backend",
    "vitest.xml": "junit-frontend",
    "playwright.xml": "junit-e2e",
}
JOB_OF = {"junit-backend": "Backend", "junit-frontend": "Frontend", "junit-e2e": "E2E"}


@dataclass
class Case:
    classname: str
    name: str
    failure: str | None = None


def _junit(cases: list[Case]) -> bytes:
    failures = sum(1 for c in cases if c.failure is not None)
    rows = []
    for c in cases:
        attrs = f'classname={quoteattr(c.classname)} name={quoteattr(c.name)} time="0.01"'
        if c.failure is None:
            rows.append(f"<testcase {attrs}/>")
        else:
            stack = f"AssertionError: {c.failure}\n    at {c.classname}:12:5"
            rows.append(
                f"<testcase {attrs}><failure message={quoteattr(c.failure)} "
                f'type="AssertionError">{stack}</failure></testcase>'
            )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<testsuites tests="{len(cases)}" failures="{failures}" errors="0">'
        f'<testsuite name="s" tests="{len(cases)}" failures="{failures}" errors="0" skipped="0">'
        f"{''.join(rows)}</testsuite></testsuites>"
    ).encode()


def _passing() -> dict[str, list[Case]]:
    return {
        "pytest-unit.xml": [Case("tests.test_unit_sample", "test_ok")],
        "pytest-postgres.xml": [
            Case("tests.test_auth_rbac_integration", "test_rbac"),
            Case(PG_CLASS, PG_CASE),
        ],
        "vitest.xml": [Case(VITEST_FILE, "SamplePage > renders"), Case(VITEST_FILE, VITEST_FAIL)],
        "playwright.xml": [Case("sample.spec.ts", "user can sign in")],
    }


@dataclass
class Run:
    """One synthetic run. ``kind``: ``llm`` (Vitest fails, no rule), ``env`` (a postgres case
    fails with an environment signature), ``two`` (both), ``not_run`` (E2E skipped, no E2E
    artifact: the playwright check is NOT_RUN and there is no cluster), ``pass``."""

    run_id: int
    kind: str = "llm"
    role: str | None = None  # archive ROLE.txt (None: no file)
    event: str = "pull_request"
    log_lines: list[str] = field(default_factory=list)  # extra Vitest step output
    extra_failures: int = 0  # more failing Vitest cases (one LLM cluster each)
    unattributed_log: bool = False  # archive log names no step ("UNKNOWN STEP" everywhere)

    def files(self) -> dict[str, list[Case]]:
        files = _passing()
        if self.kind in ("llm", "two"):
            files["vitest.xml"][1].failure = "expected 'saved' to be 'draft'"
        for n in range(self.extra_failures):
            files["vitest.xml"].append(
                Case(VITEST_FILE, f"{EXTRA_PREFIX}{n:02d}", failure=f"expected {n} to be {n + 1}")
            )
        if self.kind in ("env", "two"):
            files["pytest-postgres.xml"][1].failure = "could not connect: Connection refused"
        if self.kind == "not_run":
            del files["playwright.xml"]
        return files

    def failing_jobs(self) -> set[str]:
        return {
            JOB_OF[ARTIFACT_OF[f]]
            for f, cases in self.files().items()
            if any(c.failure is not None for c in cases)
        }

    def conclusion(self) -> str:
        return "failure" if self.failing_jobs() else "success"

    def job_conclusion(self, job: str) -> str:
        if self.kind == "not_run" and job == "E2E":
            return "skipped"
        return "failure" if job in self.failing_jobs() else "success"

    def step_lines(self, job: str, step: str) -> list[str]:
        lines = [f"2026-01-01T00:00:01.0000000Z start {step}"]
        if (job, step) == ("Frontend", "Run Vitest"):
            lines += [
                "2026-01-01T00:00:01.5000000Z ##[group]Run npx vitest run",
                "2026-01-01T00:00:01.6000000Z npx vitest run --reporter=junit",
                "2026-01-01T00:00:01.7000000Z ##[endgroup]",
                f"2026-01-01T00:00:02.0000000Z FAIL {VITEST_FAIL}",
            ]
            lines += [f"2026-01-01T00:00:03.0000000Z {line}" for line in self.log_lines]
        if (job, step) == ("Backend", "Run integration tests") and self.kind in ("env", "two"):
            lines.append("2026-01-01T00:00:02.0000000Z could not connect: Connection refused")
        return lines


def _index_attempt(run: Run) -> IndexAttempt:
    jobs = []
    for n, (job, steps) in enumerate(STEPS.items(), start=1):
        conclusion = run.job_conclusion(job)
        jobs.append(
            IndexJob(
                id=100 + n,
                name=job,
                status="completed",
                conclusion=conclusion,
                started_at="2026-01-01T00:00:00Z",
                completed_at="2026-01-01T00:05:00Z",
                steps=[]
                if conclusion == "skipped"
                else [
                    IndexStep(
                        number=i,
                        name=s,
                        status="completed",
                        conclusion="failure"
                        if conclusion == "failure" and i == len(steps)
                        else "success",
                    )
                    for i, s in enumerate(steps, start=1)
                ],
            )
        )
    return IndexAttempt(
        attempt=1,
        conclusion=run.conclusion(),
        head_sha=HEAD,
        head_branch="inj/sample",
        event=run.event,
        created_at="2026-01-01T00:00:00Z",
        run_started_at="2026-01-01T00:00:00Z",
        jobs=jobs,
    )


def write_lab_store(root: Path, runs: list[Run]) -> Path:
    """A collected RawStore (the ``lab`` store); returns its root."""
    files: dict[str, bytes] = {}
    for run in runs:
        prefix = f"runs/{run.run_id}"
        artifacts = sorted({f"{ARTIFACT_OF[f]}-1" for f in run.files()})
        index = CollectionIndex(
            source="github",
            repo=LAB_REPO,
            run_id=run.run_id,
            attempts=[_index_attempt(run)],
            log_attempts=[1],
            artifacts=[IndexArtifact(name=a, status="OK") for a in artifacts],
            artifacts_expired=False,
        )
        files[f"{prefix}/collection.json"] = render_index(index)
        for file, cases in run.files().items():
            files[f"{prefix}/artifacts/{ARTIFACT_OF[file]}-1/{file}"] = _junit(cases)
        for job, steps in STEPS.items():
            if run.job_conclusion(job) == "skipped":
                continue
            for n, step in enumerate(steps, start=1):
                body = "\n".join(run.step_lines(job, step)) + "\n"
                files[f"{prefix}/logs/attempt-1/{job}/{n}_{step}.txt"] = body.encode()
        if run.role is not None:
            files[f"{prefix}/ROLE.txt"] = f"{run.role}\n".encode()
    RawStore(root).put_many(files)
    return root


def _run_json(run: Run) -> dict[str, Any]:
    jobs = []
    for n, (job, steps) in enumerate(STEPS.items(), start=1):
        conclusion = run.job_conclusion(job)
        jobs.append(
            {
                "databaseId": 100 + n,
                "name": job,
                "status": "completed",
                "conclusion": conclusion,
                "startedAt": "2026-01-01T00:00:00Z",
                "completedAt": "2026-01-01T00:05:00Z",
                "steps": [
                    {
                        "number": i,
                        "name": s,
                        "status": "completed",
                        "conclusion": "failure"
                        if conclusion == "failure" and i == len(steps)
                        else "success",
                    }
                    for i, s in enumerate(steps, start=1)
                ],
            }
        )
    return {
        "attempt": 1,
        "conclusion": run.conclusion(),
        "headSha": HEAD,
        "headBranch": "main",
        "event": run.event,
        "createdAt": "2026-01-01T00:00:00Z",
        "url": f"https://github.com/{SUT_REPO}/actions/runs/{run.run_id}",
        "jobs": jobs,
    }


def write_archive(root: Path, runs: list[Run]) -> Path:
    """A frozen backup (the ``archive`` store) with ``MANIFEST.sha256``; returns its root."""
    lines = []
    for run in runs:
        folder = root / "runs" / str(run.run_id)
        log = []
        for job, steps in STEPS.items():
            for step in steps:
                name = "UNKNOWN STEP" if run.unattributed_log else step
                for line in run.step_lines(job, step):
                    log.append(f"{job}\t{name}\t{line}")
        files: dict[str, bytes] = {
            "run.json": json.dumps(_run_json(run), indent=2).encode(),
            "log-attempt1.txt": ("\n".join(log) + "\n").encode(),
        }
        if run.role is not None:
            files["ROLE.txt"] = f"{run.role}\n".encode()
        for file, cases in run.files().items():
            files[f"artifacts/{ARTIFACT_OF[file]}-1/{file}"] = _junit(cases)
        for rel, data in sorted(files.items()):
            path = folder / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            lines.append(f"{hashlib.sha256(data).hexdigest()} *runs/{run.run_id}/{rel}")
    (root / "MANIFEST.sha256").write_bytes(("\n".join(sorted(lines)) + "\n").encode())
    return root


# --------------------------------------------------------------------------- dataset
def label(
    case_id: str,
    run_ref: str,
    test_key: str,
    category: str,
    *,
    source: str = "INJ",
    verdict: str = "FAIL",
    files: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "source": source,
        "authored_by": "NA" if source == "REAL" else "OWNER",
        "run_ref": run_ref,
        "test_key": test_key,
        "category": category,
        "root_cause_files": files or [],
        "expected_verdict": verdict,
        "evidence_links": ["https://example.invalid/evidence"] if source == "REAL" else [],
        "labeled_by": "owner",
        "labeled_at": "2026-12-21T09:00:00+09:00",
    }


# Lab runs 7001..7003 are dev, 7101..7102 test; archive run 8001 is GT-REAL (test).
LAB_RUNS = [
    Run(7001, "llm"),
    Run(7002, "env"),
    Run(7003, "not_run"),
    Run(7101, "llm"),
    Run(7102, "two"),
]
ARCHIVE_RUNS = [Run(8001, "llm", role="FAIL", event="push")]


def default_labels() -> list[dict[str, Any]]:
    return [
        label("d-llm", "lab/7001@attempt1", VITEST_KEY, "PRODUCT_DEFECT", files=[CHANGED]),
        label("d-env", "lab/7002@attempt1", PG_KEY, "ENVIRONMENT", verdict="FAIL"),
        label("d-nr", "lab/7003@attempt1", "check::playwright", "NOT_RUN", verdict="BLOCKED"),
        label("t-llm", "lab/7101@attempt1", VITEST_KEY, "TEST_DEFECT"),
        label("t-two", "lab/7102@attempt1", VITEST_KEY, "PRODUCT_DEFECT", files=[CHANGED]),
        label("r-real", "archive/8001@attempt1", VITEST_KEY, "PRODUCT_DEFECT", source="REAL"),
    ]


def default_splits() -> dict[str, list[str]]:
    return {"dev": ["d-env", "d-llm", "d-nr"], "test": ["r-real", "t-llm", "t-two"]}


@dataclass
class World:
    root: Path
    labels: Path
    splits: Path
    lab: Path
    archive: Path

    @property
    def stores(self) -> dict[str, Path]:
        return {"archive": self.archive, "lab": self.lab}


def make_world(
    root: Path,
    *,
    labels: list[dict[str, Any]] | None = None,
    splits: dict[str, list[str]] | None = None,
    lab_runs: list[Run] | None = None,
    archive_runs: list[Run] | None = None,
) -> World:
    root.mkdir(parents=True, exist_ok=True)
    lab = write_lab_store(root / "lab", LAB_RUNS if lab_runs is None else lab_runs)
    archive = write_archive(
        root / "archive", ARCHIVE_RUNS if archive_runs is None else archive_runs
    )
    labels_path = root / "labels" / "gt-v1.jsonl"
    splits_path = root / "labels" / "splits-v1.json"
    labels_path.parent.mkdir(parents=True)
    rows = default_labels() if labels is None else labels
    labels_path.write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8", newline="\n"
    )
    splits_path.write_text(
        json.dumps(default_splits() if splits is None else splits, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    freeze(labels_path, splits_path)
    return World(root, labels_path, splits_path, lab, archive)


# ------------------------------------------------------------------------------ fakes
class FakeDiff:
    def __init__(self, calls: list[tuple[str, ...]], fail: bool = False) -> None:
        self._calls = calls
        self._fail = fail

    def changed_files(self, base: str, head: str) -> list[ChangedFile]:
        self._calls.append(("changed_files", base, head))
        if self._fail:
            raise RuntimeError("synthetic diff failure")
        return [ChangedFile(CHANGED, "modified", 1, 1, "@@ -1 +1 @@\n-const a = 1\n+const a = 2")]

    def file_text(self, ref: str, path: str) -> str | None:
        self._calls.append(("file_text", path))
        return "\n".join(
            "it('shows the saved value')" if n == 12 else f"// line {n}" for n in range(1, 40)
        )


class FakeChanges:
    """ChangeSource stand-in: base ``BASE`` for every run except ``no_base`` (and a failing
    diff for ``diff_fails``)."""

    def __init__(self, no_base: set[int] | None = None, diff_fails: bool = False) -> None:
        self.no_base = no_base or set()
        self.calls: list[tuple[str, ...]] = []
        self._diff_fails = diff_fails

    def base_for(self, facts: RunFacts) -> BaseResult:
        self.calls.append(("base_for", str(facts.run_id)))
        if facts.run_id in self.no_base:
            return BaseResult(None, None, "no_previous_success")
        return BaseResult(BASE, METHOD_PR, None)

    def diff_source(self, repo: str) -> FakeDiff:
        return FakeDiff(self.calls, fail=self._diff_fails)


def answer(payload: str) -> Any:
    """A grounded PRODUCT_DEFECT answer citing every ref of the pack it got."""
    refs = [item["ref"] for item in json.loads(payload).get("evidence", [])]
    return ok(
        {
            "category": "PRODUCT_DEFECT",
            "hypothesis": "합성 응답: 변경된 저장 로직이 기대값을 바꿨다.",
            "evidence_refs": refs or ["E1"],
            "suspected_files": [],
            "confidence": "LOW",
            "next_check": "합성 응답이다. 근거 위치만 확인한다.",
            "insufficient_evidence": False,
        },
        latency_ms=7,
    )


def fake_provider() -> FakeProvider:
    return FakeProvider(answer, release_version="fake-release")
