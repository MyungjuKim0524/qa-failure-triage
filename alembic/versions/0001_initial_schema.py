"""Initial schema: ARCHITECTURE data model (Phase 3), T-301.

Revision ID: 0001
Revises:
Create Date: 2026-12-26

Value sets are literals on purpose (a migration must not change when code changes);
tests/unit/store keeps them equal to qa_agent.store.tables.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ARTIFACT_STATUSES = ("OK", "EXPIRED", "REJECTED")
DECIDED_BY = ("RULE", "LLM", "NONE")
TOOLS = ("pytest", "vitest", "playwright")
TEST_STATUSES = ("PASSED", "FAILED", "ERROR", "SKIPPED")
CHECK_STATUSES = ("PASS", "FAIL", "NOT_RUN", "N/A")
VERDICTS = ("PASS", "FAIL", "BLOCKED", "UNSTABLE")
CATEGORIES = (
    "PRODUCT_DEFECT",
    "TEST_DEFECT",
    "ENVIRONMENT",
    "FLAKY",
    "NOT_RUN",
    "TO_INVESTIGATE",
)
ANALYSIS_OUTCOMES = (
    "ACCEPTED",
    "REJECTED_UNGROUNDED",
    "PROVIDER_INVALID",
    "PROVIDER_ERROR",
    "BLOCKED_BY_GUARDRAIL",
)

# Creation (dependency) order; downgrade drops them in reverse.
TABLES = (
    "repository",
    "ci_run",
    "ci_job",
    "raw_artifact",
    "test_case",
    "test_result",
    "check_result",
    "run_verdict",
    "failure_cluster",
    "analysis",
)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _pk() -> sa.Column:
    return sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False)


def _run_fk(table: str) -> list:
    return [
        sa.Column("ci_run_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["ci_run_id"],
            ["ci_run.id"],
            name=op.f(f"fk_{table}_ci_run_id_ci_run"),
            ondelete="CASCADE",
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "repository",
        _pk(),
        sa.Column("owner", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_repository")),
        sa.UniqueConstraint("owner", "name", name=op.f("uq_repository_owner_name")),
    )

    op.create_table(
        "ci_run",
        _pk(),
        sa.Column("repository_id", sa.BigInteger(), nullable=False),
        sa.Column("gh_run_id", sa.BigInteger(), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("head_sha", sa.String(40), nullable=False),
        sa.Column("head_branch", sa.Text(), nullable=True),
        sa.Column("event", sa.Text(), nullable=False),
        sa.Column("pr_number", sa.Integer(), nullable=True),
        sa.Column("conclusion", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ci_run")),
        sa.ForeignKeyConstraint(
            ["repository_id"], ["repository.id"], name=op.f("fk_ci_run_repository_id_repository")
        ),
        sa.UniqueConstraint(
            "repository_id",
            "gh_run_id",
            "attempt",
            name=op.f("uq_ci_run_repository_id_gh_run_id_attempt"),
        ),
        sa.CheckConstraint("attempt >= 1", name=op.f("ck_ci_run_attempt_positive")),
    )

    op.create_table(
        "ci_job",
        _pk(),
        *_run_fk("ci_job"),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("conclusion", sa.Text(), nullable=True),
        sa.Column("failed_step", sa.Text(), nullable=True),
        sa.Column("log_ref", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ci_job")),
    )
    op.create_index(op.f("ix_ci_job_ci_run_id"), "ci_job", ["ci_run_id"])

    op.create_table(
        "raw_artifact",
        _pk(),
        *_run_fk("raw_artifact"),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("path", sa.Text(), nullable=True),
        sa.Column("sha256", sa.String(64), nullable=True),
        sa.Column("size", sa.BigInteger(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_raw_artifact")),
        sa.UniqueConstraint("ci_run_id", "name", name=op.f("uq_raw_artifact_ci_run_id_name")),
        sa.CheckConstraint(_in("status", ARTIFACT_STATUSES), name=op.f("ck_raw_artifact_status")),
        sa.CheckConstraint(
            "status <> 'OK' OR (sha256 IS NOT NULL AND size IS NOT NULL)",
            name=op.f("ck_raw_artifact_ok_has_file"),
        ),
        sa.CheckConstraint(
            "size IS NULL OR size >= 0", name=op.f("ck_raw_artifact_size_non_negative")
        ),
    )

    op.create_table(
        "test_case",
        _pk(),
        sa.Column("repository_id", sa.BigInteger(), nullable=False),
        sa.Column("test_key", sa.Text(), nullable=False),
        sa.Column("tool", sa.String(16), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_test_case")),
        sa.ForeignKeyConstraint(
            ["repository_id"], ["repository.id"], name=op.f("fk_test_case_repository_id_repository")
        ),
        sa.UniqueConstraint(
            "repository_id", "test_key", name=op.f("uq_test_case_repository_id_test_key")
        ),
        sa.CheckConstraint(_in("tool", TOOLS), name=op.f("ck_test_case_tool")),
    )

    op.create_table(
        "test_result",
        _pk(),
        *_run_fk("test_result"),
        sa.Column("test_case_id", sa.BigInteger(), nullable=False),
        sa.Column("raw_artifact_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("duration_ms", sa.BigInteger(), nullable=True),
        sa.Column("message_hash", sa.Text(), nullable=True),
        sa.Column("message_excerpt_sanitized", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_test_result")),
        sa.ForeignKeyConstraint(
            ["test_case_id"], ["test_case.id"], name=op.f("fk_test_result_test_case_id_test_case")
        ),
        sa.ForeignKeyConstraint(
            ["raw_artifact_id"],
            ["raw_artifact.id"],
            name=op.f("fk_test_result_raw_artifact_id_raw_artifact"),
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(_in("status", TEST_STATUSES), name=op.f("ck_test_result_status")),
        sa.CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0",
            name=op.f("ck_test_result_duration_non_negative"),
        ),
    )
    op.create_index(op.f("ix_test_result_ci_run_id"), "test_result", ["ci_run_id"])
    op.create_index(op.f("ix_test_result_test_case_id"), "test_result", ["test_case_id"])
    op.create_index(op.f("ix_test_result_raw_artifact_id"), "test_result", ["raw_artifact_id"])

    op.create_table(
        "check_result",
        _pk(),
        *_run_fk("check_result"),
        sa.Column("check_id", sa.Text(), nullable=False),
        sa.Column("required", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("counts", postgresql.JSONB(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_check_result")),
        sa.CheckConstraint(_in("status", CHECK_STATUSES), name=op.f("ck_check_result_status")),
    )
    op.create_index(op.f("ix_check_result_ci_run_id"), "check_result", ["ci_run_id"])

    op.create_table(
        "run_verdict",
        *_run_fk("run_verdict"),
        sa.Column("verdict", sa.String(16), nullable=False),
        sa.Column(
            "reasons", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column("policy_version", sa.Text(), nullable=False),
        sa.Column("rule_version", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("ci_run_id", name=op.f("pk_run_verdict")),
        sa.CheckConstraint(_in("verdict", VERDICTS), name=op.f("ck_run_verdict_verdict")),
    )

    op.create_table(
        "failure_cluster",
        _pk(),
        *_run_fk("failure_cluster"),
        sa.Column("cluster_key", sa.Text(), nullable=False),
        sa.Column("category", sa.String(32), nullable=True),
        sa.Column("decided_by", sa.String(8), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_failure_cluster")),
        sa.CheckConstraint(
            "category IS NULL OR " + _in("category", CATEGORIES),
            name=op.f("ck_failure_cluster_category"),
        ),
        sa.CheckConstraint(
            _in("decided_by", DECIDED_BY), name=op.f("ck_failure_cluster_decided_by")
        ),
    )
    op.create_index(op.f("ix_failure_cluster_ci_run_id"), "failure_cluster", ["ci_run_id"])

    op.create_table(
        "analysis",
        _pk(),
        sa.Column("analysis_id", sa.String(64), nullable=False),
        sa.Column("failure_cluster_id", sa.BigInteger(), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("release_version", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.Column("input_hash", sa.String(64), nullable=True),
        sa.Column("pack_size", sa.Integer(), nullable=True),
        sa.Column("masked_count", sa.Integer(), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("output", postgresql.JSONB(), nullable=True),
        sa.Column("output_masked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "output_mask_counts",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analysis")),
        sa.ForeignKeyConstraint(
            ["failure_cluster_id"],
            ["failure_cluster.id"],
            name=op.f("fk_analysis_failure_cluster_id_failure_cluster"),
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("analysis_id", name=op.f("uq_analysis_analysis_id")),
        sa.CheckConstraint(_in("outcome", ANALYSIS_OUTCOMES), name=op.f("ck_analysis_outcome")),
        sa.CheckConstraint("attempt >= 1", name=op.f("ck_analysis_attempt_positive")),
        sa.CheckConstraint("masked_count >= 0", name=op.f("ck_analysis_masked_count_non_negative")),
        sa.CheckConstraint(
            "(outcome = 'ACCEPTED') = (output IS NOT NULL)",
            name=op.f("ck_analysis_output_iff_accepted"),
        ),
        sa.CheckConstraint(
            "outcome = 'ACCEPTED' OR NOT output_masked",
            name=op.f("ck_analysis_output_masked_needs_accepted"),
        ),
    )
    op.create_index(op.f("ix_analysis_failure_cluster_id"), "analysis", ["failure_cluster_id"])


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
