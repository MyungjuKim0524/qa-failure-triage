"""T-301: SQLAlchemy models against the ARCHITECTURE data model table (no database).

The ARCHITECTURE "data model (Phase 3)" block is parsed and compared with the models:
same tables, every documented column present, documented UNIQUE constraints present,
JSONB/PK/value-set annotations honoured. Columns beyond the table are allowed only where
listed in ``EXTRA_COLUMNS`` (reported in the T-301 handoff for Main to document).
"""

from __future__ import annotations

import dataclasses
import importlib.util
import io
import re
from pathlib import Path
from types import ModuleType

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.schema import CreateIndex, CreateTable

from qa_agent.domain.models import (
    AnalysisOutcome,
    Category,
    CheckStatus,
    TestStatus,
    Tool,
    Verdict,
)
from qa_agent.llm.analysis import AnalysisRecord
from qa_agent.store import tables
from qa_agent.store.db import DEFAULT_DATABASE_URL

ROOT = Path(__file__).resolve().parents[3]
ARCHITECTURE = ROOT / "docs" / "engineering" / "ARCHITECTURE.md"
MIGRATION = ROOT / "alembic" / "versions" / "0001_initial_schema.py"

# Columns the models add beyond the ARCHITECTURE table (T-110 handoff + idempotent load).
EXTRA_COLUMNS: dict[str, set[str]] = {
    "analysis": {"analysis_id", "attempt", "reason", "output_masked", "output_mask_counts"},
}
# UNIQUE constraints the models add beyond the table.
EXTRA_UNIQUES: dict[str, set[tuple[str, ...]]] = {"analysis": {("analysis_id",)}}


# ------------------------------------------------------------------ doc parsing
def _data_model_block() -> str:
    text = ARCHITECTURE.read_text(encoding="utf-8")
    m = re.search(r"## 데이터 모델 \(Phase 3, 요약\)\s*```text\n(.*?)```", text, re.S)
    assert m, "ARCHITECTURE data model block not found"
    return m.group(1)


def _split_top(body: str) -> list[str]:
    items, depth, cur = [], 0, []
    for ch in body:
        if ch == "," and depth == 0:
            items.append("".join(cur).strip())
            cur = []
            continue
        depth += ch == "("
        depth -= ch == ")"
        cur.append(ch)
    items.append("".join(cur).strip())
    return [i for i in items if i]


def _doc_tables() -> dict[str, dict]:
    block = _data_model_block()
    out: dict[str, dict] = {}
    for m in re.finditer(r"^(\w+)\s+\(", block, re.M):
        name, start, depth = m.group(1), m.end(), 1
        i = start
        while depth:
            depth += {"(": 1, ")": -1}.get(block[i], 0)
            i += 1
        cols: dict[str, dict] = {}
        uniques: set[tuple[str, ...]] = set()
        for item in _split_top(block[start : i - 1]):
            u = re.fullmatch(r"UNIQUE\((.*)\)", item)
            if u:
                uniques.add(tuple(c.strip() for c in u.group(1).split(",")))
                continue
            cm = re.fullmatch(r"(\w+)(?:\[([A-Z_|]+)\])?\s*(.*)", item)
            assert cm, f"unparsed column {item!r} in {name}"
            flags = cm.group(3).split()
            cols[cm.group(1)] = {
                "values": tuple(cm.group(2).split("|")) if cm.group(2) else None,
                "jsonb": "JSONB" in flags,
                "pk": "PK" in flags,
            }
        out[name] = {"columns": cols, "uniques": uniques}
    return out


DOC = _doc_tables()
MODEL = tables.metadata.tables


def _uniques(table) -> set[tuple[str, ...]]:
    return {
        tuple(c.name for c in con.columns)
        for con in table.constraints
        if isinstance(con, UniqueConstraint)
    }


def _checks(table) -> dict[str, str]:
    return {
        str(con.name): str(con.sqltext)
        for con in table.constraints
        if isinstance(con, CheckConstraint)
    }


# ------------------------------------------------------------------ doc ↔ model
def test_doc_block_parsed():
    assert len(DOC) == 10
    assert DOC["ci_run"]["uniques"] == {("repository_id", "gh_run_id", "attempt")}
    assert DOC["raw_artifact"]["columns"]["status"]["values"] == ("OK", "EXPIRED", "REJECTED")


def test_same_tables():
    assert set(MODEL) == set(DOC)


@pytest.mark.parametrize("name", sorted(DOC))
def test_documented_columns_present(name):
    model_cols = set(MODEL[name].columns.keys())
    doc_cols = set(DOC[name]["columns"])
    assert doc_cols <= model_cols, f"missing in model: {doc_cols - model_cols}"
    assert model_cols - doc_cols <= EXTRA_COLUMNS.get(name, set()), (
        f"undocumented extra columns: {model_cols - doc_cols}"
    )


@pytest.mark.parametrize("name", sorted(DOC))
def test_documented_uniques_exact(name):
    model_u = _uniques(MODEL[name])
    doc_u = DOC[name]["uniques"]
    assert doc_u <= model_u
    assert model_u - doc_u <= EXTRA_UNIQUES.get(name, set())


@pytest.mark.parametrize("name", sorted(DOC))
def test_jsonb_pk_and_value_sets(name):
    table = MODEL[name]
    checks = " ".join(_checks(table).values())
    for col, spec in DOC[name]["columns"].items():
        column = table.columns[col]
        if spec["jsonb"]:
            assert isinstance(column.type, JSONB), f"{name}.{col} should be JSONB"
        if spec["pk"]:
            assert [c.name for c in table.primary_key.columns] == [col]
        if spec["values"]:
            # Exactly the documented set (REV-028 N-2): a value dropped from the doc fails too.
            in_lists = re.findall(rf"\b{col} IN \(([^)]*)\)", checks)
            assert len(in_lists) == 1, f"{name}.{col}: expected one value-set CHECK"
            check_values = set(re.findall(r"'([^']*)'", in_lists[0]))
            assert check_values == set(spec["values"]), f"{name}.{col} CHECK != doc"
    if not any(spec["pk"] for spec in DOC[name]["columns"].values()):
        assert [c.name for c in table.primary_key.columns] == ["id"]


def test_nullable_jsonb_columns_store_none_as_sql_null():
    """REV-028 SF-1: Python ``None`` must be SQL NULL, not JSON ``null`` (which
    ``IS NOT NULL``), or non-ACCEPTED analysis rows break ``output_iff_accepted``."""
    nullable_jsonb = [
        f"{table.name}.{col.name}"
        for table in MODEL.values()
        for col in table.columns
        if isinstance(col.type, JSONB) and col.nullable
    ]
    assert sorted(nullable_jsonb) == ["analysis.output", "check_result.counts"]
    for name in nullable_jsonb:
        table, col = name.split(".")
        assert MODEL[table].columns[col].type.none_as_null is True, name


def test_value_sets_match_domain_enums():
    assert tables.TOOLS == tuple(t.value for t in Tool)
    assert tables.TEST_STATUSES == tuple(s.value for s in TestStatus)
    assert tables.CHECK_STATUSES == tuple(s.value for s in CheckStatus)
    assert tables.VERDICTS == tuple(v.value for v in Verdict)
    assert tables.CATEGORIES == tuple(c.value for c in Category)
    assert tables.ANALYSIS_OUTCOMES == tuple(o.value for o in AnalysisOutcome)


def test_analysis_covers_analysis_record():
    """``analysis`` follows ``analysis.jsonl`` (T-110 handoff); run_id/cluster_ref are
    resolved to failure_cluster_id by the loader."""
    record_fields = {f.name for f in dataclasses.fields(AnalysisRecord)}
    cols = set(MODEL["analysis"].columns.keys())
    assert record_fields - {"run_id", "cluster_ref"} <= cols
    assert {"output_masked", "output_mask_counts", "attempt", "reason"} <= cols
    assert isinstance(MODEL["analysis"].columns["output_mask_counts"].type, JSONB)


def test_analysis_cannot_hold_verdicts_or_check_statuses():
    """AC-024: analysis has no verdict/check columns and no link to run_verdict."""
    analysis = MODEL["analysis"]
    assert not {"verdict", "status", "check_id", "reasons"} & set(analysis.columns.keys())
    assert {fk.column.table.name for fk in analysis.foreign_keys} == {"failure_cluster"}


def test_only_sanitized_message_text_is_stored():
    """REQ-010 / data retention: no raw log or raw message column."""
    for table in MODEL.values():
        for col in table.columns.keys():
            assert "raw_log" not in col and col != "message"
            if "message" in col:
                assert col in {"message_hash", "message_excerpt_sanitized"}


# ------------------------------------------------------------------ migration
def _load_migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("t301_migration_0001", MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_migration_value_sets_equal_models():
    mig = _load_migration()
    for name in (
        "ARTIFACT_STATUSES",
        "DECIDED_BY",
        "TOOLS",
        "TEST_STATUSES",
        "CHECK_STATUSES",
        "VERDICTS",
        "CATEGORIES",
        "ANALYSIS_OUTCOMES",
    ):
        assert getattr(mig, name) == getattr(tables, name), name
    assert set(mig.TABLES) == set(MODEL)
    assert mig.revision == "0001" and mig.down_revision is None


def _offline_sql(*revisions: str) -> str:
    buf = io.StringIO()
    cfg = Config(str(ROOT / "alembic.ini"), output_buffer=buf)
    cfg.attributes["database_url"] = DEFAULT_DATABASE_URL
    cfg.attributes["configure_logger"] = False
    if revisions[0] == "up":
        command.upgrade(cfg, "head", sql=True)
    else:
        command.downgrade(cfg, "0001:base", sql=True)
    return buf.getvalue()


def test_migration_offline_sql_creates_and_drops_every_table():
    up = _offline_sql("up")
    for name in MODEL:
        assert f"CREATE TABLE {name} (" in up, name
    for table in MODEL.values():
        for con in table.constraints:
            if isinstance(con, UniqueConstraint | CheckConstraint):
                assert f"CONSTRAINT {con.name} " in up, con.name
        for index in table.indexes:
            assert f"CREATE INDEX {index.name} " in up, index.name
    down = _offline_sql("down")
    for name in MODEL:
        assert f"DROP TABLE {name};" in down, name


def _normalized(sql: str) -> str:
    return " ".join(sql.split()).rstrip(";").strip()


def _table_clauses(create_table_sql: str) -> set[str]:
    """Column and constraint clauses of one ``CREATE TABLE`` (top-level commas)."""
    body = create_table_sql[create_table_sql.index("(") + 1 : create_table_sql.rindex(")")]
    return {_normalized(clause) for clause in _split_top(body)}


def _offline_ddl() -> tuple[dict[str, set[str]], set[str], list[str]]:
    """Migration ``upgrade head --sql``: per-table clauses, CREATE INDEX statements, and
    the statements that are neither (must be only the transaction and alembic_version)."""
    lines = [ln for ln in _offline_sql("up").splitlines() if not ln.lstrip().startswith("--")]
    statements = [_normalized(s) for s in re.split(r";\s*\n", "\n".join(lines)) if s.strip()]
    created: dict[str, set[str]] = {}
    indexes: set[str] = set()
    other: list[str] = []
    for stmt in statements:
        m = re.match(r"CREATE TABLE (\w+) \(", stmt)
        if m and m.group(1) != "alembic_version":
            assert m.group(1) not in created, f"{m.group(1)} created twice"
            created[m.group(1)] = _table_clauses(stmt)
        elif stmt.startswith("CREATE INDEX "):
            indexes.add(stmt)
        else:
            other.append(stmt)
    return created, indexes, other


def test_migration_ddl_equals_model_ddl_without_database():
    """REV-028 SF-2: model and migration 0001 must emit the same PostgreSQL DDL, clause by
    clause: column types, NOT NULL, defaults, identity, PK/UNIQUE/FK (incl. ON DELETE) and
    CHECK bodies, plus the same CREATE INDEX set. No database: this runs in CI."""
    dialect = postgresql.dialect()
    created, mig_indexes, other = _offline_ddl()
    assert set(created) == set(MODEL)
    for stmt in other:
        assert stmt in {"BEGIN", "COMMIT"} or re.match(
            r"(CREATE TABLE|INSERT INTO) alembic_version\b", stmt
        ), f"unexpected migration statement: {stmt[:120]}"
    for name, table in MODEL.items():
        model = _table_clauses(str(CreateTable(table).compile(dialect=dialect)))
        mig = created[name]
        assert model == mig, (
            f"{name}: only in model {sorted(model - mig)}; only in migration {sorted(mig - model)}"
        )
    model_indexes = {
        _normalized(str(CreateIndex(index).compile(dialect=dialect)))
        for table in MODEL.values()
        for index in table.indexes
    }
    assert model_indexes == mig_indexes, model_indexes ^ mig_indexes


def test_alembic_ini_holds_no_url():
    ini = (ROOT / "alembic.ini").read_text(encoding="utf-8")
    assert not re.search(r"^\s*sqlalchemy\.url\s*=", ini, re.M)
    assert "postgresql" not in ini
