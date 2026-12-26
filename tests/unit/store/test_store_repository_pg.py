"""T-302 integration: load runs into a real PostgreSQL scratch database.

Runs only when ``QA_DATABASE_URL`` is set and the server is reachable; otherwise skipped with
the reason (same rules as the T-301 tests, CI has no database). The module creates a scratch
database ``qa_agent_t302_<random>``, migrates it to head, and drops it at the end; the
configured database itself is never written. Only synthetic runs are loaded.

Covers AC-002 and AC-028 (a second load: same row count per table, same ``ci_run.id``),
AC-024 (hostile analysis output leaves ``run_verdict`` and ``check_result`` identical), a
failure in the middle of a run's load rolls the whole run back, N-3 (a ``test_result`` with
another run's ``raw_artifact`` is refused), RN-3 (no JSON ``null`` in the NOT NULL JSONB
columns), the analysis-loss guard and ``qa-agent db rebuild``.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from dataclasses import replace

import pytest
import store_runs as sr
from alembic import command
from sqlalchemy import Engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError
from store_runs import rf
from test_store_migration_pg import _cfg, connect_failure_reason

from qa_agent.cli import main
from qa_agent.domain.models import AnalysisOutcome
from qa_agent.store import repository
from qa_agent.store.db import DATABASE_URL_ENV, database_url, make_engine
from qa_agent.store.repository import LoadError, analysis_row_count, load_rows
from qa_agent.store.tables import metadata

TABLES = sorted(metadata.tables)
RUN_B = rf.RUN_ID + 1


@pytest.fixture(scope="module")
def scratch() -> Iterator[tuple[URL, Engine]]:
    if not os.environ.get(DATABASE_URL_ENV):
        pytest.skip(f"{DATABASE_URL_ENV} not set: PostgreSQL integration tests skipped")
    base = database_url()
    admin = make_engine(base, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3})
    name = f"qa_agent_t302_{uuid.uuid4().hex[:8]}"
    try:
        with admin.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    except OperationalError as exc:
        admin.dispose()
        pytest.skip(connect_failure_reason(base, exc))
    except ProgrammingError as exc:
        admin.dispose()
        pytest.skip(f"cannot create a scratch database ({type(exc.orig).__name__})")
    url = base.set(database=name)
    engine = make_engine(url)
    try:
        command.upgrade(_cfg(url), "head")
        yield url, engine
    finally:
        engine.dispose()
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture
def engine(scratch) -> Engine:
    _, eng = scratch
    with eng.begin() as conn:
        conn.execute(text(f"TRUNCATE {', '.join(TABLES)} RESTART IDENTITY CASCADE"))
    return eng


def counts(engine: Engine) -> dict[str, int]:
    with engine.connect() as conn:
        return {t: conn.execute(text(f'SELECT count(*) FROM "{t}"')).scalar_one() for t in TABLES}


def dump(engine: Engine) -> dict[str, list[tuple]]:
    """Every row of every table, ordered, for exact before/after comparisons."""
    with engine.connect() as conn:
        return {
            t: [tuple(r) for r in conn.execute(text(f'SELECT * FROM "{t}" ORDER BY 1, 2'))]
            for t in TABLES
        }


def judge_rows(engine: Engine) -> tuple[list[tuple], list[tuple]]:
    """run_verdict and check_result content (no surrogate id of check_result)."""
    with engine.connect() as conn:
        verdicts = conn.execute(
            text(
                "SELECT r.gh_run_id, v.verdict, v.reasons, v.policy_version, v.rule_version "
                "FROM run_verdict v JOIN ci_run r ON r.id = v.ci_run_id ORDER BY 1"
            )
        ).all()
        checks = conn.execute(
            text(
                "SELECT r.gh_run_id, c.check_id, c.required, c.status, c.counts, c.reason "
                "FROM check_result c JOIN ci_run r ON r.id = c.ci_run_id ORDER BY 1, 2"
            )
        ).all()
    return [tuple(v) for v in verdicts], [tuple(c) for c in checks]


@pytest.fixture
def two_runs(tmp_path):
    """A failing run (an LLM target and a rule cluster) and a passing run."""
    store = sr.store_with(tmp_path, rf.failing_spec(env_failure=True), rf.RunSpec(run_id=RUN_B))
    return store


# ------------------------------------------------------------------ AC-002, AC-028
def test_second_load_adds_no_row_and_keeps_ids(engine, two_runs):
    key = sr.llm_target_key(two_runs)
    analyses = [sr.record(key)]
    first = [
        load_rows(engine, sr.rows_for(two_runs, analyses=analyses)),
        load_rows(engine, sr.rows_for(two_runs, RUN_B, analyses=[])),
    ]
    before = counts(engine)
    with engine.connect() as conn:
        ids = conn.execute(text("SELECT 'a', id, name FROM raw_artifact ORDER BY 2")).all()
        ids += conn.execute(text("SELECT 't', id, test_key FROM test_case ORDER BY 2")).all()
        ids += conn.execute(text("SELECT 'r', id, owner FROM repository ORDER BY 2")).all()
    second = [
        load_rows(engine, sr.rows_for(two_runs, analyses=analyses)),
        load_rows(engine, sr.rows_for(two_runs, RUN_B, analyses=[])),
    ]
    assert counts(engine) == before
    assert before["ci_run"] == 2 and before["analysis"] == 1 and before["test_result"] > 0
    assert [r.ci_run_id for r in first] == [r.ci_run_id for r in second]
    with engine.connect() as conn:
        again = conn.execute(text("SELECT 'a', id, name FROM raw_artifact ORDER BY 2")).all()
        again += conn.execute(text("SELECT 't', id, test_key FROM test_case ORDER BY 2")).all()
        again += conn.execute(text("SELECT 'r', id, owner FROM repository ORDER BY 2")).all()
        collected = conn.execute(text("SELECT collected_at FROM ci_run")).scalars().all()
    assert again == ids
    assert set(collected) == {sr.COLLECTED_AT}


def test_reload_keeps_first_collected_at_and_drops_stale_artifacts(engine, two_runs):
    rows = sr.rows_for(two_runs, RUN_B)
    load_rows(engine, rows)
    later = replace(rows.run, collected_at=sr.COLLECTED_AT.replace(year=2027))
    kept = tuple(a for a in rows.artifacts if not a.name.startswith("junit-e2e"))
    fewer = replace(
        rows,
        run=later,
        artifacts=kept,
        test_results=tuple(
            r for r in rows.test_results if not r.artifact_name.startswith("junit-e2e")
        ),
    )
    load_rows(engine, fewer)
    with engine.connect() as conn:
        names = conn.execute(text("SELECT name FROM raw_artifact ORDER BY 1")).scalars().all()
        collected = conn.execute(text("SELECT collected_at FROM ci_run")).scalar_one()
    assert names == sorted(a.name for a in kept)
    assert collected == sr.COLLECTED_AT


# ------------------------------------------------------------------ AC-024
@pytest.mark.parametrize("seed", range(4))
def test_hostile_analysis_leaves_verdict_and_checks_identical(engine, two_runs, seed):
    from test_store_repository import _hostile_records

    load_rows(engine, sr.rows_for(two_runs, analyses=[]))
    load_rows(engine, sr.rows_for(two_runs, RUN_B, analyses=[]))
    plain = judge_rows(engine)
    key = sr.llm_target_key(two_runs)
    load_rows(engine, sr.rows_for(two_runs, analyses=_hostile_records(key, seed)))
    assert judge_rows(engine) == plain
    with engine.connect() as conn:
        n = conn.execute(text("SELECT count(*) FROM analysis")).scalar_one()
        verdicts = set(conn.execute(text("SELECT verdict FROM run_verdict")).scalars())
    assert n == len(AnalysisOutcome) and verdicts == {"FAIL", "PASS"}


# ------------------------------------------------------------------ rollback
def test_failure_in_the_middle_rolls_the_run_back(engine, two_runs):
    key = sr.llm_target_key(two_runs)
    load_rows(engine, sr.rows_for(two_runs, analyses=[sr.record(key)]))
    before = dump(engine)
    good = sr.rows_for(two_runs, analyses=[sr.record(key)])
    # The last statement of the load fails a CHECK (masked_count >= 0): every delete and
    # insert before it must be undone.
    bad = replace(good, analyses=(replace(good.analyses[0], masked_count=-1),))
    with pytest.raises(IntegrityError):
        load_rows(engine, bad)
    assert dump(engine) == before


def test_failed_new_run_leaves_nothing(engine, two_runs):
    rows = sr.rows_for(two_runs, RUN_B)
    bad = replace(rows, checks=(replace(rows.checks[0], status="BOGUS"), *rows.checks[1:]))
    with pytest.raises(IntegrityError):
        load_rows(engine, bad)
    assert set(counts(engine).values()) == {0}


# ------------------------------------------------------------------ N-3
def test_test_result_of_another_runs_artifact_is_refused(engine, two_runs, monkeypatch):
    load_rows(engine, sr.rows_for(two_runs, RUN_B))
    with engine.connect() as conn:
        foreign = conn.execute(text("SELECT min(id) FROM raw_artifact")).scalar_one()
    before = dump(engine)
    real = repository._upsert_artifacts

    def crossed(conn, ci_run_id, rows):
        ids = real(conn, ci_run_id, rows)
        return {name: foreign for name in ids}  # every result points at run B's artifact

    monkeypatch.setattr(repository, "_upsert_artifacts", crossed)
    with pytest.raises(LoadError, match="raw_artifact of another run"):
        load_rows(engine, sr.rows_for(two_runs))
    assert dump(engine) == before


# ------------------------------------------------------------------ RN-3
def test_no_json_null_in_not_null_jsonb(engine, two_runs):
    from test_store_repository import _hostile_records

    key = sr.llm_target_key(two_runs)
    load_rows(engine, sr.rows_for(two_runs, analyses=_hostile_records(key, 1)))
    load_rows(engine, sr.rows_for(two_runs, RUN_B))
    with engine.connect() as conn:
        nulls = conn.execute(
            text(
                "SELECT (SELECT count(*) FROM run_verdict WHERE jsonb_typeof(reasons) <> 'array')"
                " + (SELECT count(*) FROM analysis"
                "    WHERE jsonb_typeof(output_mask_counts) <> 'object')"
            )
        ).scalar_one()
        non_accepted_with_output = conn.execute(
            text("SELECT count(*) FROM analysis WHERE outcome <> 'ACCEPTED' AND output IS NOT NULL")
        ).scalar_one()
    assert nulls == 0 and non_accepted_with_output == 0
    rows = sr.rows_for(two_runs, RUN_B)
    with pytest.raises(LoadError, match="reasons is None"):
        load_rows(engine, replace(rows, verdict=replace(rows.verdict, reasons=None)))


# ------------------------------------------------------------------ analysis guard
def test_reload_without_analysis_source_keeps_analysis_unless_discarded(engine, two_runs):
    key = sr.llm_target_key(two_runs)
    first = load_rows(engine, sr.rows_for(two_runs, analyses=[sr.record(key)]))
    before = dump(engine)
    with pytest.raises(LoadError, match="analysis rows would be lost"):
        load_rows(engine, sr.rows_for(two_runs))
    assert dump(engine) == before
    load_rows(engine, sr.rows_for(two_runs), discard_analysis=True)
    with engine.connect() as conn:
        assert analysis_row_count(conn, first.ci_run_id) == 0
        category = conn.execute(
            text("SELECT category FROM failure_cluster WHERE cluster_key = :k"), {"k": key}
        ).scalar_one()
    assert category is None


def test_cluster_category_from_accepted_analysis_in_db(engine, two_runs):
    key = sr.llm_target_key(two_runs)
    load_rows(
        engine,
        sr.rows_for(two_runs, analyses=[sr.record(key, output=sr.accepted_output("FLAKY"))]),
    )
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT category, decided_by FROM failure_cluster ORDER BY decided_by")
        ).all()
    assert sorted(map(tuple, rows)) == [("ENVIRONMENT", "RULE"), ("FLAKY", "LLM")]


# ------------------------------------------------------------------ CLI
def test_db_rebuild_cli_twice(scratch, engine, tmp_path, monkeypatch, capsys):
    url, _ = scratch
    backup = tmp_path / "backup"
    rf.make_backup(backup, rf.failing_spec(env_failure=True))
    monkeypatch.setenv(DATABASE_URL_ENV, url.render_as_string(hide_password=False))
    monkeypatch.chdir(sr.ROOT)
    for name in ("QA_GITHUB_TOKEN", "QA_BEMYAGENT_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    assert main(["db", "rebuild", "--backup", str(backup)]) == 0
    first = counts(engine)
    assert main(["db", "rebuild", "--backup", str(backup)]) == 0
    assert counts(engine) == first and first["ci_run"] == 1
    out = capsys.readouterr()
    assert "rebuild: 1 loaded, 0 failed" in out.out and out.err == ""
    assert url.password not in out.out + out.err

    log = tmp_path / "analysis.jsonl"
    key = sr.llm_target_key(sr.store_with(tmp_path / "s", rf.failing_spec(env_failure=True)))
    log.write_text(sr.record(key).to_json() + "\n", encoding="utf-8")
    assert main(["db", "rebuild", "--backup", str(backup), "--analysis-log", str(log)]) == 0
    assert counts(engine)["analysis"] == 1
    # without the log the stored analysis would be lost: that run fails, exit 1
    assert main(["db", "rebuild", "--backup", str(backup)]) == 1
    assert "analysis rows would be lost" in capsys.readouterr().err
    assert counts(engine)["analysis"] == 1
