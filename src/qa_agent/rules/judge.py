"""Judge: check statuses and the run verdict, from the policy and the collected evidence.

Requirements: REQ-004, AC-003, AC-008..AC-012. Deterministic and pure: the only inputs are the
policy and ``RunEvidence``; no LLM result, clock or network is read (DEC-001, AC-024). The
returned ``RunVerdict`` is final: later stages (classify, pack, LLM) get it read-only.

Rules
- A job that is missing, cancelled, skipped or unfinished makes each of its checks NOT_RUN
  (N/A only for a non-required check whose job is absent or skipped/cancelled) (AC-008, AC-012).
  Exception: when no artifact with status OK exists, a missing job is reported as
  ``evidence_expired`` (``job_missing`` is kept in the run reasons).
- Evidence is the JUnit file in the artifact ``<artifact>-<k>`` with the highest ``k`` not above
  the job's attempt (a re-run of failed jobs keeps earlier artifacts of the other jobs). When
  ``k`` is below the attempt the run reasons say so (``check:<id>:evidence_from_attempt:<k>``).
  Expired artifacts -> NOT_RUN ``evidence_expired`` (AC-003); an artifact that was never listed
  or a missing file -> ``evidence_missing`` (unless no OK artifact exists at all, see above);
  a rejected XML -> ``evidence_unreadable`` (AC-007).
- FAILED/ERROR cases -> FAIL, and FAIL wins over every other finding, but all findings are
  kept in the run reasons (AC-011).
- Zero executed cases (all skipped counts as zero) -> NOT_RUN ``no_tests_executed`` (AC-010);
  a required module without an executed case -> NOT_RUN ``required_module_not_run`` (AC-009).
- Run verdict: FAIL > BLOCKED > PASS. A required NOT_RUN blocks. A red job or run that no failing
  case explains also blocks, so a red CI cannot turn into PASS. UNSTABLE needs the earlier
  attempts' results and is added with the attempt-based classification (T-105).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Literal

from qa_agent.domain.models import (
    CheckResult,
    CheckStatus,
    Counts,
    RunVerdict,
    TestStatus,
    Tool,
    Verdict,
)
from qa_agent.parsers import junit_playwright, junit_pytest, junit_vitest
from qa_agent.parsers.junit_common import JUnitResult, ParsedCase, junit_unreadable_check
from qa_agent.parsers.safe_xml import EVIDENCE_UNREADABLE
from qa_agent.rules.policy import CheckPolicy, Policy

RULE_VERSION = "judge-1"

# check reason codes
JOB_MISSING = "job_missing"
JOB_CANCELLED = "job_cancelled"
JOB_SKIPPED = "job_skipped"
JOB_NOT_COMPLETED = "job_not_completed"
EVIDENCE_EXPIRED = "evidence_expired"
EVIDENCE_MISSING = "evidence_missing"
NO_TESTS_EXECUTED = "no_tests_executed"
REQUIRED_MODULE_NOT_RUN = "required_module_not_run"
FAILED_CASES = "failed_cases"
# run-level reason codes
JOB_FAILED_UNEXPLAINED = "job_failed_unexplained"
RUN_CONCLUSION_UNEXPLAINED = "run_conclusion_unexplained"
# A backup lists only the artifacts present in its manifest, so "expired" and "never uploaded"
# look the same there (FU-002, REV-007). Both leave no evidence, so neither can be PASS; the
# code keeps the uncertainty visible instead of claiming an expiry the backup cannot prove.
ARTIFACT_ABSENCE_CAUSE_UNKNOWN = "artifact_absence_cause_unknown"
# The artifact used was uploaded by an earlier attempt than the job's final one.
EVIDENCE_FROM_ATTEMPT = "evidence_from_attempt"

_NA_ELIGIBLE = frozenset({JOB_MISSING, JOB_CANCELLED, JOB_SKIPPED})
_ARTIFACT_SUFFIX = re.compile(r"-(\d+)$")

_PARSERS: dict[Tool, Callable[[bytes], JUnitResult]] = {
    Tool.PYTEST: junit_pytest.parse_bytes,
    Tool.VITEST: junit_vitest.parse_bytes,
    Tool.PLAYWRIGHT: junit_playwright.parse_bytes,
}


@dataclass(frozen=True)
class JobFact:
    """The final state of one job: the latest attempt in which the job appears."""

    name: str
    attempt: int
    conclusion: str | None


@dataclass(frozen=True)
class RunEvidence:
    """What the Judge may look at. Built by ``evidence.run_loader`` from the RawStore."""

    run_id: int
    source: Literal["github", "backup"]
    run_conclusion: str | None
    latest_attempt: int
    jobs: Mapping[str, JobFact]
    artifact_status: Mapping[str, Literal["OK", "EXPIRED"]]
    artifacts_expired: bool
    read_file: Callable[[str, str], bytes | None] = field(repr=False, compare=False)


@dataclass(frozen=True)
class JudgeResult:
    checks: tuple[CheckResult, ...]
    verdict: RunVerdict


@dataclass
class _Outcome:
    result: CheckResult
    findings: list[str]
    notes: list[str] = field(default_factory=list)  # run reasons that do not change the status


def _result(
    check: CheckPolicy,
    status: CheckStatus,
    reason: str | None = None,
    counts: Counts | None = None,
) -> CheckResult:
    return CheckResult(
        check_id=check.id, required=check.required, status=status, counts=counts, reason=reason
    )


def _not_run(check: CheckPolicy, code: str, counts: Counts | None = None) -> _Outcome:
    if not check.required and code in _NA_ELIGIBLE:
        return _Outcome(_result(check, CheckStatus.NA, code), [code])
    return _Outcome(_result(check, CheckStatus.NOT_RUN, code, counts), [code])


def _job_code(job: JobFact | None) -> str | None:
    if job is None:
        return JOB_MISSING
    if job.conclusion == "cancelled":
        return JOB_CANCELLED
    if job.conclusion == "skipped":
        return JOB_SKIPPED
    if job.conclusion is None:
        return JOB_NOT_COMPLETED
    return None


def _artifact_for(
    check: CheckPolicy, job: JobFact, evidence: RunEvidence
) -> tuple[int, str] | None:
    """(attempt number, name) of the artifact with the highest number not above the job's."""
    best: tuple[int, str] | None = None
    for name in evidence.artifact_status:
        if not name.startswith(check.artifact + "-"):
            continue
        m = _ARTIFACT_SUFFIX.search(name)
        if m is None or name != f"{check.artifact}-{m.group(1)}":
            continue
        attempt = int(m.group(1))
        if attempt <= job.attempt and (best is None or attempt > best[0]):
            best = (attempt, name)
    return best


def _executed(counts: Counts) -> int:
    return counts.passed + counts.failed + counts.errors


def _module_executed(cases: tuple[ParsedCase, ...], check: CheckPolicy, module: str) -> int:
    return sum(
        1
        for c in cases
        if c.result.status is not TestStatus.SKIPPED
        and check.module_matches(c.result.test_key, module)
    )


def _evaluate(check: CheckPolicy, evidence: RunEvidence) -> _Outcome:
    job = evidence.jobs.get(check.job)
    code = _job_code(job)
    # "Expired" is only claimed for the evidence as a whole when no usable artifact is left.
    # With some OK artifacts the run did upload, so an absent one stays ``evidence_missing``.
    nothing_usable = evidence.artifacts_expired and not any(
        s == "OK" for s in evidence.artifact_status.values()
    )
    if code == JOB_MISSING and check.required and nothing_usable:
        # No artifact survives, so the missing job cannot be told apart from an expired one
        # (an old run may even use other job names). AC-003 names the evidence as the reason;
        # both findings stay in the run reasons.
        return _Outcome(
            _result(check, CheckStatus.NOT_RUN, EVIDENCE_EXPIRED), [EVIDENCE_EXPIRED, JOB_MISSING]
        )
    if code is not None:
        return _not_run(check, code)
    assert job is not None

    found = _artifact_for(check, job, evidence)
    if found is None:
        return _not_run(check, EVIDENCE_EXPIRED if nothing_usable else EVIDENCE_MISSING)
    used_attempt, name = found
    if evidence.artifact_status[name] == "EXPIRED":
        return _not_run(check, EVIDENCE_EXPIRED)
    data = evidence.read_file(name, check.file)
    if data is None:
        return _not_run(check, EVIDENCE_MISSING)

    outcome = _evaluate_file(check, data)
    if used_attempt < job.attempt:
        outcome.notes.append(f"{EVIDENCE_FROM_ATTEMPT}:{used_attempt}")
    return outcome


def _evaluate_file(check: CheckPolicy, data: bytes) -> _Outcome:
    parsed = _PARSERS[check.tool](data)
    if not parsed.ok or parsed.counts is None:
        return _Outcome(
            junit_unreadable_check(check.id, required=check.required, result=parsed),
            [EVIDENCE_UNREADABLE],
        )
    counts = parsed.counts
    findings: list[str] = []
    if counts.failed or counts.errors:
        findings.append(FAILED_CASES)
    if _executed(counts) == 0:
        findings.append(NO_TESTS_EXECUTED)
    for module in check.required_modules:
        if _module_executed(parsed.cases, check, module) == 0:
            findings.append(f"{REQUIRED_MODULE_NOT_RUN}:{module}")

    if FAILED_CASES in findings:
        return _Outcome(_result(check, CheckStatus.FAIL, FAILED_CASES, counts), findings)
    if findings:
        reason = findings[0].split(":")[0]
        return _Outcome(_result(check, CheckStatus.NOT_RUN, reason, counts), findings)
    return _Outcome(_result(check, CheckStatus.PASS, None, counts), [])


def judge(policy: Policy, evidence: RunEvidence) -> JudgeResult:
    outcomes = [_evaluate(check, evidence) for check in policy.checks]
    reasons = [f"check:{o.result.check_id}:{f}" for o in outcomes for f in (*o.findings, *o.notes)]

    failed = any(o.result.status is CheckStatus.FAIL for o in outcomes)
    blocked = any(o.result.required and o.result.status is CheckStatus.NOT_RUN for o in outcomes)

    # Backup runs cannot say whether missing artifacts expired or were never uploaded.
    if (
        evidence.source == "backup"
        and evidence.artifacts_expired
        and any(o.result.reason == EVIDENCE_EXPIRED for o in outcomes)
    ):
        reasons.append(f"run:{ARTIFACT_ABSENCE_CAUSE_UNKNOWN}")

    # A job that ended red with no failing case to explain it must not look green.
    explained_jobs = {
        check.job
        for check, o in zip(policy.checks, outcomes, strict=True)
        if o.result.status is CheckStatus.FAIL
    }
    for job_name in sorted({c.job for c in policy.checks}):
        job = evidence.jobs.get(job_name)
        if job is None or _job_code(job) is not None or job.conclusion == "success":
            continue
        if job_name not in explained_jobs:
            reasons.append(f"job:{job_name}:{JOB_FAILED_UNEXPLAINED}:{job.conclusion}")
            blocked = True

    if not failed and not blocked and evidence.run_conclusion != "success":
        reasons.append(f"run:{RUN_CONCLUSION_UNEXPLAINED}:{evidence.run_conclusion}")
        blocked = True

    verdict = Verdict.FAIL if failed else Verdict.BLOCKED if blocked else Verdict.PASS
    return JudgeResult(
        checks=tuple(o.result for o in outcomes),
        verdict=RunVerdict(
            verdict=verdict,
            reasons=reasons,
            policy_version=policy.version,
            rule_version=RULE_VERSION,
        ),
    )
