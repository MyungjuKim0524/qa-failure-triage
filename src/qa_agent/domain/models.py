"""Domain models and contract models (pure, no I/O).

Sources of truth: PRD glossary (statuses, verdicts, categories) and ARCHITECTURE
"LLM contract" / "data model". Changes here are contract changes (frozen after G0).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class _Frozen(BaseModel):
    """Immutable, unknown fields rejected (allow-list semantics, AC-019)."""

    model_config = ConfigDict(frozen=True, extra="forbid")


# --------------------------------------------------------------------------- enums
class CheckStatus(StrEnum):
    """Check status, evidence convention v1."""

    PASS = "PASS"
    FAIL = "FAIL"
    NOT_RUN = "NOT_RUN"
    NA = "N/A"


class TestStatus(StrEnum):
    """Test case status (JUnit basis)."""

    __test__ = False  # not a pytest test class

    PASSED = "PASSED"
    FAILED = "FAILED"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"


class Verdict(StrEnum):
    """Run verdict. Priority: FAIL > BLOCKED > UNSTABLE > PASS."""

    PASS = "PASS"
    FAIL = "FAIL"
    BLOCKED = "BLOCKED"
    UNSTABLE = "UNSTABLE"


class Category(StrEnum):
    """Failure category."""

    PRODUCT_DEFECT = "PRODUCT_DEFECT"
    TEST_DEFECT = "TEST_DEFECT"
    ENVIRONMENT = "ENVIRONMENT"
    FLAKY = "FLAKY"
    NOT_RUN = "NOT_RUN"
    TO_INVESTIGATE = "TO_INVESTIGATE"


class Tool(StrEnum):
    PYTEST = "pytest"
    VITEST = "vitest"
    PLAYWRIGHT = "playwright"


class EvidenceKind(StrEnum):
    FAILURE_MESSAGE = "failure_message"
    STACK_EXCERPT = "stack_excerpt"
    DIFF_HUNK = "diff_hunk"
    LOG_EXCERPT = "log_excerpt"
    TEST_SOURCE = "test_source"


class Confidence(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class AnalysisOutcome(StrEnum):
    """Result of one LLM analysis attempt (`analysis.outcome`)."""

    ACCEPTED = "ACCEPTED"
    REJECTED_UNGROUNDED = "REJECTED_UNGROUNDED"
    PROVIDER_INVALID = "PROVIDER_INVALID"
    PROVIDER_ERROR = "PROVIDER_ERROR"
    BLOCKED_BY_GUARDRAIL = "BLOCKED_BY_GUARDRAIL"


# ------------------------------------------------------------ deterministic models
class Counts(_Frozen):
    """Aggregate counts. Invariant: total = passed + failed + errors + skipped."""

    total: int = Field(ge=0)
    passed: int = Field(ge=0)
    failed: int = Field(ge=0)
    errors: int = Field(ge=0)
    skipped: int = Field(ge=0)

    @model_validator(mode="after")
    def _check_total(self) -> Self:
        parts = self.passed + self.failed + self.errors + self.skipped
        if self.total != parts:
            raise ValueError(f"total ({self.total}) != passed+failed+errors+skipped ({parts})")
        return self

    @classmethod
    def from_statuses(cls, statuses: list[TestStatus]) -> Counts:
        passed = statuses.count(TestStatus.PASSED)
        failed = statuses.count(TestStatus.FAILED)
        errors = statuses.count(TestStatus.ERROR)
        skipped = statuses.count(TestStatus.SKIPPED)
        return cls(
            total=len(statuses), passed=passed, failed=failed, errors=errors, skipped=skipped
        )


class CheckResult(_Frozen):
    """One check result (evidence convention v1: check_id, required, status, counts, reason)."""

    check_id: str = Field(min_length=1)
    required: bool
    status: CheckStatus
    counts: Counts | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def _check_rules(self) -> Self:
        if self.status in (CheckStatus.NOT_RUN, CheckStatus.NA) and not self.reason:
            raise ValueError(f"{self.status.value} requires a reason")
        if self.status is CheckStatus.NA and self.required:
            raise ValueError("a required check cannot be N/A (AC-012)")
        if (
            self.status is CheckStatus.PASS
            and self.counts is not None
            and (self.counts.failed or self.counts.errors)
        ):
            raise ValueError("PASS check cannot have failed or error cases")
        return self


class TestCaseResult(_Frozen):
    """Normalized test case result (`test_case` + `test_result`)."""

    __test__ = False  # not a pytest test class

    test_key: str = Field(min_length=1)
    tool: Tool
    status: TestStatus
    duration_ms: int | None = Field(default=None, ge=0)
    message_hash: str | None = None
    message_excerpt_sanitized: str | None = None


class RunVerdict(_Frozen):
    """Run verdict (`run_verdict`). Written only by the Judge; never by LLM paths (AC-024)."""

    verdict: Verdict
    reasons: list[str] = Field(default_factory=list)
    policy_version: str = Field(min_length=1)
    rule_version: str = Field(min_length=1)


# ---------------------------------------------------------------- contract models
class AttemptFact(_Frozen):
    n: int = Field(ge=1)
    status: TestStatus


class DeterministicFacts(_Frozen):
    check_status: CheckStatus
    attempts: list[AttemptFact]
    base_status: TestStatus | None = None
    changed_files_count: int = Field(ge=0)


class PackCluster(_Frozen):
    test_key: str = Field(min_length=1)
    tool: Tool
    occurrences: int = Field(ge=1)


class EvidenceItem(_Frozen):
    ref: str = Field(pattern=r"^E[0-9]+$")
    kind: EvidenceKind
    source: str = Field(min_length=1)
    text: str


class EvidencePack(_Frozen):
    """LLM input, pack_version 1. Allow-listed fields only (AC-019)."""

    pack_version: Literal["1"] = "1"
    contract: Literal["triage-v1"] = "triage-v1"
    cluster: PackCluster
    deterministic_facts: DeterministicFacts
    evidence: list[EvidenceItem]
    allowed_categories: list[Category] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_refs(self) -> Self:
        refs = [e.ref for e in self.evidence]
        if len(refs) != len(set(refs)):
            raise ValueError("evidence refs must be unique")
        return self


class TriageOutput(_Frozen):
    """LLM output schema. No verdict field exists by design (AC-024).

    Membership checks that need the pack (category in allowed_categories, refs and
    files present in the pack, PII re-scan) belong to the output Validator.
    """

    category: Category
    hypothesis: Annotated[str, StringConstraints(min_length=1, max_length=600)]
    evidence_refs: list[str] = Field(min_length=1)
    suspected_files: list[str] = Field(default_factory=list)
    confidence: Confidence
    next_check: Annotated[str, StringConstraints(min_length=1, max_length=300)]
    insufficient_evidence: bool

    @model_validator(mode="after")
    def _insufficient_means_investigate(self) -> Self:
        if self.insufficient_evidence and self.category is not Category.TO_INVESTIGATE:
            raise ValueError("insufficient_evidence requires category TO_INVESTIGATE")
        return self
