"""Case run folders for the evaluation runner (T-207b): ``run_ref`` -> run folder -> facts.

``run_ref`` format (label field, EVALUATION_PLAN §2; the T-206 draft proposal, fixed here):
``<store>/<run id>@attempt<n>`` or ``<store>/<run id>@attempts<a>-<b>``. ``store`` is
``archive`` (the frozen backup ``evidence-archive/``, GT-REAL) or ``lab`` (the collected
RawStore of the lab fork, GT-INJ). The last attempt named must be the run's latest attempt:
``qa-agent analyze`` judges the run with every attempt and reads the latest attempt's log, so a
label about an earlier attempt would be scored against a different attempt.

Everything here only reads. A backup run is imported into a temporary store first, which
verifies the backup's whole ``MANIFEST.sha256`` (the same path as ``qa-agent analyze``).
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from qa_agent.collect.collector import INDEX_NAME, CollectionIndex, IndexAttempt, read_index
from qa_agent.collect.importer import BackupImportError, import_backup
from qa_agent.collect.raw_store import MANIFEST_NAME, RUNS_DIR, RawStore, RawStoreError
from qa_agent.evidence.pack_builder import clean_text
from qa_agent.evidence.step_logs import UNKNOWN_STEP

STORE_ARCHIVE = "archive"  # frozen backup (GT-REAL), read only
STORE_LAB = "lab"  # collected RawStore of the lab fork (GT-INJ)
STORES = (STORE_ARCHIVE, STORE_LAB)
ROLE_FILE = "ROLE.txt"
_ROLE_MAX_BYTES = 64
_RUN_REF = re.compile(
    r"^(?P<store>archive|lab)/(?P<run>[1-9][0-9]{0,19})"
    r"@attempt(?:(?P<one>[1-9][0-9]{0,2})|s(?P<lo>[1-9][0-9]{0,2})-(?P<hi>[1-9][0-9]{0,2}))$"
)
_SHA = re.compile(r"[0-9a-f]{40}")
_STEP_FAILED = "failure"
# B2 input (EVALUATION_PLAN §3): the end of the failed steps' printed output. Bounded so a huge
# log cannot slow the Sanitizer; the pack limit cuts it further.
TAIL_LINES = 2_000
LINE_CHARS = 400  # the same per-line bound as ``evidence.step_logs``
_TIMESTAMP = re.compile(r"^\ufeff?\d{4}-\d{2}-\d{2}T[\d:.]+Z ?")
_GROUP_RUN = "##[group]Run "
_END_GROUP = "##[endgroup]"


class RunRefError(Exception):
    """A ``run_ref`` is malformed or does not match its run folder. Never quotes file content."""


@dataclass(frozen=True)
class RunRef:
    store: str
    run_id: int
    first_attempt: int
    last_attempt: int
    text: str


def parse_run_ref(text: str) -> RunRef:
    m = _RUN_REF.match(text)
    if m is None:
        raise RunRefError(
            f"run_ref {text!r} must be <archive|lab>/<run id>@attempt<n> or @attempts<a>-<b>"
        )
    if m.group("one") is not None:
        lo = hi = int(m.group("one"))
    else:
        lo, hi = int(m.group("lo")), int(m.group("hi"))
        if lo > hi:
            raise RunRefError(f"run_ref {text!r}: attempt range is reversed")
    return RunRef(m.group("store"), int(m.group("run")), lo, hi, text)


def run_dir_of(ref: RunRef, stores: Mapping[str, Path]) -> Path:
    return stores[ref.store] / RUNS_DIR / str(ref.run_id)


def read_role(run_dir: Path) -> str | None:
    """ROLE.txt of a run folder (stripped ASCII), ``""`` if unreadable as a role, None if absent.

    Only a missing file is "absent": a ROLE.txt that exists but cannot be read (a folder, no
    permission) is ``""`` so the gate refuses it (REV-033 N-1, fail closed)."""
    try:
        with (run_dir / ROLE_FILE).open("rb") as fh:
            data = fh.read(_ROLE_MAX_BYTES + 1)
    except FileNotFoundError:
        return None
    except OSError:
        return ""
    if len(data) > _ROLE_MAX_BYTES:
        return ""
    try:
        return data.decode("ascii").strip(" \t\r\n")
    except UnicodeDecodeError:
        return ""


def run_kind(run_dir: Path) -> Literal["collected", "backup"] | None:
    """``collected`` (RawStore run with ``collection.json``), ``backup`` (MANIFEST root), None."""
    if not run_dir.is_dir() or run_dir.parent.name != RUNS_DIR:
        return None
    if (run_dir / INDEX_NAME).is_file():
        return "collected"
    if (run_dir.parent.parent / MANIFEST_NAME).is_file():
        return "backup"
    return None


@dataclass(frozen=True)
class RunFacts:
    """What the runner needs from one run folder besides ``analyze_run``."""

    ref: RunRef
    run_dir: Path
    kind: Literal["collected", "backup"]
    index: CollectionIndex
    latest: IndexAttempt
    role: str | None
    failure_log: str  # printed output of the latest attempt's failed steps, LF-joined
    failed_steps: tuple[str, ...]  # "<job>/<step>" in job and step order
    raw_log_chars: int  # characters of those steps' stored log text (timestamps included)
    failure_log_source: str  # "steps", "job_unattributed" (see ``_step_texts``) or "none"

    @property
    def run_id(self) -> int:
        return self.ref.run_id

    @property
    def head_sha(self) -> str | None:
        shas = {a.head_sha for a in self.index.attempts}
        sha = next(iter(shas)) if len(shas) == 1 else None
        return sha if sha is not None and _SHA.fullmatch(sha) else None


def load_facts(ref: RunRef, run_dir: Path, work: Path) -> RunFacts:
    """Read one run folder. ``work`` is an empty temporary folder for a backup import."""
    kind = run_kind(run_dir)
    if kind is None:
        raise RunRefError(f"{ref.text}: no run folder with {INDEX_NAME} or a {MANIFEST_NAME} root")
    try:
        if kind == "collected":
            store = RawStore(run_dir.parent.parent)
        else:
            store = RawStore(work)
            import_backup(run_dir.parent.parent, store, run_ids=[ref.run_id])
        index = read_index(store, ref.run_id)
    except BackupImportError as exc:
        raise RunRefError(f"{ref.text}: backup import failed: {exc}") from None
    except (RawStoreError, OSError, ValueError) as exc:
        raise RunRefError(f"{ref.text}: run index unreadable ({type(exc).__name__})") from None
    if index.run_id != ref.run_id or not index.attempts:
        raise RunRefError(f"{ref.text}: the run index does not describe this run")
    latest = max(index.attempts, key=lambda a: a.attempt)
    if ref.last_attempt != latest.attempt:
        raise RunRefError(
            f"{ref.text}: the run's latest attempt is {latest.attempt}; the label must name it"
        )
    steps = _failed_steps(latest)
    texts, fallback = _step_texts(store, ref.run_id, latest.attempt, kind, steps)
    printed: deque[str] = deque(maxlen=TAIL_LINES)
    raw_chars = 0
    for key in steps:
        raw = texts.get(key, [])
        raw_chars += sum(len(line) for line in raw) + max(len(raw) - 1, 0)
        printed.extend(printed_lines(raw))
    return RunFacts(
        ref=ref,
        run_dir=run_dir,
        kind=kind,
        index=index,
        latest=latest,
        role=read_role(run_dir),
        failure_log="\n".join(printed),
        failed_steps=tuple(f"{job}/{step}" for job, step, _ in steps),
        raw_log_chars=raw_chars,
        failure_log_source="job_unattributed" if fallback else ("steps" if texts else "none"),
    )


def _failed_steps(attempt: IndexAttempt) -> list[tuple[str, str, int]]:
    out = []
    for job in attempt.jobs:
        for step in sorted(job.steps, key=lambda s: s.number):
            if step.conclusion == _STEP_FAILED:
                out.append((job.name, step.name, step.number))
    return out


def _step_texts(
    store: RawStore,
    run_id: int,
    attempt: int,
    kind: str,
    steps: Iterable[tuple[str, str, int]],
) -> tuple[dict[tuple[str, str, int], list[str]], bool]:
    """Stored log lines per failed step (timestamps kept; ``printed_lines`` removes them), and
    whether the job fallback was used.

    Backup logs (``gh run view --log``) can name no step at all: every line of a job reads
    ``UNKNOWN STEP`` (seen in one GT-REAL run). When a failed job has no line attributed to any
    step, its unattributed lines stand for its failed steps; that is what
    ``gh run view --log-failed`` printed for such a run.
    """
    wanted = list(steps)
    out: dict[tuple[str, str, int], list[str]] = {}
    prefix = f"{RUNS_DIR}/{run_id}"
    if kind == "backup":
        rel = f"{prefix}/log-attempt{attempt}.txt"
        if not store.exists(rel):
            return out, False
        names = {(key[0], key[1]): key for key in wanted}
        failed_jobs = {key[0] for key in wanted}
        named_jobs: set[str] = set()
        unattributed: dict[str, list[str]] = {}
        for line in _decode(store.read_bytes(rel)).splitlines():
            parts = line.split("\t", 2)
            if len(parts) != 3 or parts[0] not in failed_jobs:
                continue
            if parts[1] == UNKNOWN_STEP:
                unattributed.setdefault(parts[0], []).append(parts[2])
                continue
            named_jobs.add(parts[0])
            if (parts[0], parts[1]) in names:
                out.setdefault(names[(parts[0], parts[1])], []).append(parts[2])
        fallback = False
        for job in sorted(failed_jobs - named_jobs):
            if job in unattributed:
                first = next(key for key in wanted if key[0] == job)
                out[first] = unattributed[job]
                fallback = True
        return out, fallback
    # collected: GitHub's log zip members ``logs/attempt-<n>/<job>/<number>_<step>.txt``
    members = store.list_prefix(f"{prefix}/logs/attempt-{attempt}/")
    for key in wanted:
        job, _, number = key
        head = f"{prefix}/logs/attempt-{attempt}/{job}/{number}_"
        found = sorted(m for m in members if m.startswith(head) and "/" not in m[len(head) :])
        if found:
            out[key] = _decode(store.read_bytes(found[0])).splitlines()
    return out, False


def _decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


def printed_lines(lines: Iterable[str]) -> list[str]:
    """What a step printed: timestamps and ANSI codes removed, the echoed command block
    (``##[group]Run`` .. ``##[endgroup]``) dropped, the same rule as ``evidence.step_logs``.
    No line count limit (the caller keeps the tail); each line is bounded."""
    out: list[str] = []
    in_command = False
    for raw in lines:
        body = clean_text(_TIMESTAMP.sub("", raw, count=1))
        if body.startswith(_GROUP_RUN):
            in_command = True
            continue
        if in_command:
            if body.startswith(_END_GROUP):
                in_command = False
            continue
        out.append(body[:LINE_CHARS])
    return out
