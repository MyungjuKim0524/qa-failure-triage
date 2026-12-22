"""Import the frozen ``evidence-archive/`` backup into a RawStore (read-only on the source).

The source manifest is verified first; a damaged backup is refused. Files are copied
byte-for-byte, so every imported file keeps the sha256 recorded in the backup manifest.
A derived ``collection.json`` is added per run (the backup has no GitHub API metadata, so
the index is built from the archived ``run.json`` and the directory contents).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qa_agent.collect.collector import (
    INDEX_NAME,
    CollectionIndex,
    IndexArtifact,
    IndexAttempt,
    IndexJob,
    IndexStep,
    render_index,
    run_prefix,
)
from qa_agent.collect.raw_store import (
    MANIFEST_NAME,
    RUNS_DIR,
    RawStore,
    VerifyReport,
    WriteResult,
    parse_manifest,
    verify_manifest,
)

_REPO_URL = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/actions/runs/")
_LOG_ATTEMPT = re.compile(r"log-attempt(\d+)\.txt")


class BackupImportError(Exception):
    """The backup cannot be imported (damaged, unknown run, unreadable)."""


@dataclass(frozen=True)
class ImportResult:
    runs: list[int]
    write: WriteResult
    source_report: VerifyReport


def import_backup(
    src: Path, store: RawStore, *, run_ids: Iterable[int] | None = None
) -> ImportResult:
    """Copy runs from ``src`` into ``store``. ``src`` is never modified."""
    if not (src / MANIFEST_NAME).is_file():
        raise BackupImportError(f"no {MANIFEST_NAME} in {src}")
    report = verify_manifest(src)
    if not report.ok:
        raise BackupImportError(
            f"backup failed verification (mismatched={len(report.mismatched)}, "
            f"missing={len(report.missing)}, unlisted={len(report.unlisted)}, "
            f"malformed={len(report.malformed)}); refusing to import"
        )
    entries, _ = parse_manifest((src / MANIFEST_NAME).read_text(encoding="utf-8"))
    available = sorted({int(p.split("/")[1]) for p in entries if _is_run_file(p)})
    wanted = available if run_ids is None else sorted(set(run_ids))
    unknown = [r for r in wanted if r not in available]
    if unknown:
        raise BackupImportError(f"runs not in backup: {unknown}")

    files: dict[str, bytes] = {}
    for rel in sorted(entries):
        if _is_run_file(rel) and int(rel.split("/")[1]) in wanted:
            files[rel] = (src / rel).read_bytes()
    index_paths: list[str] = []
    for run_id in wanted:
        index_rel = f"{run_prefix(run_id)}/{INDEX_NAME}"
        files[index_rel] = render_index(_index_from_backup(src, run_id, entries))
        index_paths.append(index_rel)
    write = store.put_many(files, replaceable=index_paths)
    return ImportResult(runs=wanted, write=write, source_report=report)


def _is_run_file(rel: str) -> bool:
    parts = rel.split("/")
    return len(parts) >= 3 and parts[0] == RUNS_DIR and parts[1].isdigit()


def _index_from_backup(src: Path, run_id: int, entries: Mapping[str, str]) -> CollectionIndex:
    """Build the derived index. Only MANIFEST-listed paths decide names and expiry (FU-002).

    ``artifacts_expired`` here means "no listed artifact": expired and never uploaded look the
    same in a backup. Both leave the evidence missing, so the check cannot become PASS.
    """
    run_dir = src / RUNS_DIR / str(run_id)
    try:
        meta: dict[str, Any] = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BackupImportError(f"unreadable run.json for run {run_id}") from exc
    match = _REPO_URL.match(str(meta.get("url", "")))
    repo = f"{match.group(1)}/{match.group(2)}" if match else None
    jobs = [
        IndexJob(
            id=int(j["databaseId"]),
            name=str(j["name"]),
            status=j.get("status"),
            conclusion=j.get("conclusion") or None,
            started_at=j.get("startedAt"),
            completed_at=j.get("completedAt"),
            steps=[
                IndexStep(
                    number=int(s["number"]),
                    name=str(s["name"]),
                    status=s.get("status"),
                    conclusion=s.get("conclusion") or None,
                )
                for s in j.get("steps", [])
            ],
        )
        for j in sorted(meta.get("jobs", []), key=lambda j: j["databaseId"])
    ]
    attempt = IndexAttempt(
        attempt=int(meta.get("attempt", 1)),
        conclusion=meta.get("conclusion") or None,
        head_sha=str(meta["headSha"]),
        head_branch=meta.get("headBranch"),
        event=meta.get("event"),
        created_at=meta.get("createdAt"),
        run_started_at=None,
        jobs=jobs,
    )
    prefix = f"{run_prefix(run_id)}/"
    names = sorted(
        {
            parts[3]
            for rel in entries
            if rel.startswith(prefix)
            and len(parts := rel.split("/")) >= 5
            and parts[2] == "artifacts"
        }
    )
    log_attempts = sorted(
        int(m.group(1))
        for rel in entries
        if rel.startswith(prefix) and (m := _LOG_ATTEMPT.fullmatch(rel[len(prefix) :]))
    )
    return CollectionIndex(
        source="backup",
        repo=repo,
        run_id=run_id,
        attempts=[attempt],
        log_attempts=log_attempts,
        artifacts=[IndexArtifact(name=n, status="OK") for n in names],
        artifacts_expired=not names,
    )
