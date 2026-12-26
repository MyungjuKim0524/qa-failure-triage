"""SQLAlchemy 2 table models (ARCHITECTURE "data model (Phase 3)", T-301, REQ-010).

Tables and UNIQUE constraints follow the ARCHITECTURE table as written. Additions,
all reported in the T-301 handoff:

- ``analysis`` follows the ``analysis.jsonl`` record (:class:`qa_agent.llm.analysis.
  AnalysisRecord`): ``analysis_id`` (UNIQUE, idempotent load), ``attempt``, ``reason``,
  ``output_masked``, ``output_mask_counts`` (T-110 handoff). ``run_id`` and
  ``cluster_ref`` of the record are resolved to ``failure_cluster_id`` by the loader.
- CHECK constraints on value-set columns (values from :mod:`qa_agent.domain.models`,
  ``raw_artifact.status`` and ``failure_cluster.decided_by`` from the table), the
  ``raw_artifact`` OK row has a sha256 and size, and an ``analysis`` row has ``output``
  exactly when the outcome is ACCEPTED (validator rule, PRIV-003).
- Indexes on foreign keys not covered by a UNIQUE constraint; ``ON DELETE CASCADE`` from
  ``ci_run`` to its rows (a run is the unit of load, rebuild and purge) and from
  ``failure_cluster`` to ``analysis``.

Only sanitized text is stored: ``test_result.message_excerpt_sanitized``, never a raw
log or message (ARCHITECTURE "data retention", REQ-010). ``run_verdict`` is written only
by the Judge and ``analysis`` only by the Provider path (AC-024); nothing in this module
links the two.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from qa_agent.domain.models import (
    AnalysisOutcome,
    Category,
    CheckStatus,
    TestStatus,
    Tool,
    Verdict,
)

# Deterministic constraint names, so Alembic migrations can refer to them.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# Value sets enforced by CHECK constraints. The migration repeats them as literals; a
# unit test keeps the two equal.
ARTIFACT_STATUSES = ("OK", "EXPIRED", "REJECTED")
DECIDED_BY = ("RULE", "LLM", "NONE")
TOOLS = tuple(t.value for t in Tool)
TEST_STATUSES = tuple(s.value for s in TestStatus)
CHECK_STATUSES = tuple(s.value for s in CheckStatus)
VERDICTS = tuple(v.value for v in Verdict)
CATEGORIES = tuple(c.value for c in Category)
ANALYSIS_OUTCOMES = tuple(o.value for o in AnalysisOutcome)

# Type of every nullable JSONB column. With the default ``none_as_null=False`` SQLAlchemy
# sends Python ``None`` as JSON ``null`` (which ``IS NOT NULL``) in ORM and Core inserts,
# so every non-ACCEPTED analysis row would break ``ck_analysis_output_iff_accepted``
# (REV-028 SF-1). The DDL is the same; migration 0001 is unchanged.
JSONB_NULLABLE = JSONB(none_as_null=True)

SHA256_HEX_LEN = 64
GIT_SHA_LEN = 40


def in_values(column: str, values: tuple[str, ...]) -> str:
    """SQL text ``column IN ('a', 'b')`` for a CHECK constraint (fixed literals only)."""
    for value in values:
        if "'" in value:
            raise ValueError("value-set literals must not contain quotes")
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _pk() -> Mapped[int]:
    return mapped_column(BigInteger, Identity(always=False), primary_key=True)


def _run_fk() -> Mapped[int]:
    return mapped_column(
        BigInteger, ForeignKey("ci_run.id", ondelete="CASCADE"), nullable=False, index=True
    )


class Repository(Base):
    __tablename__ = "repository"
    __table_args__ = (UniqueConstraint("owner", "name"),)

    id: Mapped[int] = _pk()
    owner: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)


class CiRun(Base):
    __tablename__ = "ci_run"
    __table_args__ = (
        UniqueConstraint("repository_id", "gh_run_id", "attempt"),
        CheckConstraint("attempt >= 1", name="attempt_positive"),
    )

    id: Mapped[int] = _pk()
    repository_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("repository.id"), nullable=False
    )
    gh_run_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    head_sha: Mapped[str] = mapped_column(String(GIT_SHA_LEN), nullable=False)
    head_branch: Mapped[str | None] = mapped_column(Text)
    event: Mapped[str] = mapped_column(Text, nullable=False)
    pr_number: Mapped[int | None] = mapped_column(Integer)
    conclusion: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CiJob(Base):
    __tablename__ = "ci_job"

    id: Mapped[int] = _pk()
    ci_run_id: Mapped[int] = _run_fk()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    conclusion: Mapped[str | None] = mapped_column(Text)
    failed_step: Mapped[str | None] = mapped_column(Text)
    log_ref: Mapped[str | None] = mapped_column(Text)


class RawArtifact(Base):
    __tablename__ = "raw_artifact"
    __table_args__ = (
        UniqueConstraint("ci_run_id", "name"),
        CheckConstraint(in_values("status", ARTIFACT_STATUSES), name="status"),
        CheckConstraint(
            "status <> 'OK' OR (sha256 IS NOT NULL AND size IS NOT NULL)", name="ok_has_file"
        ),
        CheckConstraint("size IS NULL OR size >= 0", name="size_non_negative"),
    )

    id: Mapped[int] = _pk()
    # Covered by the UNIQUE (ci_run_id, name) index; no separate index.
    ci_run_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("ci_run.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    path: Mapped[str | None] = mapped_column(Text)
    sha256: Mapped[str | None] = mapped_column(String(SHA256_HEX_LEN))
    size: Mapped[int | None] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(16), nullable=False)


class TestCase(Base):
    __tablename__ = "test_case"
    __test__ = False  # not a pytest test class
    __table_args__ = (
        UniqueConstraint("repository_id", "test_key"),
        CheckConstraint(in_values("tool", TOOLS), name="tool"),
    )

    id: Mapped[int] = _pk()
    repository_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("repository.id"), nullable=False
    )
    test_key: Mapped[str] = mapped_column(Text, nullable=False)
    tool: Mapped[str] = mapped_column(String(16), nullable=False)


class TestResult(Base):
    __tablename__ = "test_result"
    __test__ = False  # not a pytest test class
    __table_args__ = (
        CheckConstraint(in_values("status", TEST_STATUSES), name="status"),
        CheckConstraint("duration_ms IS NULL OR duration_ms >= 0", name="duration_non_negative"),
    )

    id: Mapped[int] = _pk()
    ci_run_id: Mapped[int] = _run_fk()
    test_case_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("test_case.id"), nullable=False, index=True
    )
    # Every result traces back to its raw file (ARCHITECTURE: raw/normalized relation).
    raw_artifact_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("raw_artifact.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(BigInteger)
    message_hash: Mapped[str | None] = mapped_column(Text)
    message_excerpt_sanitized: Mapped[str | None] = mapped_column(Text)


class CheckResultRow(Base):
    """Evidence convention v1 check result (check_id, required, status, counts, reason)."""

    __tablename__ = "check_result"
    __table_args__ = (CheckConstraint(in_values("status", CHECK_STATUSES), name="status"),)

    id: Mapped[int] = _pk()
    ci_run_id: Mapped[int] = _run_fk()
    check_id: Mapped[str] = mapped_column(Text, nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    counts: Mapped[dict[str, Any] | None] = mapped_column(JSONB_NULLABLE)
    reason: Mapped[str | None] = mapped_column(Text)


class RunVerdictRow(Base):
    """Written only by the Judge (AC-024)."""

    __tablename__ = "run_verdict"
    __table_args__ = (CheckConstraint(in_values("verdict", VERDICTS), name="verdict"),)

    ci_run_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("ci_run.id", ondelete="CASCADE"), primary_key=True
    )
    verdict: Mapped[str] = mapped_column(String(16), nullable=False)
    reasons: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    policy_version: Mapped[str] = mapped_column(Text, nullable=False)
    rule_version: Mapped[str] = mapped_column(Text, nullable=False)


class FailureClusterRow(Base):
    __tablename__ = "failure_cluster"
    __table_args__ = (
        # NULL = no rule decided (rules.classify.FailureCluster.category).
        CheckConstraint(
            "category IS NULL OR " + in_values("category", CATEGORIES), name="category"
        ),
        CheckConstraint(in_values("decided_by", DECIDED_BY), name="decided_by"),
    )

    id: Mapped[int] = _pk()
    ci_run_id: Mapped[int] = _run_fk()
    cluster_key: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(String(32))
    decided_by: Mapped[str] = mapped_column(String(8), nullable=False)


class Analysis(Base):
    """One provider attempt (``analysis.jsonl`` record). Written only by the Provider
    path; it has no column for check statuses or run verdicts (AC-024)."""

    __tablename__ = "analysis"
    __table_args__ = (
        UniqueConstraint("analysis_id"),
        CheckConstraint(in_values("outcome", ANALYSIS_OUTCOMES), name="outcome"),
        CheckConstraint("attempt >= 1", name="attempt_positive"),
        CheckConstraint("masked_count >= 0", name="masked_count_non_negative"),
        # The validated output is kept only when ACCEPTED (validator, PRIV-003).
        CheckConstraint(
            "(outcome = 'ACCEPTED') = (output IS NOT NULL)", name="output_iff_accepted"
        ),
        CheckConstraint(
            "outcome = 'ACCEPTED' OR NOT output_masked", name="output_masked_needs_accepted"
        ),
    )

    id: Mapped[int] = _pk()
    analysis_id: Mapped[str] = mapped_column(String(64), nullable=False)
    failure_cluster_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("failure_cluster.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    release_version: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version: Mapped[str] = mapped_column(Text, nullable=False)
    input_hash: Mapped[str | None] = mapped_column(String(SHA256_HEX_LEN))
    pack_size: Mapped[int | None] = mapped_column(Integer)
    masked_count: Mapped[int] = mapped_column(Integer, nullable=False)
    http_status: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    # SQL NULL when not ACCEPTED, so ``output_iff_accepted`` holds (JSONB_NULLABLE).
    output: Mapped[dict[str, Any] | None] = mapped_column(JSONB_NULLABLE)
    output_masked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    output_mask_counts: Mapped[dict[str, int]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


metadata = Base.metadata
