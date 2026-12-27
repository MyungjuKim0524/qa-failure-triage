"""Load repository: rule-path results of one run -> PostgreSQL, one transaction per run (T-302).

Requirements: REQ-010, AC-002 and AC-028 (a second load adds no row), AC-024 (no LLM result
reaches ``run_verdict`` or ``check_result``), PRIV-005 (a run is the unit of load and purge).

Two steps, so the row content is testable without a database:

1. :func:`build_run_rows` (pure apart from reading the RawStore): the collection index, the
   Judge result, the Classifier result and, optionally, ``analysis.jsonl`` records become a
   :class:`RunRows`. Every reference is by natural key (artifact name, test key, cluster key);
   no database id exists yet. :func:`validate_rows` checks the rules below.
2. :func:`load_rows` writes one run in one transaction (``engine.begin()``). Any error rolls
   the whole run back, so a failed load leaves the run as it was before (nothing for a new run).

Idempotent load, method (A') of the T-301 handoff (REV-028, Main 2026-12-26), no migration:

- Parent rows are upserted on their existing UNIQUE constraints with
  ``ON CONFLICT ... DO UPDATE ... RETURNING id``: ``repository (owner, name)``,
  ``ci_run (repository_id, gh_run_id, attempt)``, ``test_case (repository_id, test_key)``,
  ``raw_artifact (ci_run_id, name)``. Their ids are stable across loads (``ci_run.id`` stays
  the same, so later API links hold). ``ci_run.collected_at`` keeps the first load's value.
- The run's child rows (``ci_job``, ``test_result``, ``check_result``, ``failure_cluster`` and,
  by cascade, ``analysis``) are deleted and inserted again in the same transaction. A
  ``raw_artifact`` row the new load no longer lists is deleted. ``run_verdict`` is a PK upsert.

Rules kept here (T-301 handoffs 1 to 3)
- ``run_verdict`` and ``check_result`` rows come only from :class:`~qa_agent.rules.judge.
  JudgeResult` (AC-024). Analysis records are read after the Judge rows are built and are
  never an input to them; a test loads hostile analysis outputs and compares both tables.
- ``failure_cluster.category``: a rule category stays as the rule decided it (``RULE``). For a
  cluster no rule decided, the accepted analysis is the only candidate: when the cluster's
  last analysis attempt is ``ACCEPTED`` its validated category is stored (``LLM``); in every
  other case (last attempt not accepted, or no analysis at all) it is ``TO_INVESTIGATE``
  (``NONE``), as the report shows it (REV-035 SF-3). Whether it was analysed is told by the
  analysis rows. NULL is never written by the loader.
- ``test_result.message_excerpt_sanitized`` holds only Sanitizer output: the failure text is
  masked first, then cut to :data:`MAX_EXCERPT_CHARS`, and dropped (NULL) if the Sanitizer's
  residual check still finds anything. Raw messages are never stored.
- N-3 (REV-028): a ``test_result`` and its ``raw_artifact`` belong to the same run. Checked on
  the rows (the artifact is one of this run's) and in the database before commit.
- RN-3 (REV-030): NOT NULL JSONB ``run_verdict.reasons`` and ``analysis.output_mask_counts``
  would store a Python ``None`` as JSON ``null``; ``None`` is refused for both.
- Analysis cannot be rebuilt from the raw evidence: reloading a run deletes its analysis
  rows by cascade. The load of a run is refused when any ``analysis_id`` stored for that run
  is missing from the new load (no analysis source, an empty log, a log of other runs only),
  unless ``discard_analysis`` is set (REV-035 SF-1).
- ``analysis.jsonl`` fields are type-checked line by line (:func:`read_analysis_log`); a bad
  field fails the file with its line number and field name, never its value (REV-035 SF-2).

Messages of :class:`LoadError` name tables, columns, keys and counts, never evidence text.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy import Connection, Engine, delete, func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from qa_agent.collect.collector import CollectionIndex, run_prefix
from qa_agent.collect.raw_store import RawStore, sha256_file
from qa_agent.domain.models import AnalysisOutcome, Category, TestStatus, TriageOutput
from qa_agent.evidence.run_loader import jobs_of
from qa_agent.guardrails.sanitizer import Sanitizer
from qa_agent.llm.analysis import AnalysisRecord
from qa_agent.parsers.junit_common import JUnitResult, ParsedCase, parse_junit_bytes
from qa_agent.rules.classify import Classification, DecidedBy
from qa_agent.rules.judge import JudgeResult
from qa_agent.rules.normalize import failure_text, message_hash
from qa_agent.rules.policy import Policy
from qa_agent.store.tables import (
    Analysis,
    CheckResultRow,
    CiJob,
    CiRun,
    FailureClusterRow,
    RawArtifact,
    Repository,
    RunVerdictRow,
    TestCase,
    TestResult,
)

MAX_EXCERPT_CHARS = 500
_STEP_FAILED = "failure"
_BATCH = 1000
LLM = "LLM"

TABLES_IN_LOAD_ORDER = (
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


class LoadError(Exception):
    """A run cannot be loaded. Nothing of it was written (the transaction rolled back)."""


# ------------------------------------------------------------------------------- row models
@dataclass(frozen=True)
class RunRow:
    gh_run_id: int
    attempt: int
    head_sha: str
    head_branch: str | None
    event: str
    pr_number: int | None
    conclusion: str | None
    started_at: datetime | None
    completed_at: datetime | None
    collected_at: datetime


@dataclass(frozen=True)
class JobRow:
    name: str
    conclusion: str | None
    failed_step: str | None
    log_ref: str | None


@dataclass(frozen=True)
class ArtifactRow:
    """One raw file (``<artifact>/<member>``), or one artifact that expired (its name)."""

    name: str
    path: str | None
    sha256: str | None
    size: int | None
    status: str


@dataclass(frozen=True)
class TestCaseRow:
    __test__ = False  # not a pytest test class

    test_key: str
    tool: str


@dataclass(frozen=True)
class TestResultRow:
    __test__ = False  # not a pytest test class

    artifact_name: str  # ArtifactRow.name of this run (N-3)
    test_key: str
    status: str
    duration_ms: int | None
    message_hash: str | None
    message_excerpt_sanitized: str | None


@dataclass(frozen=True)
class CheckRow:
    check_id: str
    required: bool
    status: str
    counts: dict[str, int] | None
    reason: str | None


@dataclass(frozen=True)
class VerdictRow:
    verdict: str
    reasons: list[str]
    policy_version: str
    rule_version: str


@dataclass(frozen=True)
class ClusterRow:
    cluster_key: str
    category: str | None
    decided_by: str


@dataclass(frozen=True)
class AnalysisRow:
    cluster_key: str  # resolved to failure_cluster_id at load time
    analysis_id: str
    attempt: int
    provider: str
    release_version: str
    prompt_version: str
    input_hash: str | None
    pack_size: int | None
    masked_count: int
    http_status: int | None
    latency_ms: int | None
    outcome: str
    reason: str | None
    output: dict[str, Any] | None
    output_masked: bool
    output_mask_counts: dict[str, int]
    created_at: datetime


@dataclass(frozen=True)
class RunRows:
    """Everything one load writes for one run. ``analyses is None``: no analysis source."""

    owner: str
    name: str
    run: RunRow
    jobs: tuple[JobRow, ...]
    artifacts: tuple[ArtifactRow, ...]
    test_cases: tuple[TestCaseRow, ...]
    test_results: tuple[TestResultRow, ...]
    checks: tuple[CheckRow, ...]
    verdict: VerdictRow
    clusters: tuple[ClusterRow, ...]
    analyses: tuple[AnalysisRow, ...] | None = None
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class LoadResult:
    ci_run_id: int
    gh_run_id: int
    rows: Mapping[str, int]  # rows this load wrote, per table
    notes: tuple[str, ...] = field(default_factory=tuple)


# ------------------------------------------------------------------------- analysis records
_RECORD_FIELDS = frozenset(AnalysisRecord.__dataclass_fields__)
_ANALYSIS_ID = re.compile(r"[0-9a-f]{32,64}")


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_time(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


# Field -> type check of an ``analysis.jsonl`` record (REV-035 SF-2). ``bool`` is not an int.
_FIELD_CHECKS: dict[str, Callable[[object], bool]] = {
    "analysis_id": lambda v: isinstance(v, str) and _ANALYSIS_ID.fullmatch(v) is not None,
    "provider": lambda v: isinstance(v, str),
    "release_version": lambda v: isinstance(v, str),
    "prompt_version": lambda v: isinstance(v, str),
    "created_at": _is_time,
    "attempt": _is_int,
    "masked_count": _is_int,
    "run_id": lambda v: v is None or isinstance(v, str),
    "cluster_ref": lambda v: v is None or isinstance(v, str),
    "reason": lambda v: v is None or isinstance(v, str),
    "input_hash": lambda v: v is None or isinstance(v, str),
    "pack_size": lambda v: v is None or _is_int(v),
    "http_status": lambda v: v is None or _is_int(v),
    "latency_ms": lambda v: v is None or _is_int(v),
    "output_masked": lambda v: isinstance(v, bool),
    "output": lambda v: v is None or isinstance(v, dict),
    "output_mask_counts": lambda v: (
        isinstance(v, dict) and all(isinstance(k, str) and _is_int(n) for k, n in v.items())
    ),
    "outcome": lambda v: isinstance(v, str) and v in {o.value for o in AnalysisOutcome},
}


def read_analysis_log(path: Path) -> list[AnalysisRecord]:
    """Records of an ``analysis.jsonl`` file. A malformed line fails the whole file; the
    message gives the line number and the field name only, never a value (the line may hold
    evidence-derived text)."""
    records: list[AnalysisRecord] = []
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            if not line.strip():
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                raise LoadError(f"analysis log line {lineno}: not JSON") from None
            if not isinstance(data, dict) or set(data) != _RECORD_FIELDS:
                raise LoadError(f"analysis log line {lineno}: not an analysis record")
            for name in sorted(_RECORD_FIELDS):
                if not _FIELD_CHECKS[name](data[name]):
                    raise LoadError(f"analysis log line {lineno}: invalid field {name}")
            data["outcome"] = AnalysisOutcome(data["outcome"])
            records.append(AnalysisRecord(**data))
    return records


# ------------------------------------------------------------------------------ row building
def _timestamp(value: str | None, what: str) -> datetime | None:
    if value is None:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise LoadError(f"{what}: not an ISO 8601 time") from None
    if parsed.tzinfo is None:
        raise LoadError(f"{what}: time without a time zone")
    return parsed


def _repo(index: CollectionIndex) -> tuple[str, str]:
    owner, _, name = (index.repo or "").partition("/")
    if not owner or not name or "/" in name:
        raise LoadError(f"run {index.run_id}: the index names no owner/name repository")
    return owner, name


def _run_row(index: CollectionIndex, collected_at: datetime) -> RunRow:
    if not index.attempts:
        raise LoadError(f"run {index.run_id}: the index lists no attempt")
    if collected_at.tzinfo is None:
        raise LoadError("collected_at needs a time zone")
    latest = max(index.attempts, key=lambda a: a.attempt)
    if latest.event is None:
        raise LoadError(f"run {index.run_id}: the index has no event")
    ends = [
        t
        for j in latest.jobs
        if (t := _timestamp(j.completed_at, f"run {index.run_id} job completed_at")) is not None
    ]
    started = latest.run_started_at or latest.created_at
    return RunRow(
        gh_run_id=index.run_id,
        attempt=latest.attempt,
        head_sha=latest.head_sha,
        head_branch=latest.head_branch,
        event=latest.event,
        pr_number=None,  # not in the collection index
        conclusion=latest.conclusion,
        started_at=_timestamp(started, f"run {index.run_id} started_at"),
        completed_at=max(ends) if ends else None,
        collected_at=collected_at,
    )


def _log_ref(store: RawStore, run_id: int, attempt: int) -> str | None:
    prefix = run_prefix(run_id)
    combined = f"{prefix}/log-attempt{attempt}.txt"  # frozen backup
    if store.exists(combined):
        return combined
    per_step = f"{prefix}/logs/attempt-{attempt}/"  # collected from GitHub
    return per_step if store.list_prefix(per_step) else None


def _job_rows(store: RawStore, index: CollectionIndex) -> tuple[JobRow, ...]:
    """The final state of each job (the Judge's view, ``run_loader.jobs_of``)."""
    rows = []
    for name, job in sorted(jobs_of(index).items()):
        failed = next(
            (
                s.name
                for s in sorted(job.steps, key=lambda s: s.number)
                if s.conclusion == _STEP_FAILED
            ),
            None,
        )
        rows.append(
            JobRow(name, job.conclusion, failed, _log_ref(store, index.run_id, job.attempt))
        )
    return tuple(rows)


def _canonical_attempts(base: str, names: Iterable[str]) -> list[str]:
    """Artifact names ``<base>-<n>`` with a canonical ``n`` (same rule as the Judge)."""
    found = []
    for name in names:
        digits = name[len(base) + 1 :] if name.startswith(base + "-") else ""
        if digits.isascii() and digits.isdigit() and str(int(digits)) == digits:
            found.append(name)
    return sorted(found)


def sanitized_excerpt(sanitizer: Sanitizer, text: str | None) -> str | None:
    """Sanitizer output only: mask, cut, and drop it when the residual check finds anything."""
    if not text:
        return None
    masked, _ = sanitizer.sanitize_text(text)
    excerpt = masked[:MAX_EXCERPT_CHARS]
    return None if sanitizer.detect(excerpt) else excerpt


def _case_rows(
    sanitizer: Sanitizer, artifact_name: str, cases: Sequence[ParsedCase]
) -> list[TestResultRow]:
    rows = []
    for case in cases:
        result = case.result
        bad = result.status in (TestStatus.FAILED, TestStatus.ERROR)
        text = failure_text(case.failure_type, case.failure_message, case.failure_text)
        rows.append(
            TestResultRow(
                artifact_name=artifact_name,
                test_key=result.test_key,
                status=result.status.value,
                duration_ms=result.duration_ms,
                message_hash=message_hash(text) if bad else None,
                message_excerpt_sanitized=sanitized_excerpt(sanitizer, text) if bad else None,
            )
        )
    return rows


def _evidence_rows(
    store: RawStore, index: CollectionIndex, policy: Policy, sanitizer: Sanitizer
) -> tuple[list[ArtifactRow], list[TestCaseRow], list[TestResultRow]]:
    """Every stored artifact file (sha256 checked against the manifest), and the cases of
    every policy JUnit file in every attempt's artifact (retries give several results)."""
    prefix = run_prefix(index.run_id)
    recorded = store.entries()
    files: dict[str, ArtifactRow] = {}
    for artifact in index.artifacts:
        if artifact.status == "EXPIRED":
            files[artifact.name] = ArtifactRow(artifact.name, None, None, None, "EXPIRED")
            continue
        base = f"{prefix}/artifacts/{artifact.name}/"
        for rel in store.list_prefix(base):
            path = store.root / rel
            if not store.exists(rel) or sha256_file(path) != recorded[rel]:
                raise LoadError(f"run {index.run_id}: stored artifact file differs from manifest")
            name = f"{artifact.name}/{rel[len(base) :]}"
            files[name] = ArtifactRow(name, rel, recorded[rel], path.stat().st_size, "OK")

    tools: dict[str, str] = {}
    results: list[TestResultRow] = []
    seen: set[str] = set()
    for check in policy.checks:
        for artifact_name in _canonical_attempts(check.artifact, (a.name for a in index.artifacts)):
            name = f"{artifact_name}/{check.file}"
            row = files.get(name)
            if row is None or row.status != "OK" or name in seen:
                continue
            seen.add(name)
            assert row.path is not None
            parsed: JUnitResult = parse_junit_bytes(check.tool, store.read_bytes(row.path))
            if not parsed.ok:
                files[name] = ArtifactRow(row.name, row.path, row.sha256, row.size, "REJECTED")
                continue
            for case in parsed.cases:
                known = tools.setdefault(case.result.test_key, case.result.tool.value)
                if known != case.result.tool.value:
                    raise LoadError(f"run {index.run_id}: one test key under two tools")
            results += _case_rows(sanitizer, name, parsed.cases)
    cases = [TestCaseRow(k, t) for k, t in sorted(tools.items())]
    return sorted(files.values(), key=lambda a: a.name), cases, results


def _analysis_rows(
    records: Iterable[AnalysisRecord], gh_run_id: int
) -> tuple[list[AnalysisRow], int]:
    """Records of this run that name a cluster. Others are skipped (counted): records of
    another run, and ``qa-agent llm call`` records without a cluster (ARCHITECTURE)."""
    rows: dict[str, AnalysisRow] = {}
    skipped = 0
    for rec in records:
        if rec.run_id != str(gh_run_id) or not rec.cluster_ref:
            skipped += 1
            continue
        if rec.output_mask_counts is None:  # RN-3: would be JSON null in a NOT NULL column
            raise LoadError(f"analysis {rec.analysis_id}: output_mask_counts is None")
        outcome = AnalysisOutcome(rec.outcome)
        output = dict(rec.output) if rec.output is not None else None
        if outcome is AnalysisOutcome.ACCEPTED:
            try:
                TriageOutput.model_validate(output)
            except ValidationError:
                raise LoadError(f"analysis {rec.analysis_id}: ACCEPTED output is invalid") from None
        elif output is not None:
            raise LoadError(f"analysis {rec.analysis_id}: output without ACCEPTED")
        created = _timestamp(rec.created_at, f"analysis {rec.analysis_id} created_at")
        assert created is not None
        row = AnalysisRow(
            cluster_key=rec.cluster_ref,
            analysis_id=rec.analysis_id,
            attempt=rec.attempt,
            provider=rec.provider,
            release_version=rec.release_version,
            prompt_version=rec.prompt_version,
            input_hash=rec.input_hash,
            pack_size=rec.pack_size,
            masked_count=rec.masked_count,
            http_status=rec.http_status,
            latency_ms=rec.latency_ms,
            outcome=outcome.value,
            reason=rec.reason,
            output=output,
            output_masked=rec.output_masked,
            output_mask_counts=dict(rec.output_mask_counts),
            created_at=created,
        )
        known = rows.get(row.analysis_id)
        if known is not None and known != row:
            raise LoadError(f"analysis {row.analysis_id}: two different records")
        rows[row.analysis_id] = row
    return sorted(rows.values(), key=lambda r: (r.created_at, r.attempt, r.analysis_id)), skipped


def _cluster_rows(
    classification: Classification, analyses: Sequence[AnalysisRow] | None
) -> list[ClusterRow]:
    last: dict[str, AnalysisRow] = {}
    for row in analyses or ():  # sorted by (created_at, attempt): the last one wins
        last[row.cluster_key] = row
    rows = []
    for c in classification.clusters:
        if c.category is not None:  # a rule decided; analysis never overrides it
            rows.append(ClusterRow(c.cluster_key, c.category.value, c.decided_by.value))
            continue
        final = last.get(c.cluster_key)
        if final is not None and final.outcome == AnalysisOutcome.ACCEPTED.value:
            category = TriageOutput.model_validate(final.output).category.value
            rows.append(ClusterRow(c.cluster_key, category, LLM))
        else:
            rows.append(
                ClusterRow(c.cluster_key, Category.TO_INVESTIGATE.value, DecidedBy.NONE.value)
            )
    return rows


def build_run_rows(
    *,
    store: RawStore,
    index: CollectionIndex,
    policy: Policy,
    judged: JudgeResult,
    classification: Classification,
    sanitizer: Sanitizer,
    collected_at: datetime,
    analyses: Iterable[AnalysisRecord] | None = None,
) -> RunRows:
    """Rows of one run. ``run_verdict`` and ``check_result`` come from ``judged`` only."""
    if not isinstance(judged, JudgeResult):
        raise LoadError("run_verdict and check_result rows come from a JudgeResult only")
    owner, name = _repo(index)
    run = _run_row(index, collected_at)
    # Judge rows first: nothing below (analysis included) is an input to them (AC-024).
    checks = tuple(
        CheckRow(
            c.check_id,
            c.required,
            c.status.value,
            c.counts.model_dump() if c.counts is not None else None,
            c.reason,
        )
        for c in judged.checks
    )
    v = judged.verdict
    verdict = VerdictRow(v.verdict.value, list(v.reasons), v.policy_version, v.rule_version)
    artifacts, cases, results = _evidence_rows(store, index, policy, sanitizer)
    notes: list[str] = []
    analysis_rows: tuple[AnalysisRow, ...] | None = None
    if analyses is not None:
        found, skipped = _analysis_rows(analyses, index.run_id)
        targets = {c.cluster_key for c in classification.llm_targets}
        linked = [r for r in found if r.cluster_key in targets]
        if len(linked) != len(found):
            notes.append(f"analysis_not_linked:{len(found) - len(linked)}")
        if skipped:
            notes.append(f"analysis_other_run_or_no_cluster:{skipped}")
        analysis_rows = tuple(linked)
    rows = RunRows(
        owner=owner,
        name=name,
        run=run,
        jobs=_job_rows(store, index),
        artifacts=tuple(artifacts),
        test_cases=tuple(cases),
        test_results=tuple(results),
        checks=checks,
        verdict=verdict,
        clusters=tuple(_cluster_rows(classification, analysis_rows)),
        analyses=analysis_rows,
        notes=tuple(notes),
    )
    validate_rows(rows)
    return rows


def validate_rows(rows: RunRows) -> None:
    """Reference and None rules on built rows (also checked again by :func:`load_rows`)."""
    gh = rows.run.gh_run_id
    if rows.verdict.reasons is None:  # RN-3
        raise LoadError(f"run {gh}: run_verdict.reasons is None")
    for a in rows.analyses or ():
        if a.output_mask_counts is None:  # RN-3
            raise LoadError(f"analysis {a.analysis_id}: output_mask_counts is None")
    names = [a.name for a in rows.artifacts]
    if len(names) != len(set(names)):
        raise LoadError(f"run {gh}: duplicate raw_artifact name")
    usable = {a.name for a in rows.artifacts if a.status != "EXPIRED"}
    keys = {t.test_key for t in rows.test_cases}
    for r in rows.test_results:
        if r.artifact_name not in usable:  # N-3: the artifact is one of this run's files
            raise LoadError(f"run {gh}: test_result names a raw_artifact outside the run")
        if r.test_key not in keys:
            raise LoadError(f"run {gh}: test_result names an unknown test_case")
    clusters = [c.cluster_key for c in rows.clusters]
    if len(clusters) != len(set(clusters)):
        raise LoadError(f"run {gh}: duplicate cluster_key")
    for a in rows.analyses or ():
        if a.cluster_key not in clusters:
            raise LoadError(f"analysis {a.analysis_id}: cluster not in the run")


# ------------------------------------------------------------------------------- DB writing
def _chunks(items: Sequence[dict[str, Any]]) -> Iterable[Sequence[dict[str, Any]]]:
    for i in range(0, len(items), _BATCH):
        yield items[i : i + _BATCH]


def _row(obj: object, *names: str) -> dict[str, Any]:
    return {n: getattr(obj, n) for n in names}


def analysis_row_count(conn: Connection, ci_run_id: int) -> int:
    a, fc = Analysis.__table__, FailureClusterRow.__table__
    stmt = (
        select(func.count())
        .select_from(a.join(fc, a.c.failure_cluster_id == fc.c.id))
        .where(fc.c.ci_run_id == ci_run_id)
    )
    return int(conn.execute(stmt).scalar_one())


def stored_analysis_ids(conn: Connection, ci_run_id: int) -> set[str]:
    a, fc = Analysis.__table__, FailureClusterRow.__table__
    stmt = (
        select(a.c.analysis_id)
        .select_from(a.join(fc, a.c.failure_cluster_id == fc.c.id))
        .where(fc.c.ci_run_id == ci_run_id)
    )
    return set(conn.execute(stmt).scalars())


def _upsert_repository(conn: Connection, rows: RunRows) -> int:
    t = Repository.__table__
    stmt = pg_insert(t).values(owner=rows.owner, name=rows.name)
    stmt = stmt.on_conflict_do_update(
        index_elements=["owner", "name"], set_={"owner": stmt.excluded.owner}
    )
    return int(conn.execute(stmt.returning(t.c.id)).scalar_one())


def _upsert_run(conn: Connection, repository_id: int, run: RunRow) -> int:
    t = CiRun.__table__
    values = _row(run, *RunRow.__dataclass_fields__)
    stmt = pg_insert(t).values(repository_id=repository_id, **values)
    keys = ["repository_id", "gh_run_id", "attempt"]
    update = {c: stmt.excluded[c] for c in values if c not in keys and c != "collected_at"}
    stmt = stmt.on_conflict_do_update(index_elements=keys, set_=update)
    return int(conn.execute(stmt.returning(t.c.id)).scalar_one())


def _upsert_artifacts(conn: Connection, ci_run_id: int, rows: RunRows) -> dict[str, int]:
    t = RawArtifact.__table__
    ids: dict[str, int] = {}
    values = [
        {"ci_run_id": ci_run_id, **_row(a, "name", "path", "sha256", "size", "status")}
        for a in rows.artifacts
    ]
    for chunk in _chunks(values):
        stmt = pg_insert(t).values(list(chunk))
        stmt = stmt.on_conflict_do_update(
            index_elements=["ci_run_id", "name"],
            set_={c: stmt.excluded[c] for c in ("path", "sha256", "size", "status")},
        )
        for row_id, name, run_id in conn.execute(stmt.returning(t.c.id, t.c.name, t.c.ci_run_id)):
            # Unreachable defence (REV-035 N-4): ci_run_id is part of the conflict key, so a
            # returned row is always this run's. Kept so N-3 holds even if the key changes.
            if run_id != ci_run_id:  # N-3
                raise LoadError("raw_artifact upsert returned a row of another run")
            ids[name] = int(row_id)
    stale = delete(t).where(t.c.ci_run_id == ci_run_id, t.c.name.not_in(list(ids)))
    conn.execute(stale)
    return ids


def _upsert_test_cases(conn: Connection, repository_id: int, rows: RunRows) -> dict[str, int]:
    t = TestCase.__table__
    ids: dict[str, int] = {}
    want = {c.test_key: c.tool for c in rows.test_cases}
    values = [{"repository_id": repository_id, "test_key": k, "tool": v} for k, v in want.items()]
    for chunk in _chunks(values):
        stmt = pg_insert(t).values(list(chunk))
        # No-op update so RETURNING gives existing rows too; the tool is never changed.
        stmt = stmt.on_conflict_do_update(
            index_elements=["repository_id", "test_key"], set_={"test_key": stmt.excluded.test_key}
        )
        for row_id, key, tool in conn.execute(stmt.returning(t.c.id, t.c.test_key, t.c.tool)):
            if tool != want[key]:
                raise LoadError("test_case already stored under another tool")
            ids[key] = int(row_id)
    return ids


def _check_same_run(conn: Connection, ci_run_id: int) -> None:
    """N-3 in the database: no test_result of the run points at another run's raw_artifact."""
    tr, ra = TestResult.__table__, RawArtifact.__table__
    stmt = (
        select(func.count())
        .select_from(tr.join(ra, tr.c.raw_artifact_id == ra.c.id))
        .where(tr.c.ci_run_id == ci_run_id, ra.c.ci_run_id != ci_run_id)
    )
    if conn.execute(stmt).scalar_one():
        raise LoadError("test_result points at a raw_artifact of another run")


def _write(conn: Connection, rows: RunRows, *, discard_analysis: bool) -> LoadResult:
    repository_id = _upsert_repository(conn, rows)
    ci_run_id = _upsert_run(conn, repository_id, rows.run)
    if not discard_analysis:  # REV-035 SF-1: per run, by analysis_id
        kept = {a.analysis_id for a in rows.analyses or ()}
        lost = stored_analysis_ids(conn, ci_run_id) - kept
        if lost:
            raise LoadError(
                f"run {rows.run.gh_run_id}: {len(lost)} stored analysis rows would be lost; "
                "give the analysis log of this run or discard them explicitly"
            )
    for table in (TestResult, CiJob, CheckResultRow, FailureClusterRow):  # cascade: analysis
        t = table.__table__
        conn.execute(delete(t).where(t.c.ci_run_id == ci_run_id))

    artifact_ids = _upsert_artifacts(conn, ci_run_id, rows)
    case_ids = _upsert_test_cases(conn, repository_id, rows)
    counts: dict[str, int] = {"repository": 1, "ci_run": 1, "raw_artifact": len(artifact_ids)}
    counts["test_case"] = len(case_ids)

    def insert_all(table: Any, values: list[dict[str, Any]], name: str) -> None:
        if values:
            conn.execute(insert(table.__table__), values)
        counts[name] = len(values)

    insert_all(
        CiJob,
        [{"ci_run_id": ci_run_id, **_row(j, *JobRow.__dataclass_fields__)} for j in rows.jobs],
        "ci_job",
    )
    insert_all(
        TestResult,
        [
            {
                "ci_run_id": ci_run_id,
                "test_case_id": case_ids[r.test_key],
                "raw_artifact_id": artifact_ids[r.artifact_name],
                **_row(r, "status", "duration_ms", "message_hash", "message_excerpt_sanitized"),
            }
            for r in rows.test_results
        ],
        "test_result",
    )
    _check_same_run(conn, ci_run_id)
    insert_all(
        CheckResultRow,
        [{"ci_run_id": ci_run_id, **_row(c, *CheckRow.__dataclass_fields__)} for c in rows.checks],
        "check_result",
    )

    vt = RunVerdictRow.__table__
    verdict = _row(rows.verdict, *VerdictRow.__dataclass_fields__)
    stmt = pg_insert(vt).values(ci_run_id=ci_run_id, **verdict)
    conn.execute(
        stmt.on_conflict_do_update(
            index_elements=["ci_run_id"], set_={c: stmt.excluded[c] for c in verdict}
        )
    )
    counts["run_verdict"] = 1

    ct = FailureClusterRow.__table__
    cluster_ids: dict[str, int] = {}
    for c in rows.clusters:
        values = {"ci_run_id": ci_run_id, **_row(c, *ClusterRow.__dataclass_fields__)}
        cluster_ids[c.cluster_key] = int(
            conn.execute(insert(ct).values(**values).returning(ct.c.id)).scalar_one()
        )
    counts["failure_cluster"] = len(cluster_ids)
    analysis_values = []
    for a in rows.analyses or ():
        values = _row(a, *AnalysisRow.__dataclass_fields__)
        values["failure_cluster_id"] = cluster_ids[values.pop("cluster_key")]
        analysis_values.append(values)
    insert_all(Analysis, analysis_values, "analysis")
    return LoadResult(ci_run_id, rows.run.gh_run_id, counts, rows.notes)


def load_rows(engine: Engine, rows: RunRows, *, discard_analysis: bool = False) -> LoadResult:
    """Write one run in one transaction; any error rolls the whole run back."""
    validate_rows(rows)
    with engine.begin() as conn:
        return _write(conn, rows, discard_analysis=discard_analysis)
