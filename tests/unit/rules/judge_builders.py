"""Synthetic builders for Judge tests: JUnit XML text and RunEvidence (no real CI data)."""

from collections.abc import Mapping
from typing import Literal
from xml.sax.saxutils import quoteattr

from qa_agent.rules.judge import JobFact, RunEvidence

Case = tuple[str, str, str]  # (classname, name, status: pass|fail|error|skip)


def junit(cases: list[Case]) -> bytes:
    """A small JUnit file whose declared totals agree with its cases."""
    body = []
    for classname, name, status in cases:
        child = {
            "pass": "",
            "fail": '<failure message="boom">trace</failure>',
            "error": '<error message="crash">trace</error>',
            "skip": '<skipped message="skip"/>',
        }[status]
        body.append(
            f"<testcase classname={quoteattr(classname)} name={quoteattr(name)}>{child}</testcase>"
        )
    total = len(cases)
    xml = (
        f'<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="s" tests="{total}">'
        + "".join(body)
        + "</testsuite></testsuites>"
    )
    return xml.encode("utf-8")


POSTGRES_OK = [
    ("tests.test_auth_rbac_integration", "test_a", "pass"),
    ("tests.test_postgres_integration", "test_b", "pass"),
    ("tests.test_other", "test_c", "pass"),
]
UNIT_OK: list[Case] = [("tests.test_api", "test_x", "pass"), ("tests.test_api", "test_y", "skip")]
VITEST_OK: list[Case] = [("src/a.test.tsx", "renders", "pass")]
PLAYWRIGHT_OK: list[Case] = [("auth-rbac.spec.ts", "login", "pass")]

# (artifact name, file) -> bytes
Files = Mapping[tuple[str, str], bytes]


def good_files() -> dict[tuple[str, str], bytes]:
    return {
        ("junit-backend-1", "pytest-unit.xml"): junit(UNIT_OK),
        ("junit-backend-1", "pytest-postgres.xml"): junit(POSTGRES_OK),
        ("junit-frontend-1", "vitest.xml"): junit(VITEST_OK),
        ("junit-e2e-1", "playwright.xml"): junit(PLAYWRIGHT_OK),
    }


def jobs(**conclusions: str | None) -> dict[str, JobFact]:
    """``jobs(Backend="success", ...)``; use ``attempt_<job>`` via ``job_fact`` for reruns."""
    return {n: JobFact(name=n, attempt=1, conclusion=c) for n, c in conclusions.items()}


GOOD_JOBS = {"Backend": "success", "Frontend": "success", "E2E": "success"}


def evidence(
    files: Files | None = None,
    *,
    job_map: Mapping[str, JobFact] | None = None,
    run_conclusion: str | None = "success",
    source: Literal["github", "backup"] = "github",
    artifacts_expired: bool = False,
    expired_names: tuple[str, ...] = (),
    latest_attempt: int = 1,
) -> RunEvidence:
    data = dict(good_files() if files is None else files)
    status: dict[str, Literal["OK", "EXPIRED"]] = {name: "OK" for name, _ in data}
    for name in expired_names:
        status[name] = "EXPIRED"
    return RunEvidence(
        run_id=1,
        source=source,
        run_conclusion=run_conclusion,
        latest_attempt=latest_attempt,
        jobs=jobs(**GOOD_JOBS) if job_map is None else job_map,
        artifact_status=status,
        artifacts_expired=artifacts_expired,
        read_file=lambda artifact, filename: data.get((artifact, filename)),
    )


def result_doc(result) -> dict:
    """Stable, reviewable JSON form of a JudgeResult (used by the golden files)."""
    return {
        "verdict": result.verdict.verdict.value,
        "reasons": list(result.verdict.reasons),
        "checks": [
            {
                "check_id": c.check_id,
                "required": c.required,
                "status": c.status.value,
                "reason": c.reason,
                "counts": c.counts.model_dump() if c.counts else None,
            }
            for c in result.checks
        ],
    }
