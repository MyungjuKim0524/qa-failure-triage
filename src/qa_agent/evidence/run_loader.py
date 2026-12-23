"""Build the Judge input (``RunEvidence``) from a RawStore run (T-104).

Reads the derived ``collection.json`` index and, lazily, artifact files. It never writes.
For each job name the latest attempt that lists it wins, so a re-run of only the failed jobs
still sees the other jobs' results from the earlier attempt.
"""

from __future__ import annotations

from qa_agent.collect.collector import CollectionIndex, read_index, run_prefix
from qa_agent.collect.raw_store import RawStore
from qa_agent.rules.judge import JobFact, RunEvidence, StepFact

# Within one attempt a job name may repeat (matrix jobs); the least favourable result is kept.
_GOOD = "success"


def _worse(a: str | None, b: str | None) -> str | None:
    if a is None or b is None:
        return None
    if a == _GOOD:
        return b
    return a


def jobs_of(index: CollectionIndex) -> dict[str, JobFact]:
    jobs: dict[str, JobFact] = {}
    for attempt in sorted(index.attempts, key=lambda a: a.attempt, reverse=True):
        in_attempt: dict[str, tuple[str | None, tuple[StepFact, ...]]] = {}
        for job in attempt.jobs:
            steps = tuple(StepFact(s.number, s.name, s.conclusion) for s in job.steps)
            if job.name not in in_attempt:
                in_attempt[job.name] = (job.conclusion, steps)
                continue
            known, known_steps = in_attempt[job.name]
            conclusion = _worse(known, job.conclusion)
            # The steps shown are those of the job that decided the conclusion.
            in_attempt[job.name] = (
                conclusion,
                steps if conclusion == job.conclusion and conclusion != known else known_steps,
            )
        for name, (conclusion, steps) in in_attempt.items():
            jobs.setdefault(
                name,
                JobFact(name=name, attempt=attempt.attempt, conclusion=conclusion, steps=steps),
            )
    return jobs


def evidence_from_index(store: RawStore, index: CollectionIndex) -> RunEvidence:
    prefix = run_prefix(index.run_id)
    latest = max(index.attempts, key=lambda a: a.attempt)

    def read_file(artifact: str, filename: str) -> bytes | None:
        rel = f"{prefix}/artifacts/{artifact}/{filename}"
        return store.read_bytes(rel) if store.exists(rel) else None

    return RunEvidence(
        run_id=index.run_id,
        source=index.source,
        run_conclusion=latest.conclusion,
        latest_attempt=latest.attempt,
        jobs=jobs_of(index),
        artifact_status={a.name: a.status for a in index.artifacts},
        artifacts_expired=index.artifacts_expired,
        read_file=read_file,
    )


def load_run_evidence(store: RawStore, run_id: int) -> RunEvidence:
    return evidence_from_index(store, read_index(store, run_id))
