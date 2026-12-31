"""Domain models for CI run comparison (T-303, REQ-006, AC-016..018, DEC-051).

Pure and frozen (no I/O). The Comparator never modifies ``RunVerdict`` or ``CheckResult``
(DEC-001): it produces a separate ``RunComparison`` carrying ``comparison_verdict`` and a
composed ``GateDecision`` (``gate_verdict``).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from qa_agent.domain.models import CheckStatus, TestStatus, Verdict


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CaseChangeKind(StrEnum):
    """Classification of one (check_id, test_key) change between base and target."""

    NEW_FAILURE = "NEW_FAILURE"
    PERSISTENT_FAILURE = "PERSISTENT_FAILURE"
    RESOLVED = "RESOLVED"
    DISAPPEARED = "DISAPPEARED"
    NEW_SKIP = "NEW_SKIP"
    ADDED = "ADDED"


class ComparisonVerdict(StrEnum):
    """Comparison-level verdict.

    Priority (DEC-051): INCOMPARABLE > REGRESSION > INCOMPARABLE_PARTIAL > CHANGED > SAME.
    """

    INCOMPARABLE = "INCOMPARABLE"
    REGRESSION = "REGRESSION"
    INCOMPARABLE_PARTIAL = "INCOMPARABLE_PARTIAL"
    CHANGED = "CHANGED"
    SAME = "SAME"


class CheckComparisonStatus(StrEnum):
    """Per-check comparability outcome."""

    COMPARED = "COMPARED"
    CHECK_NOT_RUN_IN_TARGET = "check_not_run_in_target"
    BASE_CHECK_UNUSABLE = "base_check_unusable"


class RunRef(_Frozen):
    """Identifying metadata of one run participating in a comparison."""

    run_id: int = Field(ge=1)
    repo: str | None = None
    head_sha: str | None = None
    created_at: str | None = None
    policy_version: str = Field(min_length=1)
    verdict: Verdict
    input_digest: str | None = None


class CaseChange(_Frozen):
    """One test-case change under a compared check."""

    check_id: str = Field(min_length=1)
    kind: CaseChangeKind
    test_key: str = Field(min_length=1)
    base_status: TestStatus | None = None
    target_status: TestStatus | None = None
    base_absent: bool = False


class CheckComparison(_Frozen):
    """Comparison result for a single policy check."""

    check_id: str = Field(min_length=1)
    required: bool
    base_status: CheckStatus
    target_status: CheckStatus
    status: CheckComparisonStatus
    note: str | None = None
    base_case_count: int = Field(default=0, ge=0)
    target_case_count: int = Field(default=0, ge=0)
    unchanged: int = Field(default=0, ge=0)
    counts: dict[CaseChangeKind, int]
    changes: tuple[CaseChange, ...] = ()


class GateDecision(_Frozen):
    """Combined gate verdict from Judge verdict (unchanged) and comparison verdict (DEC-051)."""

    judge_verdict: Verdict
    comparison_verdict: ComparisonVerdict
    gate_verdict: Verdict
    reasons: tuple[str, ...] = ()
    warning: str | None = None


class RunComparison(_Frozen):
    """Complete deterministic result of comparing base and target runs."""

    rule_version: str = Field(min_length=1)
    base: RunRef
    target: RunRef
    comparison_verdict: ComparisonVerdict
    reasons: tuple[str, ...] = ()
    checks: tuple[CheckComparison, ...] = ()
    counts: dict[CaseChangeKind, int]
    unchanged: int = Field(default=0, ge=0)
    gate: GateDecision
