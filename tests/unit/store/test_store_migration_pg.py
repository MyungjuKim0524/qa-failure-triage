"""T-301 integration: Alembic round trip and constraints on a real PostgreSQL.

Runs only when ``QA_DATABASE_URL`` is set and the server is reachable; otherwise each
test is skipped with the reason (CI has no database; CI settings are unchanged).

Never touches the configured database's tables: every test module run creates a scratch
database ``qa_agent_t301_<random>`` on the same server, migrates it, and drops it.
Only synthetic values are inserted.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

from qa_agent.store.db import DATABASE_URL_ENV, database_url, make_engine, redact_url
from qa_agent.store.tables import metadata

ROOT = Path(__file__).resolve().parents[3]
TABLES = set(metadata.tables)


@pytest.fixture(scope="module")
def scratch_url() -> Iterator[URL]:
    if not os.environ.get(DATABASE_URL_ENV):
        pytest.skip(f"{DATABASE_URL_ENV} not set: PostgreSQL integration tests skipped")
    base = database_url()
    admin = make_engine(base, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3})
    name = f"qa_agent_t301_{uuid.uuid4().hex[:8]}"
    try:
        with admin.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    except OperationalError as exc:
        admin.dispose()
        pytest.skip(f"PostgreSQL not reachable at {redact_url(base)} ({type(exc.orig).__name__})")
    except ProgrammingError as exc:
        admin.dispose()
        pytest.skip(f"cannot create a scratch database ({type(exc.orig).__name__})")
    try:
        yield base.set(database=name)
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _cfg(url: URL) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.attributes["database_url"] = url
    cfg.attributes["configure_logger"] = False
    return cfg


def _user_tables(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names()) - {"alembic_version"}


def _revision(engine: Engine) -> str | None:
    with engine.connect() as conn:
        return MigrationContext.configure(conn).get_current_revision()


@pytest.fixture(scope="module")
def migrated(scratch_url: URL) -> Iterator[Engine]:
    cfg = _cfg(scratch_url)
    engine = make_engine(scratch_url)
    try:
        command.upgrade(cfg, "head")
        assert _user_tables(engine) == TABLES
        assert _revision(engine) == "0001"

        command.downgrade(cfg, "base")
        assert _user_tables(engine) == set()
        assert _revision(engine) is None

        command.upgrade(cfg, "head")
        assert _user_tables(engine) == TABLES
        assert _revision(engine) == "0001"
        yield engine
    finally:
        engine.dispose()


def test_round_trip_and_no_drift(migrated: Engine):
    with migrated.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), metadata)
    assert diff == []


# ------------------------------------------------------------------ constraints
NOW = datetime(2026, 12, 26, tzinfo=UTC)


def _insert(conn, table: str, **values) -> int | None:
    cols = ", ".join(values)
    params = ", ".join(f":{k}" for k in values)
    returning = " RETURNING ci_run_id" if table == "run_verdict" else " RETURNING id"
    row = conn.execute(text(f"INSERT INTO {table} ({cols}) VALUES ({params}){returning}"), values)
    return row.scalar_one()


@pytest.fixture
def conn(migrated: Engine):
    with migrated.connect() as connection:
        trans = connection.begin()
        try:
            yield connection
        finally:
            trans.rollback()


def _seed(conn) -> dict[str, int]:
    repo = _insert(conn, "repository", owner="synthetic-owner", name="synthetic-repo")
    run = _insert(
        conn,
        "ci_run",
        repository_id=repo,
        gh_run_id=1001,
        attempt=1,
        head_sha="a" * 40,
        event="push",
        collected_at=NOW,
    )
    art = _insert(
        conn,
        "raw_artifact",
        ci_run_id=run,
        name="junit",
        path="raw/junit.xml",
        sha256="b" * 64,
        size=10,
        status="OK",
    )
    case = _insert(
        conn, "test_case", repository_id=repo, test_key="vitest::a.test.ts::t", tool="vitest"
    )
    cluster = _insert(conn, "failure_cluster", ci_run_id=run, cluster_key="k", decided_by="NONE")
    return {"repo": repo, "run": run, "art": art, "case": case, "cluster": cluster}


def _analysis(cluster: int, **over) -> dict:
    values = {
        "analysis_id": uuid.uuid4().hex,
        "failure_cluster_id": cluster,
        "attempt": 1,
        "provider": "fake",
        "release_version": "r",
        "prompt_version": "triage-v1",
        "masked_count": 0,
        "outcome": "PROVIDER_ERROR",
        "created_at": NOW,
    }
    values.update(over)
    return values


def _violates(conn, constraint: str, table: str, **values) -> None:
    nested = conn.begin_nested()
    with pytest.raises(IntegrityError) as exc:
        _insert(conn, table, **values)
    nested.rollback()
    assert exc.value.orig.diag.constraint_name == constraint


def test_unique_constraints(conn):
    ids = _seed(conn)
    _violates(
        conn,
        "uq_repository_owner_name",
        "repository",
        owner="synthetic-owner",
        name="synthetic-repo",
    )
    _violates(
        conn,
        "uq_ci_run_repository_id_gh_run_id_attempt",
        "ci_run",
        repository_id=ids["repo"],
        gh_run_id=1001,
        attempt=1,
        head_sha="c" * 40,
        event="push",
        collected_at=NOW,
    )
    _violates(
        conn,
        "uq_raw_artifact_ci_run_id_name",
        "raw_artifact",
        ci_run_id=ids["run"],
        name="junit",
        status="EXPIRED",
    )
    _violates(
        conn,
        "uq_test_case_repository_id_test_key",
        "test_case",
        repository_id=ids["repo"],
        test_key="vitest::a.test.ts::t",
        tool="vitest",
    )
    _insert(
        conn,
        "run_verdict",
        ci_run_id=ids["run"],
        verdict="FAIL",
        policy_version="p1",
        rule_version="r1",
    )
    _violates(
        conn,
        "pk_run_verdict",
        "run_verdict",
        ci_run_id=ids["run"],
        verdict="PASS",
        policy_version="p1",
        rule_version="r1",
    )
    first = _analysis(ids["cluster"])
    _insert(conn, "analysis", **first)
    _violates(
        conn,
        "uq_analysis_analysis_id",
        "analysis",
        **_analysis(ids["cluster"], analysis_id=first["analysis_id"]),
    )

    # Same natural key under another attempt / repository is allowed.
    _insert(
        conn,
        "ci_run",
        repository_id=ids["repo"],
        gh_run_id=1001,
        attempt=2,
        head_sha="a" * 40,
        event="push",
        collected_at=NOW,
    )


def test_check_constraints(conn):
    ids = _seed(conn)
    _violates(
        conn,
        "ck_raw_artifact_status",
        "raw_artifact",
        ci_run_id=ids["run"],
        name="x",
        status="MISSING",
    )
    _violates(
        conn,
        "ck_raw_artifact_ok_has_file",
        "raw_artifact",
        ci_run_id=ids["run"],
        name="y",
        status="OK",
    )
    _violates(
        conn,
        "ck_test_case_tool",
        "test_case",
        repository_id=ids["repo"],
        test_key="k2",
        tool="jest",
    )
    _violates(
        conn,
        "ck_failure_cluster_decided_by",
        "failure_cluster",
        ci_run_id=ids["run"],
        cluster_key="k2",
        decided_by="HUMAN",
    )
    _violates(
        conn,
        "ck_run_verdict_verdict",
        "run_verdict",
        ci_run_id=ids["run"],
        verdict="MAYBE",
        policy_version="p",
        rule_version="r",
    )
    _violates(
        conn,
        "ck_analysis_output_iff_accepted",
        "analysis",
        **_analysis(ids["cluster"], outcome="ACCEPTED"),
    )
    _violates(
        conn,
        "ck_analysis_output_iff_accepted",
        "analysis",
        **_analysis(ids["cluster"], output='{"category": "FLAKY"}'),
    )
    _violates(
        conn,
        "ck_analysis_output_masked_needs_accepted",
        "analysis",
        **_analysis(ids["cluster"], output_masked=True),
    )
    _violates(
        conn,
        "ck_analysis_outcome",
        "analysis",
        **_analysis(ids["cluster"], outcome="LLM_SAYS_PASS"),
    )


def test_defaults_and_cascade(conn):
    ids = _seed(conn)
    aid = _insert(conn, "analysis", **_analysis(ids["cluster"]))
    row = conn.execute(
        text("SELECT output_masked, output_mask_counts FROM analysis WHERE id = :i"), {"i": aid}
    ).one()
    assert row == (False, {})
    _insert(
        conn,
        "test_result",
        ci_run_id=ids["run"],
        test_case_id=ids["case"],
        raw_artifact_id=ids["art"],
        status="FAILED",
        message_excerpt_sanitized="synthetic [MASKED]",
    )
    conn.execute(text("DELETE FROM ci_run WHERE id = :i"), {"i": ids["run"]})
    for table in ("raw_artifact", "test_result", "failure_cluster", "analysis"):
        assert conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() == 0, table
    # Shared rows stay.
    assert conn.execute(text("SELECT count(*) FROM test_case")).scalar_one() == 1
