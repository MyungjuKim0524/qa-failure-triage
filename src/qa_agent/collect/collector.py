"""Collector: GitHub run -> RawStore (REQ-001, REQ-002; AC-001..003).

Stored per run (``runs/<run_id>/``)::

    artifacts/<artifact name>/<file>   extracted artifact files (bytes identical to the upload)
    logs/attempt-<n>/<member>          extracted per-attempt log bundle
    collection.json                    derived index (the only replaceable file)

Everything is fetched and validated in memory first and written in one batch, so a failure
never leaves a partially stored run. Re-collecting an unchanged run writes nothing (AC-002).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from qa_agent.collect.github_client import GitHubClient, GitHubError, GoneError, NotFoundError
from qa_agent.collect.raw_store import RawStore, WriteResult
from qa_agent.collect.safe_zip import UnsafeArchiveError, ZipLimits, extract_zip

INDEX_NAME = "collection.json"
INDEX_SCHEMA = 1
_ARTIFACT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


class CollectError(Exception):
    """Collection of a run failed. Nothing was stored."""


# --------------------------------------------------------------- GitHub payload allow-lists
class _Api(BaseModel):
    model_config = ConfigDict(extra="ignore")


class _ApiStep(_Api):
    number: int
    name: str
    status: str | None = None
    conclusion: str | None = None


class _ApiJob(_Api):
    id: int
    name: str
    status: str | None = None
    conclusion: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    steps: list[_ApiStep] = Field(default_factory=list)


class _ApiRun(_Api):
    id: int
    run_attempt: int = Field(ge=1)
    status: str
    conclusion: str | None = None
    head_sha: str
    head_branch: str | None = None
    event: str | None = None
    created_at: str | None = None
    run_started_at: str | None = None


class _ApiArtifact(_Api):
    id: int
    name: str
    size_in_bytes: int = Field(ge=0)
    expired: bool = False


# ------------------------------------------------------------------- stored index models
class _Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


class IndexStep(_Out):
    number: int
    name: str
    status: str | None
    conclusion: str | None


class IndexJob(_Out):
    id: int
    name: str
    status: str | None
    conclusion: str | None
    started_at: str | None
    completed_at: str | None
    steps: list[IndexStep]


class IndexAttempt(_Out):
    attempt: int
    conclusion: str | None
    head_sha: str
    head_branch: str | None
    event: str | None
    created_at: str | None
    run_started_at: str | None
    jobs: list[IndexJob]


class IndexArtifact(_Out):
    name: str
    status: Literal["OK", "EXPIRED"]


class CollectionIndex(_Out):
    """Derived index of one collected run (input for judging and the later DB load)."""

    schema_version: int = INDEX_SCHEMA
    source: Literal["github", "backup"]
    repo: str | None
    run_id: int
    attempts: list[IndexAttempt]
    log_attempts: list[int]
    artifacts: list[IndexArtifact]
    # True when artifact evidence is unavailable (names may be unknown). source=github: the
    # API reported expiry. source=backup: no artifact is listed in the MANIFEST, which also
    # covers a run that never uploaded one; a backup cannot tell the two apart (FU-002).
    artifacts_expired: bool


def render_index(index: CollectionIndex) -> bytes:
    data = json.dumps(index.model_dump(mode="json"), ensure_ascii=False, indent=2, sort_keys=True)
    return (data + "\n").encode("utf-8")


def run_prefix(run_id: int) -> str:
    return f"runs/{int(run_id)}"


def read_index(store: RawStore, run_id: int) -> CollectionIndex:
    return CollectionIndex.model_validate_json(
        store.read_bytes(f"{run_prefix(run_id)}/{INDEX_NAME}")
    )


@dataclass
class CollectResult:
    run_id: int
    attempts: list[int]
    artifacts: list[IndexArtifact]
    write: WriteResult
    warnings: list[str] = field(default_factory=list)


class Collector:
    def __init__(
        self, client: GitHubClient, store: RawStore, *, zip_limits: ZipLimits | None = None
    ) -> None:
        self._client = client
        self._store = store
        self._limits = zip_limits or ZipLimits()

    def collect_run(self, owner: str, repo: str, run_id: int) -> CollectResult:
        try:
            return self._collect(owner, repo, int(run_id))
        except UnsafeArchiveError as exc:
            raise CollectError(f"unsafe archive refused for run {run_id}: {exc}") from exc
        except GitHubError as exc:
            raise CollectError(f"GitHub error for run {run_id}: {exc}") from exc
        except ValueError as exc:  # includes pydantic validation of API payloads
            raise CollectError(f"invalid data for run {run_id}: {exc}") from exc

    def _collect(self, owner: str, repo: str, run_id: int) -> CollectResult:
        if run_id <= 0:
            raise CollectError("run id must be positive")
        latest = _ApiRun.model_validate(self._client.get_run(owner, repo, run_id))
        if latest.id != run_id:
            raise CollectError("run id in response does not match the request")
        if latest.status != "completed":
            raise CollectError(f"run {run_id} is not completed (status={latest.status})")

        prefix = run_prefix(run_id)
        files: dict[str, bytes] = {}
        warnings: list[str] = []
        attempts: list[IndexAttempt] = []

        for n in range(1, latest.run_attempt + 1):
            run_n = latest if n == latest.run_attempt else _ApiRun.model_validate(
                self._client.get_run(owner, repo, run_id, attempt=n)
            )
            jobs = [
                _ApiJob.model_validate(j) for j in self._client.list_jobs(owner, repo, run_id, n)
            ]
            attempts.append(_index_attempt(n, run_n, jobs))
            try:
                logs = extract_zip(
                    self._client.download_attempt_logs(owner, repo, run_id, n),
                    limits=self._limits,
                    sanitize_names=True,
                )
            except (GoneError, NotFoundError):
                warnings.append(f"logs for attempt {n} are not available (expired)")
                continue
            for member, content in logs.items():
                files[f"{prefix}/logs/attempt-{n}/{member}"] = content

        log_attempts = [
            n
            for n in range(1, latest.run_attempt + 1)
            if any(f.startswith(f"{prefix}/logs/attempt-{n}/") for f in files)
            or self._store.list_prefix(f"{prefix}/logs/attempt-{n}/")
        ]
        artifacts = self._collect_artifacts(owner, repo, run_id, prefix, files, warnings)
        index = CollectionIndex(
            source="github",
            repo=f"{owner}/{repo}",
            run_id=run_id,
            attempts=attempts,
            log_attempts=log_attempts,
            artifacts=sorted(artifacts, key=lambda a: a.name),
            artifacts_expired=any(a.status == "EXPIRED" for a in artifacts),
        )
        index_rel = f"{prefix}/{INDEX_NAME}"
        files[index_rel] = render_index(index)
        write = self._store.put_many(files, replaceable=[index_rel])
        return CollectResult(
            run_id=run_id,
            attempts=[a.attempt for a in attempts],
            artifacts=index.artifacts,
            write=write,
            warnings=warnings,
        )

    def _collect_artifacts(
        self,
        owner: str,
        repo: str,
        run_id: int,
        prefix: str,
        files: dict[str, bytes],
        warnings: list[str],
    ) -> list[IndexArtifact]:
        listed: list[_ApiArtifact] = [
            _ApiArtifact.model_validate(a) for a in self._client.list_artifacts(owner, repo, run_id)
        ]
        names = [a.name.lower() for a in listed]  # case-insensitive: same dir on Windows (FU-003)
        if len(names) != len(set(names)):
            raise CollectError("duplicate artifact names in run")
        result: list[IndexArtifact] = []
        for art in listed:
            if not _ARTIFACT_NAME.match(art.name):
                raise CollectError(f"unsafe artifact name refused: {art.name!r}")
            stored = self._store.list_prefix(f"{prefix}/artifacts/{art.name}/")
            if art.expired:
                # Files kept from an earlier collection stay valid evidence.
                status: Literal["OK", "EXPIRED"] = "OK" if stored else "EXPIRED"
                result.append(IndexArtifact(name=art.name, status=status))
                continue
            try:
                members = extract_zip(
                    self._client.download_artifact_zip(owner, repo, art.id), limits=self._limits
                )
            except GoneError:
                warnings.append(f"artifact {art.name} expired during collection")
                result.append(
                    IndexArtifact(name=art.name, status="OK" if stored else "EXPIRED")
                )
                continue
            for member, content in members.items():
                files[f"{prefix}/artifacts/{art.name}/{member}"] = content
            result.append(IndexArtifact(name=art.name, status="OK"))
        return result


def _index_attempt(n: int, run: _ApiRun, jobs: list[_ApiJob]) -> IndexAttempt:
    return IndexAttempt(
        attempt=n,
        conclusion=run.conclusion,
        head_sha=run.head_sha,
        head_branch=run.head_branch,
        event=run.event,
        created_at=run.created_at,
        run_started_at=run.run_started_at,
        jobs=[
            IndexJob(
                id=j.id,
                name=j.name,
                status=j.status,
                conclusion=j.conclusion,
                started_at=j.started_at,
                completed_at=j.completed_at,
                steps=[
                    IndexStep(
                        number=s.number, name=s.name, status=s.status, conclusion=s.conclusion
                    )
                    for s in j.steps
                ],
            )
            for j in sorted(jobs, key=lambda j: j.id)
        ],
    )


__all__ = [
    "INDEX_NAME",
    "CollectError",
    "CollectResult",
    "CollectionIndex",
    "Collector",
    "read_index",
    "render_index",
    "run_prefix",
]

