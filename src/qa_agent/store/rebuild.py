"""Rebuild: RawStore runs -> judged and classified again from the raw evidence -> database
(T-302, ARCHITECTURE "recovery"). No LLM: analysis rows come only from given
``analysis.jsonl`` records (analysis cannot be rebuilt from the evidence).

Same order as ``qa-agent analyze`` up to the Classifier (ARCHITECTURE "processing order"):
``collection.json`` -> ``RunEvidence`` -> ``judge`` -> ``classify`` (step logs from the
combined ``log-attempt<n>.txt`` of the latest attempt when the store has it; a run collected
from GitHub has per-step log members, which have no loader yet, so only message and position
rules apply there, as in ``analyze``). The RawStore is only read.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime

from sqlalchemy import Engine

from qa_agent.collect.collector import INDEX_NAME, read_index, run_prefix
from qa_agent.collect.raw_store import RawStore
from qa_agent.evidence.run_loader import evidence_from_index
from qa_agent.evidence.step_logs import parse_combined_log
from qa_agent.guardrails.sanitizer import Sanitizer
from qa_agent.llm.analysis import AnalysisRecord
from qa_agent.rules.classify import classify
from qa_agent.rules.judge import judge
from qa_agent.rules.policy import Policy
from qa_agent.store.repository import LoadResult, RunRows, build_run_rows, load_rows

STEP_LOGS_UNAVAILABLE = "step_logs_unavailable"


def stored_run_ids(store: RawStore) -> list[int]:
    """Runs of the store that have a collection index."""
    ids = set()
    for rel in store.entries():
        parts = rel.split("/")
        if len(parts) == 3 and parts[0] == "runs" and parts[2] == INDEX_NAME and parts[1].isdigit():
            ids.add(int(parts[1]))
    return sorted(ids)


def _step_logs(
    store: RawStore, run_id: int, attempt: int
) -> Mapping[tuple[str, str], tuple[str, ...]] | None:
    log = f"{run_prefix(run_id)}/log-attempt{attempt}.txt"
    if not store.exists(log):
        return None
    return parse_combined_log(store.read_bytes(log).decode("utf-8", errors="replace"))


def rebuild_rows(
    store: RawStore,
    run_id: int,
    *,
    policy: Policy,
    sanitizer: Sanitizer,
    collected_at: datetime,
    analyses: Iterable[AnalysisRecord] | None = None,
) -> RunRows:
    index = read_index(store, run_id)
    evidence = evidence_from_index(store, index)
    judged = judge(policy, evidence)
    latest = max((a.attempt for a in index.attempts), default=1)
    logs = _step_logs(store, run_id, latest)
    classification = classify(policy, evidence, judged, step_logs=logs or {})
    rows = build_run_rows(
        store=store,
        index=index,
        policy=policy,
        judged=judged,
        classification=classification,
        sanitizer=sanitizer,
        collected_at=collected_at,
        analyses=analyses,
    )
    if logs is None:
        return replace(rows, notes=(*rows.notes, STEP_LOGS_UNAVAILABLE))
    return rows


def rebuild_run(
    engine: Engine,
    store: RawStore,
    run_id: int,
    *,
    policy: Policy,
    sanitizer: Sanitizer,
    collected_at: datetime,
    analyses: Sequence[AnalysisRecord] | None = None,
    discard_analysis: bool = False,
) -> LoadResult:
    rows = rebuild_rows(
        store,
        run_id,
        policy=policy,
        sanitizer=sanitizer,
        collected_at=collected_at,
        analyses=analyses,
    )
    return load_rows(engine, rows, discard_analysis=discard_analysis)
