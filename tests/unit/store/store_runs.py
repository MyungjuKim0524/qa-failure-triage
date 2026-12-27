"""Synthetic runs for the T-302 load tests (no real data, no network, no environment reads).

Reuses the synthetic backup layout of the ``analyze`` tests (``tests/unit/report/
run_folders.py``) and imports it into a RawStore the way ``qa-agent db rebuild --backup``
does. Kept in a uniquely named module (not ``conftest``) so test modules can import it.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from qa_agent.collect.collector import read_index
from qa_agent.collect.importer import import_backup
from qa_agent.collect.raw_store import RawStore
from qa_agent.domain.models import AnalysisOutcome
from qa_agent.guardrails.sanitizer import Sanitizer
from qa_agent.llm.analysis import AnalysisRecord
from qa_agent.rules.policy import Policy, load_policy
from qa_agent.store.rebuild import rebuild_rows
from qa_agent.store.repository import RunRows

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests" / "unit" / "report"))
import run_folders as rf  # noqa: E402

POLICY_PATH = ROOT / "config" / "policy.academy.toml"
SANITIZER_PATH = ROOT / "config" / "sanitizer.toml"
COLLECTED_AT = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
CREATED_AT = "2026-01-02T00:00:00+00:00"


def policy() -> Policy:
    return load_policy(POLICY_PATH)


def sanitizer(environ: dict[str, str] | None = None) -> Sanitizer:
    """The configured Sanitizer with an explicit environment (default: none)."""
    return Sanitizer.from_config(SANITIZER_PATH, environ or {})


def store_with(tmp: Path, *specs: rf.RunSpec) -> RawStore:
    """A RawStore holding the given synthetic runs (each imported from its own backup)."""
    store = RawStore(tmp / "store")
    for n, spec in enumerate(specs):
        backup = tmp / f"backup-{n}"
        rf.make_backup(backup, spec)
        import_backup(backup, store)
    return store


def rows_for(
    store: RawStore,
    run_id: int = rf.RUN_ID,
    *,
    analyses: list[AnalysisRecord] | None = None,
    environ: dict[str, str] | None = None,
) -> RunRows:
    return rebuild_rows(
        store,
        run_id,
        policy=policy(),
        sanitizer=sanitizer(environ),
        collected_at=COLLECTED_AT,
        analyses=analyses,
    )


def llm_target_key(store: RawStore, run_id: int = rf.RUN_ID) -> str:
    """Cluster key of the run's (only) cluster no rule decided."""
    rows = rows_for(store, run_id)
    keys = [c.cluster_key for c in rows.clusters if c.decided_by == "NONE"]
    assert len(keys) == 1, keys
    return keys[0]


def accepted_output(category: str = "PRODUCT_DEFECT", hypothesis: str = "synthetic") -> dict:
    return {
        "category": category,
        "hypothesis": hypothesis,
        "evidence_refs": ["E1"],
        "suspected_files": [],
        "confidence": "LOW",
        "next_check": "synthetic next check",
        "insufficient_evidence": category == "TO_INVESTIGATE",
    }


def record(
    cluster_ref: str | None,
    *,
    outcome: AnalysisOutcome = AnalysisOutcome.ACCEPTED,
    output: dict | None = None,
    analysis_id: str = "a" * 32,
    attempt: int = 1,
    run_id: str | None = str(rf.RUN_ID),
    created_at: str = CREATED_AT,
    reason: str | None = None,
) -> AnalysisRecord:
    if outcome is AnalysisOutcome.ACCEPTED and output is None:
        output = accepted_output()
    return AnalysisRecord(
        analysis_id=analysis_id,
        run_id=run_id,
        cluster_ref=cluster_ref,
        attempt=attempt,
        provider="fake",
        release_version="fake-test",
        prompt_version="triage-v1",
        input_hash="0" * 64,
        pack_size=100,
        masked_count=0,
        http_status=200,
        latency_ms=5,
        outcome=outcome,
        reason=reason,
        output=output,
        output_masked=False,
        output_mask_counts={},
        created_at=created_at,
    )


def index_of(store: RawStore, run_id: int = rf.RUN_ID):
    return read_index(store, run_id)


__all__ = ["replace", "rf"]
