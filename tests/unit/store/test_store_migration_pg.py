"""T-301 integration: Alembic round trip and constraints on a real PostgreSQL.

Runs only when ``QA_DATABASE_URL`` is set and the server is reachable; otherwise each
test is skipped with the reason (CI has no database; CI settings are unchanged). An
authentication failure has its own skip reason (sqlstate 28P01, or the server's text for
it). The skip-reason helper itself, and that a badly encoded URL never reaches it, are
tested without a database.

Never touches the configured database's tables: every test module run creates a scratch
database ``qa_agent_t301_<random>`` on the same server, migrates it, and drops it.
Only synthetic values are inserted.
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Engine, insert, inspect, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from qa_agent.store.db import DATABASE_URL_ENV, database_url, make_engine, redact_url
from qa_agent.store.tables import Analysis, CheckResultRow, metadata

ROOT = Path(__file__).resolve().parents[3]
TABLES = set(metadata.tables)


INVALID_PASSWORD_SQLSTATE = "28P01"
# psycopg 3 leaves ``sqlstate`` None when libpq fails at connect time (no result), so the
# server's 28P01 text is the signal there. Only used to pick the reason; never shown.
INVALID_PASSWORD_MESSAGE = "password authentication failed"


def connect_failure_reason(base: URL, exc: OperationalError) -> str:
    """Skip reason for a failed connection. An authentication failure (sqlstate 28P01)
    means ``QA_DATABASE_URL`` was set but is wrong, so it is named apart from an
    unreachable server (REV-028 N-1). The reason names only what was observed: 28P01 when
    psycopg gave that sqlstate, otherwise the matched server text (REV-030 RN-2). The URL
    is shown redacted."""
    orig = exc.orig
    sqlstate = getattr(orig, "sqlstate", None)
    if sqlstate == INVALID_PASSWORD_SQLSTATE or INVALID_PASSWORD_MESSAGE in str(orig):
        observed = (
            f"invalid_password, {INVALID_PASSWORD_SQLSTATE}"
            if sqlstate == INVALID_PASSWORD_SQLSTATE
            else INVALID_PASSWORD_MESSAGE
        )
        return (
            f"PostgreSQL authentication failed for {redact_url(base)} "
            f"({observed}): "
            f"check the {DATABASE_URL_ENV} credentials"
        )
    return f"PostgreSQL not reachable at {redact_url(base)} ({type(orig).__name__})"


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
        pytest.skip(connect_failure_reason(base, exc))
    except ProgrammingError as exc:
        admin.dispose()
        pytest.skip(f"cannot create a scratch database ({type(exc.orig).__name__})")
    try:
        yield base.set(database=name)
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


# Real psycopg 3.3 / libpq texts (REV-030 probe-n1 C1, C3, C5, C6, C8; refused port as
# libpq words it). Every negative one holds "failed", so a wider match is caught (RN-1).
_AT = 'connection failed: connection to server at "127.0.0.1", port 55441 failed: '
_AUTH_TEXT = _AT + 'FATAL:  password authentication failed for user "qa"'
_NOT_AUTH_TEXTS = [
    'connection failed: connection to server at "127.0.0.1", port 1 failed: '
    "Connection refused\n\tIs the server running on that host and accepting TCP/IP "
    "connections?",
    _AT + 'FATAL:  database "qa_agent_no_such_db" does not exist',
    _AT + "server does not support SSL, but SSL was required",
    "failed to resolve host 'nohost.invalid': [Errno 11001] getaddrinfo failed",
    "connection timeout expired",
]


@pytest.mark.parametrize(
    ("sqlstate", "message", "expected", "observed"),
    [
        ("28P01", _AUTH_TEXT, "authentication failed", "(invalid_password, 28P01)"),
        # sqlstate alone (no auth text) still names the failure (REV-032 nit RN2-1).
        ("28P01", "synthetic", "authentication failed", "(invalid_password, 28P01)"),
        # psycopg 3 connect-time failure: sqlstate None, libpq text only; 28P01 not claimed.
        (None, _AUTH_TEXT, "authentication failed", f"({INVALID_PASSWORD_MESSAGE})"),
        *[(None, text_, "not reachable", "(_Orig)") for text_ in _NOT_AUTH_TEXTS],
        ("08006", _NOT_AUTH_TEXTS[0], "not reachable", "(_Orig)"),
        ("3D000", _NOT_AUTH_TEXTS[1], "not reachable", "(_Orig)"),
    ],
    ids=[
        "28P01",
        "28P01-sqlstate-only",
        "auth-text-only",
        "refused",
        "no-database",
        "ssl-required",
        "unknown-host",
        "timeout",
        "08006",
        "3D000",
    ],
)
def test_connect_failure_reason_names_auth_failure(sqlstate, message, expected, observed):
    """N-1 (no database needed): a wrong password is not reported as 'not reachable', other
    real failures are not reported as authentication, and 28P01 is cited only when seen."""
    secret = "Synthetic-Fake-Pw-N1"

    class _Orig(Exception):
        pass

    orig = _Orig(message)
    orig.sqlstate = sqlstate
    base = database_url({DATABASE_URL_ENV: f"postgresql+psycopg://qa:{secret}@127.0.0.1:1/x"})
    reason = connect_failure_reason(base, OperationalError("SELECT 1", None, orig))
    assert expected in reason and observed in reason
    assert (INVALID_PASSWORD_SQLSTATE in reason) == (sqlstate == INVALID_PASSWORD_SQLSTATE)
    assert secret not in reason and "qa:***@" in reason


RS1_SENTINEL = "Synthetic-Fake-Pw-RS1"
RS1_FRAGMENT = "SyntheticRs1Frag"


@pytest.mark.parametrize(
    "raw",
    [
        f"postgresql+psycopg://qa:ab@{RS1_FRAGMENT}/{RS1_SENTINEL}@127.0.0.1:55441/qa_agent",
        f"postgresql+psycopg://qa:ab@{RS1_FRAGMENT}?sslmode={RS1_SENTINEL}@127.0.0.1:55441/x",
        f"postgresql+psycopg://qa:ab@[{RS1_SENTINEL}]@127.0.0.1:55441/qa_agent",
        f"postgresql+psycopg://qa/x:{RS1_SENTINEL}@127.0.0.1:55441/qa_agent",
    ],
    ids=["at-slash", "at-query", "at-bracket", "slash-in-username"],
)
def test_badly_encoded_url_never_reaches_skip_reason(raw):
    """REV-030 RS-1 (no database needed): run this module's integration fixture in a child
    pytest with each URL. It is rejected before any connection, so there is no skip reason,
    and no output holds the password tail or fragment."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", __file__, "-q", "-rs", "-p", "no:cacheprovider"]
        + ["-k", "round_trip"],
        cwd=ROOT,
        env={**os.environ, DATABASE_URL_ENV: raw},
        capture_output=True,
        text=True,
        timeout=180,
    )
    out = proc.stdout + proc.stderr
    assert RS1_SENTINEL not in out and RS1_FRAGMENT not in out
    assert "DatabaseUrlError" in out and "SKIPPED" not in out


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


NON_ACCEPTED = (
    "REJECTED_UNGROUNDED",
    "PROVIDER_INVALID",
    "PROVIDER_ERROR",
    "BLOCKED_BY_GUARDRAIL",
)


def _null_report(conn, table: str, column: str, ids: list[int]) -> dict[int, str]:
    """Per row: 'SQL NULL' or the jsonb type of the stored value ('null' = JSON null)."""
    rows = conn.execute(
        text(
            f"SELECT id, CASE WHEN {column} IS NULL THEN 'SQL NULL' "
            f"ELSE jsonb_typeof({column}) END FROM {table} WHERE id = ANY(:ids)"
        ),
        {"ids": ids},
    ).all()
    return dict(rows)


def test_none_is_sql_null_through_orm_and_core(conn):
    """REV-028 SF-1: loader-style inserts that pass ``output=None`` / ``counts=None``
    (ORM Session and Core executemany, ACCEPTED and non-ACCEPTED rows mixed) succeed and
    store SQL NULL, so ``ck_analysis_output_iff_accepted`` holds."""
    ids = _seed(conn)
    cluster, run = ids["cluster"], ids["run"]
    accepted = {"category": "FLAKY", "summary": "synthetic"}

    def record(outcome: str) -> dict:
        output = accepted if outcome == "ACCEPTED" else None
        return _analysis(cluster, outcome=outcome, output=output)

    with Session(bind=conn, join_transaction_mode="create_savepoint") as session:
        orm_rows = [Analysis(**record(o)) for o in ("ACCEPTED", *NON_ACCEPTED)]
        checks = [
            CheckResultRow(ci_run_id=run, check_id="c1", required=True, status="PASS", counts=None),
            CheckResultRow(
                ci_run_id=run, check_id="c2", required=False, status="FAIL", counts={"failed": 1}
            ),
        ]
        session.add_all([*orm_rows, *checks])
        session.flush()
        orm_ids = [a.id for a in orm_rows]
        check_ids = [c.id for c in checks]
        session.commit()

    core_records = [record(o) for o in (*NON_ACCEPTED, "ACCEPTED", "PROVIDER_ERROR")]
    conn.execute(insert(Analysis.__table__), core_records)
    conn.execute(
        insert(CheckResultRow.__table__),
        [
            {"ci_run_id": run, "check_id": "c3", "required": True, "status": "N/A", "counts": None},
            {"ci_run_id": run, "check_id": "c4", "required": True, "status": "PASS", "counts": {}},
        ],
    )
    core_ids = list(
        conn.execute(
            text("SELECT id FROM analysis WHERE analysis_id = ANY(:a) ORDER BY id"),
            {"a": [r["analysis_id"] for r in core_records]},
        ).scalars()
    )
    assert len(core_ids) == len(core_records)

    outcomes = dict(
        conn.execute(
            text("SELECT id, outcome FROM analysis WHERE id = ANY(:ids)"),
            {"ids": orm_ids + core_ids},
        ).all()
    )
    stored = _null_report(conn, "analysis", "output", orm_ids + core_ids)
    for row_id, outcome in outcomes.items():
        assert stored[row_id] == ("object" if outcome == "ACCEPTED" else "SQL NULL"), outcome
    assert sorted(outcomes.values()) == sorted(["ACCEPTED", *NON_ACCEPTED] * 2 + ["PROVIDER_ERROR"])

    counts = _null_report(conn, "check_result", "counts", check_ids)
    assert counts == {check_ids[0]: "SQL NULL", check_ids[1]: "object"}
    core_counts = dict(
        conn.execute(
            text(
                "SELECT check_id, CASE WHEN counts IS NULL THEN 'SQL NULL' "
                "ELSE jsonb_typeof(counts) END FROM check_result WHERE check_id IN ('c3', 'c4')"
            )
        ).all()
    )
    assert core_counts == {"c3": "SQL NULL", "c4": "object"}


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
