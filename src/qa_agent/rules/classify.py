"""Classifier: failure clusters, rule categories (flaky, environment), LLM targets (T-105).

Requirements: REQ-005, AC-013 (flaky candidate), AC-014 (environment signatures), AC-015 (only
unclassified clusters go to the LLM). Runs after the Judge (ARCHITECTURE step 4) and reads the
``JudgeResult`` read-only: it cannot change a check status or the run verdict, and no LLM
result is read here (DEC-001, AC-024). Everything is a rule, so the same input gives the same
clusters.

Clusters
- A cluster is ``(tool, test key, normalized message hash)`` inside one run (PRD glossary).
  Two failures of one test with the same cause after normalization are one cluster with
  ``occurrences`` 2; the same test failing for a different cause is another cluster.
- A *step* cluster covers a failed CI step that no failed test case explains: the tests never
  started, or the step crashed before it wrote a JUnit file.
- A flaky candidate (``JudgeResult.flaky``) becomes a FLAKY cluster built from its earliest
  failure.

Environment signatures (AC-014)
- Text: ``did not become ready`` (server not ready), ``connection refused`` / ``ECONNREFUSED``,
  and a failed DB health check (``unhealthy`` and similar). Matched on a failed test's type,
  message and the head of its stack, and on what a failed step printed.
- Position: a step that failed before the check's test step started (policy ``test_step``),
  unless the policy lists it under ``non_environment_steps`` (lint, generated-doc check) or it
  is itself the test step of some check of the job.

``Classification.llm_targets`` is the list of clusters no rule decided. The LLM stage sends one
request per entry and nothing else, which is the AC-015 contract (the Provider call count
itself is checked in the integration task).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from qa_agent.domain.models import Category, TestStatus, Tool
from qa_agent.rules.judge import FailedCase, FlakyCandidate, JobFact, JudgeResult, RunEvidence
from qa_agent.rules.normalize import failure_text, message_hash
from qa_agent.rules.policy import CheckPolicy, Policy

RULE_VERSION = "classify-1"

# rule ids
RULE_FLAKY = "flaky_attempt_history"
RULE_STEP_BEFORE_TESTS = "env:step_failed_before_tests"
ENV_SERVER_NOT_READY = "env:server_not_ready"
ENV_CONNECTION_REFUSED = "env:connection_refused"
ENV_DB_HEALTH_CHECK = "env:db_health_check_failed"

_SIGNATURES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (ENV_SERVER_NOT_READY, re.compile(r"did not become ready", re.IGNORECASE)),
    (
        ENV_CONNECTION_REFUSED,
        re.compile(r"connection\s+(?:was\s+)?refused|ECONNREFUSED|actively refused", re.IGNORECASE),
    ),
    (
        ENV_DB_HEALTH_CHECK,
        re.compile(
            r"\bunhealthy\b|\bnot healthy\b"
            r"|health[ _-]?check[^\n]{0,40}\b(?:fail|failed|failing|failure|timed out|timeout)\b",
            re.IGNORECASE,
        ),
    ),
)

# How much of a failed test's stack is searched for a signature.
_STACK_LINES = 30
_STEP_FAILED = "failure"


class DecidedBy(StrEnum):
    """Who decided a cluster's category. ``LLM`` is written only by the Provider path."""

    RULE = "RULE"
    NONE = "NONE"


class ClusterKind(StrEnum):
    TEST = "test"
    STEP = "step"


@dataclass(frozen=True)
class FailureCluster:
    cluster_key: str
    kind: ClusterKind
    check_id: str | None
    tool: Tool
    test_key: str
    message_hash: str
    occurrences: int
    category: Category | None  # None = no rule decided
    decided_by: DecidedBy
    rule: str | None

    @property
    def needs_llm(self) -> bool:
        return self.category is None


@dataclass(frozen=True)
class Classification:
    clusters: tuple[FailureCluster, ...]

    @property
    def llm_targets(self) -> tuple[FailureCluster, ...]:
        """Clusters no rule decided: the only ones the LLM stage may receive (AC-015)."""
        return tuple(c for c in self.clusters if c.needs_llm)

    @property
    def rule_decided(self) -> tuple[FailureCluster, ...]:
        return tuple(c for c in self.clusters if not c.needs_llm)


def environment_signature(text: str) -> str | None:
    """Rule id of the first environment signature found in ``text``, else None."""
    for rule, pattern in _SIGNATURES:
        if pattern.search(text):
            return rule
    return None


def _cluster_key(kind: ClusterKind, tool: Tool, test_key: str, msg_hash: str) -> str:
    raw = "\0".join((kind.value, tool.value, test_key, msg_hash))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _case_env_text(failed: FailedCase) -> str:
    case = failed.case
    head = "\n".join((case.failure_text or "").splitlines()[:_STACK_LINES])
    return "\n".join(p for p in (case.failure_type, case.failure_message, head) if p)


def _test_clusters(failed_cases: Sequence[FailedCase]) -> Iterator[FailureCluster]:
    groups: dict[str, list[FailedCase]] = {}
    for f in failed_cases:
        case = f.case
        text = failure_text(case.failure_type, case.failure_message, case.failure_text)
        key = _cluster_key(
            ClusterKind.TEST, case.result.tool, case.result.test_key, message_hash(text)
        )
        groups.setdefault(key, []).append(f)
    for key, members in groups.items():
        first = members[0].case
        text = failure_text(first.failure_type, first.failure_message, first.failure_text)
        rule = next(
            (r for r in (environment_signature(_case_env_text(m)) for m in members) if r), None
        )
        yield FailureCluster(
            cluster_key=key,
            kind=ClusterKind.TEST,
            check_id=members[0].check_id,
            tool=first.result.tool,
            test_key=first.result.test_key,
            message_hash=message_hash(text),
            occurrences=len(members),
            category=Category.ENVIRONMENT if rule else None,
            decided_by=DecidedBy.RULE if rule else DecidedBy.NONE,
            rule=rule,
        )


def _flaky_cluster(candidate: FlakyCandidate) -> FailureCluster:
    msg_hash = candidate.message_hash or message_hash("")
    bad = (TestStatus.FAILED, TestStatus.ERROR)
    failing = sum(1 for a in candidate.attempts if a.status in bad)
    return FailureCluster(
        cluster_key=_cluster_key(ClusterKind.TEST, candidate.tool, candidate.test_key, msg_hash),
        kind=ClusterKind.TEST,
        check_id=candidate.check_id,
        tool=candidate.tool,
        test_key=candidate.test_key,
        message_hash=msg_hash,
        occurrences=max(failing, 1),
        category=Category.FLAKY,
        decided_by=DecidedBy.RULE,
        rule=RULE_FLAKY,
    )


def _contains(name: str, part: str) -> bool:
    return part.casefold() in name.casefold()


def _test_step_number(job: JobFact, check: CheckPolicy) -> int | None:
    if check.test_step is None:
        return None
    numbers = [s.number for s in job.steps if _contains(s.name, check.test_step)]
    return min(numbers) if numbers else None


def _failed_before_tests(
    job: JobFact, number: int, name: str, checks: Sequence[CheckPolicy]
) -> bool:
    if any(c.test_step and _contains(name, c.test_step) for c in checks):
        return False  # a test step is a test failure, not a setup failure
    for check in checks:
        start = _test_step_number(job, check)
        if start is None or number >= start:
            continue
        if any(_contains(name, q) for q in check.non_environment_steps):
            continue
        return True
    return False


def _step_clusters(
    policy: Policy,
    evidence: RunEvidence,
    judged: JudgeResult,
    step_logs: Mapping[tuple[str, str], Sequence[str]],
) -> Iterator[FailureCluster]:
    """One cluster per failed step that no failed test case explains.

    ``tool`` is ``checks[0].tool`` of the job (an arbitrary pick, not the step's tool) and
    ``message_hash`` is the hash of the step name, not of a failure message.
    """
    checks_with_cases = {f.check_id for f in judged.failed_cases}
    for job_name in dict.fromkeys(c.job for c in policy.checks):
        job = evidence.jobs.get(job_name)
        if job is None:
            continue
        checks = [c for c in policy.checks if c.job == job_name]
        for step in job.steps:
            if step.conclusion != _STEP_FAILED:
                continue
            owners = [c for c in checks if c.test_step and _contains(step.name, c.test_step)]
            if any(c.id in checks_with_cases for c in owners):
                continue  # failed test cases already explain this step
            lines = step_logs.get((job_name, step.name), ())
            rule = environment_signature("\n".join(lines))
            if rule is None and _failed_before_tests(job, step.number, step.name, checks):
                rule = RULE_STEP_BEFORE_TESTS
            test_key = f"step::{job_name}::{step.name}"
            msg_hash = message_hash(step.name)
            tool = checks[0].tool
            yield FailureCluster(
                cluster_key=_cluster_key(ClusterKind.STEP, tool, test_key, msg_hash),
                kind=ClusterKind.STEP,
                check_id=owners[0].id if owners else None,
                tool=tool,
                test_key=test_key,
                message_hash=msg_hash,
                occurrences=1,
                category=Category.ENVIRONMENT if rule else None,
                decided_by=DecidedBy.RULE if rule else DecidedBy.NONE,
                rule=rule,
            )


def classify(
    policy: Policy,
    evidence: RunEvidence,
    judged: JudgeResult,
    *,
    step_logs: Mapping[tuple[str, str], Sequence[str]] | None = None,
) -> Classification:
    """Failure clusters of one run with the category the rules gave them (None = unclassified).

    ``step_logs`` maps ``(job, step name)`` to the lines that step printed (see
    ``evidence.step_logs``); without it only message and position rules apply.
    """
    clusters = [
        *_test_clusters(judged.failed_cases),
        *(_flaky_cluster(f) for f in judged.flaky),
        *_step_clusters(policy, evidence, judged, step_logs or {}),
    ]
    return Classification(clusters=tuple(clusters))
