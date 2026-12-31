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
- Run verdict: FAIL > BLOCKED > UNSTABLE > PASS. A required NOT_RUN blocks. A red job or run
  that no failing case explains also blocks, so a red CI cannot turn into PASS.
- UNSTABLE (AC-013, T-105): a case that passes in the artifact the check used but failed or
  errored in an artifact of an earlier attempt (``<artifact>-<k>``, ``k`` below the used one) is
  a flaky candidate (``check:<id>:flaky_candidate:<test_key>``). It changes neither the check
  status nor a FAIL or BLOCKED verdict; it only turns an otherwise PASS run into UNSTABLE
  (PRD: a retry that passes is not PASS). Two more findings keep a retry from looking green
  while its cause is unknown (DEC-004); they also turn an otherwise PASS run into UNSTABLE but
  make no flaky candidate:
  - ``check:<id>:attempt_history_unavailable:<j>`` for every attempt ``j`` below the used one
    whose artifact is not listed, expired, without the file or unreadable;
  - ``check:<id>:earlier_attempt_failure:<test_key>`` for a case that failed or errored in an
    earlier attempt and is skipped or absent in the used artifact.
  The history comes from the artifacts already listed in ``RunEvidence``; no LLM result is
  read. Only canonical numbers (``-1``, ``-2``; no leading zero) name an attempt.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Literal

from qa_agent.domain.models import (
    AttemptFact,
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
from qa_agent.rules.normalize import failure_text, message_hash
from qa_agent.rules.policy import CheckPolicy, Policy

RULE_VERSION = "judge-2"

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
# A case passed in the used artifact but failed in an artifact of an earlier attempt (AC-013).
FLAKY_CANDIDATE = "flaky_candidate"
# An earlier attempt's artifact could not be compared (expired, not listed, missing file,
# unreadable). A retry that passes with an unknown cause is not PASS (DEC-004), so the run is
# UNSTABLE.
ATTEMPT_HISTORY_UNAVAILABLE = "attempt_history_unavailable"
# A case failed or errored in an earlier attempt and is skipped or absent in the used one. It is
# not a flaky candidate (it did not pass), but the retry is green with the cause unknown.
EARLIER_ATTEMPT_FAILURE = "earlier_attempt_failure"

_NA_ELIGIBLE = frozenset({JOB_MISSING, JOB_CANCELLED, JOB_SKIPPED})
_ARTIFACT_SUFFIX = re.compile(r"-(\d+)$")

_PARSERS: dict[Tool, Callable[[bytes], JUnitResult]] = {
    Tool.PYTEST: junit_pytest.parse_bytes,
    Tool.VITEST: junit_vitest.parse_bytes,
    Tool.PLAYWRIGHT: junit_playwright.parse_bytes,
}


@dataclass(frozen=True)
class StepFact:
    """One step of a job as the index lists it (used by the Classifier, not by the verdict)."""

    number: int
    name: str
    conclusion: str | None


@dataclass(frozen=True)
class JobFact:
    """The final state of one job: the latest attempt in which the job appears."""

    name: str
    attempt: int
    conclusion: str | None
    steps: tuple[StepFact, ...] = ()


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
class FlakyCandidate:
    """A case that failed in an earlier attempt and passed in the one the check used (AC-013).

    ``attempts`` lists the artifact attempts in which the case appears, ascending. The raw
    failure text is not kept; ``message_hash`` is the normalized hash of the earliest failure.
    """

    check_id: str
    test_key: str
    tool: Tool
    attempts: tuple[AttemptFact, ...]
    message_hash: str | None


@dataclass(frozen=True)
class FailedCase:
    """A failed or errored case of a check. Raw details stay in-process (not in ``repr``)."""

    check_id: str
    case: ParsedCase = field(repr=False)


@dataclass(frozen=True)
class JudgeResult:
    """Checks and the final verdict, plus the facts the Classifier reads (read-only)."""

    checks: tuple[CheckResult, ...]
    verdict: RunVerdict
    flaky: tuple[FlakyCandidate, ...] = ()
    failed_cases: tuple[FailedCase, ...] = ()


@dataclass
class _Outcome:
    result: CheckResult
    findings: list[str]
    notes: list[str] = field(default_factory=list)  # run reasons that do not change the status
    flaky: list[FlakyCandidate] = field(default_factory=list)
    failed_cases: list[FailedCase] = field(default_factory=list)
    unstable: bool = False  # a green retry whose history is incomplete or not explained (DEC-004)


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


def _numbered_artifacts(check: CheckPolicy, evidence: RunEvidence) -> dict[int, str]:
    """Attempt number -> the real artifact name, for ``<artifact>-<n>`` with a canonical ``n``.

    Canonical means ``str(int(n)) == n``: ``-01`` names no attempt, so a differently written
    name can never stand in for (or hide) the real ``-1``.
    """
    numbered: dict[int, str] = {}
    prefix = check.artifact + "-"
    for name in evidence.artifact_status:
        if not name.startswith(prefix):
            continue
        digits = name[len(prefix) :]
        if _ARTIFACT_SUFFIX.fullmatch("-" + digits) is None or str(int(digits)) != digits:
            continue
        numbered[int(digits)] = name
    return numbered


def _artifact_for(
    check: CheckPolicy, job: JobFact, evidence: RunEvidence
) -> tuple[int, str] | None:
    """(attempt number, name) of the artifact with the highest number not above the job's."""
    numbered = _numbered_artifacts(check, evidence)
    usable = [n for n in numbered if n <= job.attempt]
    if not usable:
        return None
    best = max(usable)
    return best, numbered[best]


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

    parsed = _PARSERS[check.tool](data)
    outcome = _evaluate_file(check, parsed)
    if used_attempt < job.attempt:
        outcome.notes.append(f"{EVIDENCE_FROM_ATTEMPT}:{used_attempt}")
    if parsed.ok:
        _add_attempt_history(check, evidence, used_attempt, parsed, outcome)
    return outcome


def _worst_by_key(cases: tuple[ParsedCase, ...]) -> dict[str, ParsedCase]:
    """One case per test key; a key that repeats in a file keeps its worst one (ERROR > FAILED)."""
    rank = {TestStatus.ERROR: 3, TestStatus.FAILED: 2, TestStatus.PASSED: 1, TestStatus.SKIPPED: 0}
    worst: dict[str, ParsedCase] = {}
    for c in cases:
        known = worst.get(c.result.test_key)
        if known is None or rank[c.result.status] > rank[known.result.status]:
            worst[c.result.test_key] = c
    return worst


def _add_attempt_history(
    check: CheckPolicy,
    evidence: RunEvidence,
    used_attempt: int,
    used: JUnitResult,
    outcome: _Outcome,
) -> None:
    """Compare the used artifact with the earlier attempts' artifacts (AC-013, DEC-004)."""
    final = _worst_by_key(used.cases)
    numbered = _numbered_artifacts(check, evidence)
    history: dict[str, list[AttemptFact]] = {}
    first_failure: dict[str, ParsedCase] = {}
    for k in range(1, used_attempt):
        name = numbered.get(k)
        data = (
            evidence.read_file(name, check.file)
            if name is not None and evidence.artifact_status[name] == "OK"
            else None
        )
        earlier = _PARSERS[check.tool](data) if data is not None else None
        if earlier is None or not earlier.ok:
            outcome.notes.append(f"{ATTEMPT_HISTORY_UNAVAILABLE}:{k}")
            outcome.unstable = True
            continue
        for key, case in _worst_by_key(earlier.cases).items():
            history.setdefault(key, []).append(AttemptFact(n=k, status=case.result.status))
            if case.result.status in (TestStatus.FAILED, TestStatus.ERROR):
                first_failure.setdefault(key, case)
    for key, facts in history.items():
        if key not in first_failure:
            continue
        final_case = final.get(key)
        if final_case is not None and final_case.result.status in (
            TestStatus.FAILED,
            TestStatus.ERROR,
        ):
            continue  # failing again: a failure (FAIL), not a retry that passed
        if final_case is None or final_case.result.status is not TestStatus.PASSED:
            # Failed earlier, skipped or gone in the used attempt: green, cause unknown.
            outcome.notes.append(f"{EARLIER_ATTEMPT_FAILURE}:{key}")
            outcome.unstable = True
            continue
        first = first_failure[key]
        text = failure_text(first.failure_type, first.failure_message, first.failure_text)
        outcome.flaky.append(
            FlakyCandidate(
                check_id=check.id,
                test_key=key,
                tool=check.tool,
                attempts=(*facts, AttemptFact(n=used_attempt, status=TestStatus.PASSED)),
                message_hash=message_hash(text) if text else None,
            )
        )
        outcome.notes.append(f"{FLAKY_CANDIDATE}:{key}")


def _evaluate_file(check: CheckPolicy, parsed: JUnitResult) -> _Outcome:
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
        failed = [
            FailedCase(check.id, c)
            for c in parsed.cases
            if c.result.status in (TestStatus.FAILED, TestStatus.ERROR)
        ]
        return _Outcome(
            _result(check, CheckStatus.FAIL, FAILED_CASES, counts), findings, failed_cases=failed
        )
    if findings:
        reason = findings[0].split(":")[0]
        return _Outcome(_result(check, CheckStatus.NOT_RUN, reason, counts), findings)
    return _Outcome(_result(check, CheckStatus.PASS, None, counts), [])


def used_check_cases(policy: Policy, evidence: RunEvidence) -> dict[str, dict[str, TestStatus]]:
    """Read-only: per-check ``test_key -> worst TestStatus`` from the artifact Judge uses.

    Reuses ``_job_code``, ``_artifact_for``, ``_PARSERS``, ``_evaluate_file`` and ``_worst_by_key``
    without touching any verdict rule (T-303, DEC-051). Earlier attempt artifacts are not read here
    (flaky history is already handled by ``judge``). Any check that Judge treats as ``NOT_RUN`` or
    ``N/A`` (missing/skipped job, missing/expired/unreadable artifact, 0 executed cases, missing
    required module) is omitted (fail closed).
    """
    cases_by_check: dict[str, dict[str, TestStatus]] = {}
    for check in policy.checks:
        job = evidence.jobs.get(check.job)
        if _job_code(job) is not None:
            continue
        assert job is not None
        found = _artifact_for(check, job, evidence)
        if found is None:
            continue
        _, name = found
        if evidence.artifact_status[name] == "EXPIRED":
            continue
        data = evidence.read_file(name, check.file)
        if data is None:
            continue
        parsed = _PARSERS[check.tool](data)
        if _evaluate_file(check, parsed).result.status not in (CheckStatus.PASS, CheckStatus.FAIL):
            continue
        cases_by_check[check.id] = {
            key: case.result.status for key, case in _worst_by_key(parsed.cases).items()
        }
    return cases_by_check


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

    flaky = tuple(f for o in outcomes for f in o.flaky)
    verdict = (
        Verdict.FAIL
        if failed
        else Verdict.BLOCKED
        if blocked
        else Verdict.UNSTABLE
        if flaky or any(o.unstable for o in outcomes)
        else Verdict.PASS
    )
    return JudgeResult(
        checks=tuple(o.result for o in outcomes),
        flaky=flaky,
        failed_cases=tuple(f for o in outcomes for f in o.failed_cases),
        verdict=RunVerdict(
            verdict=verdict,
            reasons=reasons,
            policy_version=policy.version,
            rule_version=RULE_VERSION,
        ),
    )
