"""CLI ``qa-agent analyze`` (T-112): one run folder -> verdict, clusters, packs, (LLM), report.

This module is an adapter (ARCHITECTURE dependency direction): it reads files, calls the pure
stages in order and writes the result. The pure report modules (``markdown.py``, ``text.py``,
``__init__.py``) do not import it; the report purity check names them explicitly.

Data flow (ARCHITECTURE "processing order")::

    run folder ──(read only)──► RunEvidence + step logs
      judge(policy, evidence)            -> JudgeResult      final from here on (DEC-001)
      classify(policy, evidence, judged) -> Classification   llm_targets = clusters no rule decided
      PackBuilder.build(target)          -> masked, bounded Evidence Pack (local)
      [--llm fake|bemyagent] TriageAnalyzer.analyze(pack)    guarded_send -> provider -> Validator
      render_report(judged, classification, packs, analyses) -> report.md

- ``--run-dir`` is ``<root>/runs/<run id>``: a run of the frozen backup (``<root>`` holds
  ``MANIFEST.sha256``; the run is imported into a temporary store under ``--out`` after the
  manifest is verified) or a collected RawStore run (the folder holds ``collection.json``).
  The run folder and its root are only read: an ``--out`` that is ``<root>`` or anywhere inside
  it is refused.
- Step logs of the latest attempt come from the combined log ``log-attempt<n>.txt`` (backup) or,
  when there is none, from the collected per-step files ``logs/attempt-<n>/<job>/<n>_<step>.txt``
  (FU-012), under one rule (``evidence.step_logs``). ``step_logs_unavailable`` is noted only when
  neither exists for any indexed step.
- Only Classifier ``llm_targets`` get a pack and at most one analysis each (AC-015). LLM results
  are keyed by ``cluster_key`` and go only to the report; the Judge and Classifier results are
  compared before and after the LLM stage and a difference stops the run (AC-024).
- Every pack goes to a provider only through ``TriageAnalyzer`` -> ``guarded_send`` (DEC-006).
  ``validator=None`` and ``environ=None`` are the defaults (T-110 handoff): the Sanitizer masks
  the values of the configured secret environment variables, which are never printed.
- The provider call count (AC-015) is the number of analysis attempts the input guardrail did
  not block: ``guarded_send`` calls the provider exactly once for each of them.
- ``logs/pack-build.jsonl`` holds, per pack, the PackBuilder mask counts (``BuiltPack.mask_report``)
  and the pack sha256, which equals the ``pack_sha256`` of the transmission audit when the pack is
  a Sanitizer fixed point (T-107 handoff ① and ⑦). No pack text is written there.
- The output goes outside any Git work tree or under its ``data/`` directory, never under
  ``evidence-archive/``. ``--out`` must not exist yet or be an empty folder: one folder holds one
  run in one mode, so its pack log, transmission audit and analysis log describe that run only
  (the audit records no run id). A used folder is refused, never cleared, so no earlier record
  is lost (AC-037); use a new folder for every run.
- With ``--llm bemyagent`` the sanitizer config must list ``QA_BEMYAGENT_API_KEY`` in
  ``[secret_env].names``, so the key value is masked if it ever shows up in the evidence (the
  same rule as ``qa-agent llm call``, T-109b).
- ``--llm bemyagent`` refuses a GT-REAL run (FU-011, DEC-038 G, DEC-037): the run folder's
  ``ROLE.txt`` is FAIL or RERUN (the test split). It is checked first, before the key masking
  check and before the provider reads its settings, so no request is made. A missing,
  unreadable or unknown ROLE is refused as well (fail closed). Only the evaluation harness
  (T-207b) opens it, with ``allow_gt_real=True`` of :func:`analyze_run`; the CLI has no
  option for it. ``--llm none`` and ``--llm fake`` do not look at the ROLE, so ``fake`` takes
  the fake provider only (REV-027 B-1). A missing ROLE is refused for a collected RawStore
  run as well: a GT-REAL run collected again from GitHub has no ``ROLE.txt``.

Every usage error is refused before anything is written: no output folder is created for it.
Exit codes: 0 report written, 1 the run could not be analysed (an unexpected error is
reported by its type name only), 2 usage or environment error. Exit 1 can leave the output
folder and its logs behind (an empty folder for a damaged backup, the pack log, transmission
audit and analysis log for an error after a send); they are kept as the record of that run.
Printing the summary line cannot change exit 0: a character the console cannot show is
escaped, a broken or closed stdout only gives a warning on stderr (REV-026 R-4), and no
stdout at all (``pythonw``) skips the line (REV-027 N-3).
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
import tempfile
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from qa_agent.collect.collector import (
    INDEX_NAME,
    CollectionIndex,
    IndexAttempt,
    read_index,
    run_prefix,
)
from qa_agent.collect.diff_source import DiffSource, GitHubDiffSource
from qa_agent.collect.github_client import GitHubClient, GitHubError
from qa_agent.collect.importer import BackupImportError, import_backup
from qa_agent.collect.raw_store import (
    MANIFEST_NAME,
    RUNS_DIR,
    RawStore,
    RawStoreError,
    input_digest,
)
from qa_agent.collect.safe_zip import UnsafeArchiveError, safe_relpath
from qa_agent.domain.comparison import RunComparison, RunRef
from qa_agent.domain.models import AnalysisOutcome, EvidencePack
from qa_agent.evidence.pack_builder import BuiltPack, ChangeRange, PackBuilder, PackBuildError
from qa_agent.evidence.run_loader import evidence_from_index
from qa_agent.evidence.step_logs import parse_combined_log, parse_step_logs
from qa_agent.guardrails.sanitizer import (
    Sanitizer,
    SanitizerConfigError,
    load_secret_env_names,
)
from qa_agent.llm import (
    BeMyAgentProvider,
    CallLimiter,
    ClusterAnalysis,
    FakeProvider,
    LLMProvider,
    ProviderConfigError,
    ProviderReply,
    TriageAnalyzer,
)
from qa_agent.llm.bemyagent import KEY_ENV
from qa_agent.llm.fake import ok
from qa_agent.report.markdown import (
    REPORT_FORMAT,
    SourceLinks,
    render_comparison,
    render_report,
)
from qa_agent.rules import classify as classify_rules
from qa_agent.rules.classify import Classification, classify
from qa_agent.rules.compare import RunSnapshot, compare_runs
from qa_agent.rules.judge import JudgeResult, judge, used_check_cases
from qa_agent.rules.policy import Policy, PolicyError, load_policy

LLM_MODES = ("none", "fake", "bemyagent")
DIFF_SOURCES = ("none", "github")
REPORT_FILE = "report.md"
SUMMARY_FILE = "summary.json"
COMPARISON_JSON_FILE = "comparison.json"
COMPARISON_MD_FILE = "comparison.md"
LOG_DIR = "logs"
PACK_LOG_FILE = "pack-build.jsonl"
DEFAULT_POLICY = Path("config/policy.academy.toml")
DEFAULT_SANITIZER = Path("config/sanitizer.toml")
_PROTECTED_DIR = "evidence-archive"
ROLE_FILE = "ROLE.txt"
# evidence-archive/README.md roles. GT-REAL (test split, EVALUATION_PLAN) is FAIL and RERUN;
# SYNTHETIC is the test-data run folders (tests/unit/report/run_folders.py).
GT_REAL_ROLES = frozenset({"FAIL", "RERUN"})
SENDABLE_ROLES = frozenset({"PROBE", "BASE_BEFORE", "BASE_AFTER", "BASE_LATEST", "SYNTHETIC"})
_ROLE_MAX_BYTES = 64
_SHA = re.compile(r"[0-9a-f]{40}")
_RUN_URL = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/actions/runs/")

# The ``--llm fake`` answer: schema-valid, cites every ref of the pack it was sent, and says
# plainly that no model produced it. It is a wiring check, not an analysis.
FAKE_HYPOTHESIS = "FAKE 응답 (모델 호출 없음): 리포트 배선과 근거 링크 확인용 합성 후보다."
FAKE_NEXT_CHECK = "실제 모델 결과가 아니다. 근거 ref 링크와 원본 위치만 확인한다."


class AnalyzeError(Exception):
    """The run cannot be analysed (exit 1). Messages never quote evidence text."""


class UsageError(Exception):
    """Bad arguments or environment (exit 2). Messages name variables, never values."""


# ---------------------------------------------------------------------------- CLI glue
def register(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser(
        "analyze", help="analyse one run folder and write the Markdown report (no LLM by default)"
    )
    p.add_argument("--run-dir", required=True, type=Path, help="<root>/runs/<run id>")
    p.add_argument(
        "--out", required=True, type=Path, help="output directory (outside Git or data/)"
    )
    p.add_argument("--llm", choices=LLM_MODES, default="none", help="default: none")
    p.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    p.add_argument("--sanitizer-config", type=Path, default=DEFAULT_SANITIZER)
    p.add_argument(
        "--diff-source",
        choices=DIFF_SOURCES,
        default="none",
        help="github: read changed files and the test file at head through the GitHub API "
        "(QA_GITHUB_TOKEN). Default none (offline)",
    )
    p.add_argument("--base", help="base commit SHA of the change (40 hex); default: no base")
    p.add_argument(
        "--compare-base",
        type=Path,
        default=None,
        help="baseline run folder (<root>/runs/<run id>) to compare against (T-303, DEC-051)",
    )
    p.add_argument("--release-version", help="be-myagent release (required with --llm bemyagent)")
    p.set_defaults(func=_cmd_analyze)

    cp = subparsers.add_parser(
        "compare",
        help="compare a target run folder against an explicit baseline run folder (offline)",
    )
    cp.add_argument("--base-dir", required=True, type=Path, help="baseline <root>/runs/<run id>")
    cp.add_argument("--target-dir", required=True, type=Path, help="target <root>/runs/<run id>")
    cp.add_argument(
        "--out", required=True, type=Path, help="output directory (outside Git or data/)"
    )
    cp.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    cp.set_defaults(func=_cmd_compare)


def _err(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)


def _cmd_analyze(args: argparse.Namespace) -> int:
    try:
        return _analyze_command(args)
    except Exception as exc:  # REV-024 N-2: no traceback, no message (it may quote evidence)
        _err(f"unexpected error ({type(exc).__name__})")
        return 1


def _analyze_command(args: argparse.Namespace) -> int:
    try:
        if args.llm == "bemyagent":  # before the provider reads its settings
            _refuse_gt_real(args.run_dir)  # first: no key or address is read for GT-REAL
            _require_key_masking(args.sanitizer_config)
        provider = _provider(args.llm, args.release_version)
        with _closing(provider), _diff_source(args.diff_source, args.run_dir) as diff:
            result = analyze_run(
                args.run_dir,
                args.out,
                llm=args.llm,
                policy_path=args.policy,
                sanitizer_config=args.sanitizer_config,
                provider=provider,
                diff_source=diff,
                base=args.base,
                compare_base=args.compare_base,
            )
    except UsageError as exc:
        _err(str(exc))
        return 2
    except AnalyzeError as exc:
        _err(str(exc))
        return 1
    _print_summary(result.summary_line())
    return 0


def _cmd_compare(args: argparse.Namespace) -> int:
    try:
        return _compare_command(args)
    except Exception as exc:
        _err(f"unexpected error ({type(exc).__name__})")
        return 1


def _compare_command(args: argparse.Namespace) -> int:
    try:
        result = compare_run_dirs(
            args.base_dir,
            args.target_dir,
            args.out,
            policy_path=args.policy,
        )
    except UsageError as exc:
        _err(str(exc))
        return 2
    except AnalyzeError as exc:
        _err(str(exc))
        return 1
    _print_summary(result.summary_line())
    return 0


def _print_summary(line: str) -> None:
    """REV-026 R-4: the report is written, so printing its summary line cannot fail the run.
    Characters the console encoding cannot show are escaped (``backslashreplace``)."""
    stream = sys.stdout
    if stream is None:  # no console (pythonw): nothing to print to (REV-027 N-3)
        return
    try:
        encoding = getattr(stream, "encoding", None) or "utf-8"
        print(line.encode(encoding, errors="backslashreplace").decode(encoding), file=stream)
        stream.flush()
    except (OSError, ValueError, LookupError):  # closed or broken stdout, odd encoding
        try:
            print("warning: the summary line could not be printed", file=sys.stderr)
        except (OSError, ValueError):
            pass


@contextmanager
def _closing(provider: LLMProvider | None) -> Iterator[None]:
    """Closes the provider's HTTP client (be-myagent) when the run ends."""
    try:
        yield
    finally:
        close = getattr(provider, "close", None)
        if callable(close):
            close()


def _provider(mode: str, release_version: str | None) -> LLMProvider | None:
    if mode != "bemyagent" and release_version:
        raise UsageError("--release-version is only used with --llm bemyagent")
    if mode == "none":
        return None
    if mode == "fake":
        return FakeProvider(fake_answer, release_version="fake-cli")
    if not release_version:
        raise UsageError("--release-version is required with --llm bemyagent (AC-025)")
    try:
        return BeMyAgentProvider.from_env(release_version=release_version)
    except ProviderConfigError as exc:  # names the variables, never their values
        raise UsageError(str(exc)) from None


def _require_key_masking(sanitizer_config: Path) -> None:
    """REV-024 N-6 (T-109b N-3 rule): a live run masks the be-myagent key value."""
    try:
        names = load_secret_env_names(sanitizer_config)
    except (SanitizerConfigError, OSError):  # config errors may quote file content
        raise UsageError("--sanitizer-config could not be loaded") from None
    if KEY_ENV not in names:
        raise UsageError(f"--sanitizer-config must list {KEY_ENV} in [secret_env].names")


def _read_role(run_dir: Path) -> str | None:
    """The ROLE of a run folder, ``""`` when the file holds no known role, None when missing."""
    try:
        with (run_dir / ROLE_FILE).open("rb") as fh:
            data = fh.read(_ROLE_MAX_BYTES + 1)
    except OSError:  # missing, a folder, no permission
        return None
    try:
        role = data.decode("ascii").strip(" \t\r\n")
    except UnicodeDecodeError:
        return ""
    if len(data) > _ROLE_MAX_BYTES or role not in GT_REAL_ROLES | SENDABLE_ROLES:
        return ""
    return role


def _refuse_gt_real(run_dir: Path) -> None:
    """FU-011 (DEC-038 G): no live LLM request for a GT-REAL run. Fail closed: only a known
    sendable ROLE passes. The message names the run id and the reason, never a path or the
    file content."""
    run_id = _run_id_of(run_dir)
    role = _read_role(run_dir)
    prefix = f"run {run_id}: refusing --llm bemyagent"
    if role is None:
        raise UsageError(f"{prefix}: {ROLE_FILE} is missing or unreadable (fail closed, DEC-038 G)")
    if role == "":
        raise UsageError(f"{prefix}: {ROLE_FILE} holds no known role (fail closed, DEC-038 G)")
    if role in GT_REAL_ROLES:
        raise UsageError(
            f"{prefix}: GT-REAL test-split run (ROLE {role}); only the evaluation harness"
            " sends it (DEC-037, DEC-038 G)"
        )


class _NoDiff:
    def __enter__(self) -> None:
        return None

    def __exit__(self, *exc: object) -> None:
        return None


class _GitHubDiff:
    """GitHub DiffSource for the run's repository; the client is closed on exit."""

    def __init__(self, run_dir: Path) -> None:
        self._run_dir = run_dir
        self._client: GitHubClient | None = None

    def __enter__(self) -> DiffSource:
        repo = _peek_repo(self._run_dir)
        owner, _, name = repo.partition("/")
        try:
            self._client = GitHubClient.from_env()
        except GitHubError as exc:
            raise UsageError(str(exc)) from None
        try:
            return GitHubDiffSource(self._client, owner, name)
        except ValueError as exc:
            raise UsageError(str(exc)) from None

    def __exit__(self, *exc: object) -> None:
        if self._client is not None:
            self._client.close()


def _diff_source(mode: str, run_dir: Path) -> _NoDiff | _GitHubDiff:
    return _GitHubDiff(run_dir) if mode == "github" else _NoDiff()


def _peek_repo(run_dir: Path) -> str:
    """``owner/name`` of a run folder, for the GitHub DiffSource (read only)."""
    index_file = run_dir / INDEX_NAME
    try:
        if index_file.is_file():
            repo = CollectionIndex.model_validate_json(index_file.read_bytes()).repo
        else:
            meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
            m = _RUN_URL.match(str(meta.get("url", "")))
            repo = m.group(1) if m else None
    except (OSError, ValueError):
        repo = None
    if not repo:
        raise UsageError("--diff-source github needs the run's repository in its metadata")
    return repo


# ----------------------------------------------------------------------- fake provider
def fake_answer(payload: str) -> ProviderReply:
    """Script of the ``--llm fake`` provider (see ``FAKE_HYPOTHESIS``)."""
    refs = [item["ref"] for item in json.loads(payload).get("evidence", [])]
    return ok(
        {
            "category": "TO_INVESTIGATE",
            "hypothesis": FAKE_HYPOTHESIS,
            "evidence_refs": refs or ["E1"],
            "suspected_files": [],
            "confidence": "LOW",
            "next_check": FAKE_NEXT_CHECK,
            "insufficient_evidence": True,
        }
    )


# ---------------------------------------------------------------------------- run input
@dataclass(frozen=True)
class _LoadedRun:
    run_id: int
    index: CollectionIndex
    store: RawStore
    step_logs: Mapping[tuple[str, str], tuple[str, ...]]
    notes: tuple[str, ...]


def _run_id_of(run_dir: Path) -> int:
    if not run_dir.is_dir():
        raise UsageError(f"run folder not found: {run_dir}")
    if not run_dir.name.isdigit() or run_dir.name != str(int(run_dir.name)):
        raise UsageError(f"run folder name must be the run id: {run_dir.name!r}")
    if run_dir.parent.name != RUNS_DIR:
        raise UsageError(f"run folder must be <root>/{RUNS_DIR}/<run id>")
    if (
        not (run_dir / INDEX_NAME).is_file()
        and not (run_dir.parent.parent / MANIFEST_NAME).is_file()
    ):
        raise UsageError(
            f"not a run folder: no {INDEX_NAME} in it and no {MANIFEST_NAME} in its root"
        )
    return int(run_dir.name)


def _raw_store_error(exc: RawStoreError, fallback: str) -> AnalyzeError:
    """DEC-050 D1-(a): integrity failures name only the safe manifest path, never content."""
    if exc.rel is not None:
        return AnalyzeError(f"evidence integrity failed: {exc.rel}")
    return AnalyzeError(f"{fallback} ({type(exc).__name__})")


def _load_run(run_dir: Path, work: Path) -> _LoadedRun:
    run_id = _run_id_of(run_dir)
    root = run_dir.parent.parent
    notes: list[str] = []
    try:
        if (run_dir / INDEX_NAME).is_file():
            store = RawStore(root)
        elif (root / MANIFEST_NAME).is_file():
            store = RawStore(work)
            import_backup(root, store, run_ids=[run_id])  # verifies the whole manifest first
        else:
            raise UsageError(
                f"not a run folder: no {INDEX_NAME} in it and no {MANIFEST_NAME} in its root"
            )
        index = read_index(store, run_id)
    except BackupImportError as exc:
        raise AnalyzeError(f"backup import failed: {exc}") from None
    except RawStoreError as exc:
        raise _raw_store_error(exc, "run index unreadable") from None
    except (OSError, ValueError) as exc:
        raise AnalyzeError(f"run index unreadable ({type(exc).__name__})") from None
    if not index.attempts:
        raise AnalyzeError("run index lists no attempt")

    latest = max(index.attempts, key=lambda a: a.attempt)
    log = f"{run_prefix(run_id)}/log-attempt{latest.attempt}.txt"
    logs: Mapping[tuple[str, str], tuple[str, ...]]
    try:
        if store.exists(log):
            text = store.read_bytes(log).decode("utf-8", errors="replace")
            logs = parse_combined_log(text)
        else:
            # A collected run keeps GitHub's per-step zip members instead (FU-012).
            texts = _step_files(store, run_id, latest)
            logs = parse_step_logs(texts)
            if not texts:
                notes.append("step_logs_unavailable")
    except RawStoreError as exc:
        raise _raw_store_error(exc, "step log unreadable") from None
    except (OSError, ValueError) as exc:
        raise AnalyzeError(f"step log unreadable ({type(exc).__name__})") from None
    return _LoadedRun(run_id, index, store, logs, tuple(notes))


_STEP_FILE = re.compile(r"([0-9]{1,4})_[^/]*\.txt")


def _job_folder(name: str) -> str | None:
    """The folder of a job in the stored log bundle, or None when the name cannot be one.

    The collector stores the zip members through ``safe_relpath(sanitize=True)``, so the folder
    is the job name with the same replacements. A name that is a path (``/``, ``\\``) or a
    traversal segment (``..``) is refused: nothing is read for it.
    """
    if "/" in name or "\\" in name:
        return None
    try:
        return safe_relpath(name, sanitize=True)
    except UnsafeArchiveError:
        return None


def _step_files(store: RawStore, run_id: int, attempt: IndexAttempt) -> dict[tuple[str, str], str]:
    """Log text per (job, step) of the collected bundle ``logs/attempt-<n>/<job>/<n>_<step>.txt``.

    Job and step names are those of the collection index, so the keys are the ones the combined
    log gives (``parse_combined_log``) and the Classifier looks up. A file is matched to an
    indexed step by its job folder and step number (GitHub shortens and replaces characters of
    the step name in the file name); a file directly under the job folder with no indexed step,
    the job's ``system.txt``, the per-job files at the top and anything deeper are not read. If
    two files carry the same number, the first in name order is read (as the evaluation B2 does).
    """
    folder = f"{run_prefix(run_id)}/logs/attempt-{attempt.attempt}/"
    numbered: dict[tuple[str, str], str] = {}
    for member in store.list_prefix(folder):
        job_dir, sep, name = member[len(folder) :].partition("/")
        m = _STEP_FILE.fullmatch(name) if sep else None
        if m is not None:
            numbered.setdefault((job_dir, m.group(1)), member)
    texts: dict[tuple[str, str], str] = {}
    for job in attempt.jobs:
        job_dir = _job_folder(job.name)
        if job_dir is None:
            continue
        for step in job.steps:
            member = numbered.get((job_dir, str(step.number)))
            if member is not None and step.name:
                data = store.read_bytes(member)
                texts[(job.name, step.name)] = data.decode("utf-8", errors="replace")
    return texts


def _head_sha(index: CollectionIndex) -> str | None:
    shas = {a.head_sha for a in index.attempts}
    if len(shas) != 1:
        return None
    sha = next(iter(shas))
    return sha if _SHA.fullmatch(sha) else None


def _created_at(index: CollectionIndex) -> str | None:
    latest = max(index.attempts, key=lambda a: a.attempt)
    if latest.created_at:
        return latest.created_at
    for attempt in sorted(index.attempts, key=lambda a: a.attempt):
        if attempt.created_at:
            return attempt.created_at
    return None


def _load_run_index_only(run_dir: Path, work: Path) -> tuple[int, CollectionIndex, RawStore]:
    """Load only the verified index/store of a run folder (used by comparator; no step logs)."""
    run_id = _run_id_of(run_dir)
    root = run_dir.parent.parent
    try:
        if (run_dir / INDEX_NAME).is_file():
            store = RawStore(root)
        elif (root / MANIFEST_NAME).is_file():
            store = RawStore(work)
            import_backup(root, store, run_ids=[run_id])
        else:
            raise UsageError(
                f"not a run folder: no {INDEX_NAME} in it and no {MANIFEST_NAME} in its root"
            )
        index = read_index(store, run_id)
    except BackupImportError as exc:
        raise AnalyzeError(f"backup import failed: {exc}") from None
    except RawStoreError as exc:
        raise _raw_store_error(exc, "run index unreadable") from None
    except (OSError, ValueError) as exc:
        raise AnalyzeError(f"run index unreadable ({type(exc).__name__})") from None
    if not index.attempts:
        raise AnalyzeError("run index lists no attempt")
    return run_id, index, store


def _build_snapshot(
    run_id: int, index: CollectionIndex, store: RawStore, policy: Policy
) -> RunSnapshot:
    try:
        evidence = evidence_from_index(store, index)
        judged = judge(policy, evidence)
        cases = used_check_cases(policy, evidence)
        digest = input_digest(store.read_digests())
    except RawStoreError as exc:
        raise _raw_store_error(exc, "evidence unreadable") from None
    except OSError as exc:
        raise AnalyzeError(f"evidence unreadable ({type(exc).__name__})") from None
    ref = RunRef(
        run_id=run_id,
        repo=index.repo,
        head_sha=_head_sha(index),
        created_at=_created_at(index),
        policy_version=judged.verdict.policy_version,
        verdict=judged.verdict.verdict,
        input_digest=digest,
    )
    return RunSnapshot(ref=ref, judged=judged, cases_by_check=cases)


# ---------------------------------------------------------------------------- output
def _within(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


def _protected(out: Path) -> str | None:
    """Why ``out`` may not be written, or None."""
    resolved = out.resolve()
    if _PROTECTED_DIR in {part.lower() for part in resolved.parts}:
        return f"refusing to write under {_PROTECTED_DIR}/ (read-only ground truth)"
    for parent in (resolved, *resolved.parents):
        if (parent / ".git").exists():
            data = parent / "data"
            if resolved == data or data in resolved.parents:
                return None
            return "the output must be outside the Git work tree or under its data/ directory"
    return None


@dataclass
class CompareResult:
    comparison: RunComparison
    json_path: Path
    markdown_path: Path

    def summary_line(self) -> str:
        c = self.comparison
        return (
            f"compare {c.base.run_id} -> {c.target.run_id}:"
            f" comparison {c.comparison_verdict.value}"
            f" · gate {c.gate.gate_verdict.value}"
            f" (judge {c.gate.judge_verdict.value})"
            f" · json {self.json_path}"
        )


@dataclass
class AnalyzeResult:
    run_id: int
    judged: JudgeResult
    classification: Classification
    packs: dict[str, BuiltPack]
    analyses: dict[str, ClusterAnalysis]
    provider_calls: int
    report_path: Path
    summary: dict[str, object] = field(default_factory=dict)
    comparison: RunComparison | None = None

    def summary_line(self) -> str:
        s = self.summary
        gate = f" · gate {s['gate_verdict']}" if "gate_verdict" in s else ""
        return (
            f"run {self.run_id}: verdict {s['verdict']}{gate} · clusters {s['clusters']}"
            f" · LLM targets {s['llm_targets']} · provider calls {self.provider_calls}"
            f" · report {self.report_path}"
        )


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _append_jsonl(path: Path, records: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def _output_problem(out: Path, run_dir: Path) -> str | None:
    """Why ``out`` cannot hold this run's output, or None (REV-024 SF-2). Names paths only."""
    resolved = out.resolve()
    root = run_dir.resolve().parent.parent
    if _within(resolved, root):
        return "the output must not be the run folder's root or inside it (read only)"
    if resolved.exists():
        if not resolved.is_dir():
            return f"the output is not a folder: {out}"
        if any(resolved.iterdir()):
            return f"the output folder is not empty, use a new one: {out}"
    return None


def _fixed_point(sanitizer: Sanitizer, pack: EvidencePack) -> bool:
    again, _ = sanitizer.sanitize_pack(pack)
    return again.model_dump_json() == pack.model_dump_json()


def provider_call_count(analyses: Mapping[str, ClusterAnalysis]) -> int:
    """AC-015 count: every attempt the input guardrail did not block made one request
    (``guarded_send`` calls the provider exactly once for each of them; retries count)."""
    return sum(
        1
        for analysis in analyses.values()
        for record in analysis.attempts
        if record.outcome is not AnalysisOutcome.BLOCKED_BY_GUARDRAIL
    )


def _comparison_json_bytes(comparison: RunComparison) -> bytes:
    return (
        json.dumps(
            comparison.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")


def compare_run_dirs(
    base_dir: Path,
    target_dir: Path,
    out: Path,
    *,
    policy_path: Path = DEFAULT_POLICY,
) -> CompareResult:
    """Compare two run folders offline and write ``comparison.json`` and ``comparison.md``."""
    reason = _protected(out)
    if reason is not None:
        raise UsageError(reason)
    _run_id_of(base_dir)
    _run_id_of(target_dir)
    for run_dir in (base_dir, target_dir):
        reason = _output_problem(out, run_dir)
        if reason is not None:
            raise UsageError(reason)
    try:
        policy = load_policy(policy_path)
    except (PolicyError, OSError) as exc:
        raise UsageError(str(exc)) from None

    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out, prefix=".compare-") as work:
        work_path = Path(work)
        base_work = work_path / "base"
        target_work = work_path / "target"
        base_work.mkdir()
        target_work.mkdir()
        b_id, b_idx, b_store = _load_run_index_only(base_dir, base_work)
        t_id, t_idx, t_store = _load_run_index_only(target_dir, target_work)
        base_snap = _build_snapshot(b_id, b_idx, b_store, policy)
        target_snap = _build_snapshot(t_id, t_idx, t_store, policy)

    comparison = compare_runs(base_snap, target_snap)
    json_path = out / COMPARISON_JSON_FILE
    md_path = out / COMPARISON_MD_FILE
    json_path.write_bytes(_comparison_json_bytes(comparison))
    md_path.write_bytes(render_comparison(comparison).encode("utf-8"))
    return CompareResult(comparison=comparison, json_path=json_path, markdown_path=md_path)


# ------------------------------------------------------------------------------ pipeline
def analyze_run(
    run_dir: Path,
    out: Path,
    *,
    llm: str = "none",
    policy_path: Path = DEFAULT_POLICY,
    sanitizer_config: Path = DEFAULT_SANITIZER,
    provider: LLMProvider | None = None,
    diff_source: DiffSource | None = None,
    base: str | None = None,
    compare_base: Path | None = None,
    environ: Mapping[str, str] | None = None,
    clock: Callable[[], str] = _now,
    allow_gt_real: bool = False,
    limiter: CallLimiter | None = None,
) -> AnalyzeResult:
    """Run the pipeline on one run folder and write ``report.md``, ``summary.json`` and the logs.

    ``provider`` is required unless ``llm`` is ``none``, and ``llm="fake"`` takes a
    :class:`FakeProvider` (or a subclass) only; ``environ`` (default ``os.environ``) gives the
    Sanitizer the secret values to mask. With ``llm="bemyagent"`` a GT-REAL run (or a run
    without a known ROLE) is refused unless ``allow_gt_real`` is ``True`` (the bool itself, not
    just a true value); only the evaluation harness (T-207b) sets it, and the CLI never does
    (FU-011, DEC-038 G, REV-027). ``limiter`` (default: a new one) lets the evaluation harness
    share one :class:`CallLimiter` across runs (T-207b SF-1, SEC-002). Raises
    :class:`UsageError` or :class:`AnalyzeError`.
    """
    if llm not in LLM_MODES:
        raise UsageError(f"--llm must be one of {', '.join(LLM_MODES)}")
    if (llm == "none") != (provider is None):
        raise UsageError("a provider is used exactly when --llm is not none")
    # REV-027 B-1: a live provider under the mode name "fake" would skip the ROLE gate below.
    if llm == "fake" and not isinstance(provider, FakeProvider):
        raise UsageError("--llm fake uses the fake provider only")
    allow_gt_real = allow_gt_real is True  # REV-027 N-1: a setting string does not open it
    if base is not None and not _SHA.fullmatch(base):
        raise UsageError("--base must be a full commit SHA (40 lowercase hex)")
    reason = _protected(out)
    if reason is not None:
        raise UsageError(reason)
    _run_id_of(run_dir)  # usage errors before anything is written
    if compare_base is not None:
        _run_id_of(compare_base)
    if llm == "bemyagent" and not allow_gt_real:
        _refuse_gt_real(run_dir)
    reason = _output_problem(out, run_dir)
    if reason is not None:
        raise UsageError(reason)
    if compare_base is not None:
        reason = _output_problem(out, compare_base)
        if reason is not None:
            raise UsageError(reason)
    try:
        policy = load_policy(policy_path)
        sanitizer = Sanitizer.from_config(sanitizer_config, environ)
    except (PolicyError, SanitizerConfigError, OSError) as exc:
        raise UsageError(str(exc)) from None
    if llm == "bemyagent":
        _require_key_masking(sanitizer_config)

    out.mkdir(parents=True, exist_ok=True)
    comparison: RunComparison | None = None
    with tempfile.TemporaryDirectory(dir=out, prefix=".import-") as work:
        work_path = Path(work)
        target_work = work_path / "target"
        target_work.mkdir()
        loaded = _load_run(run_dir, target_work)
        try:
            evidence = evidence_from_index(loaded.store, loaded.index)
            judged = judge(policy, evidence)
            classification = classify(policy, evidence, judged, step_logs=loaded.step_logs)
            target_cases = used_check_cases(policy, evidence) if compare_base is not None else None
        except RawStoreError as exc:
            raise _raw_store_error(exc, "evidence unreadable") from None
        except OSError as exc:
            raise AnalyzeError(f"evidence unreadable ({type(exc).__name__})") from None
        # Snapshot of everything the verdict path decided; the LLM stage must not change it.
        # Taken before pack building so the AC-024 check also covers PackBuilder and the diff
        # source (REV-041 SF-1).
        decided = copy.deepcopy((judged, classification))

        head = _head_sha(loaded.index)
        change = ChangeRange(base=base, head=head) if head is not None else None
        builder = PackBuilder(policy, sanitizer, diff_source=diff_source)
        packs: dict[str, BuiltPack] = {}
        numbers = {c.cluster_key: n for n, c in enumerate(classification.clusters, start=1)}
        for cluster in classification.llm_targets:
            try:
                packs[cluster.cluster_key] = builder.build(
                    cluster,
                    evidence=evidence,
                    judged=judged,
                    change=change,
                    step_logs=loaded.step_logs,
                )
            except PackBuildError as exc:
                raise AnalyzeError(f"pack for C{numbers[cluster.cluster_key]}: {exc}") from None
            except RawStoreError as exc:
                raise _raw_store_error(exc, "evidence unreadable") from None
        digest = input_digest(loaded.store.read_digests())

        if compare_base is not None:
            assert target_cases is not None
            base_work = work_path / ".compare-base"
            base_work.mkdir()
            b_id, b_idx, b_store = _load_run_index_only(compare_base, base_work)
            base_snap = _build_snapshot(b_id, b_idx, b_store, policy)
            target_ref = RunRef(
                run_id=loaded.run_id,
                repo=loaded.index.repo,
                head_sha=head,
                created_at=_created_at(loaded.index),
                policy_version=judged.verdict.policy_version,
                verdict=judged.verdict.verdict,
                input_digest=digest,
            )
            target_snap = RunSnapshot(
                ref=target_ref,
                judged=judged,
                cases_by_check=target_cases,
            )
            comparison = compare_runs(base_snap, target_snap)
        decided_comparison = copy.deepcopy(comparison)

    log_dir = out / LOG_DIR
    pack_records = []
    for key, built in packs.items():
        dumped = built.pack.model_dump_json()
        pack_records.append(
            {
                "recorded_at": clock(),
                "run_id": loaded.run_id,
                "cluster": f"C{numbers[key]}",
                "cluster_key": key,
                "pack_sha256": _sha256(dumped),
                "pack_size_chars": built.size_chars,
                "mask_count": built.mask_report.mask_count,
                "mask_counts": dict(built.mask_report.mask_counts),
                "reductions": len(built.reductions),
                "notes": list(built.notes),
                "sanitizer_fixed_point": _fixed_point(sanitizer, built.pack),
            }
        )
    _append_jsonl(log_dir / PACK_LOG_FILE, pack_records)

    analyses: dict[str, ClusterAnalysis] = {}
    calls = 0
    if provider is not None:
        analyzer = TriageAnalyzer(
            provider,
            validator=None,
            sanitizer_config=sanitizer_config,
            limiter=limiter if limiter is not None else CallLimiter(),
            log_dir=log_dir,
            environ=environ,
        )
        for cluster in classification.llm_targets:
            analyses[cluster.cluster_key] = analyzer.analyze(
                packs[cluster.cluster_key].pack,
                run_id=str(loaded.run_id),
                cluster_ref=cluster.cluster_key,
            )
        calls = provider_call_count(analyses)  # AC-015

    # AC-024: never reached by design
    if (judged, classification) != decided or comparison != decided_comparison:
        raise AnalyzeError("the verdict path changed during the LLM stage; no report written")

    index = loaded.index
    links = SourceLinks(index.repo, head) if index.repo and head else None
    report = render_report(
        judged,
        classification,
        run_id=loaded.run_id,
        packs={k: b.pack for k, b in packs.items()},
        analyses=analyses,
        source_links=links,
        pack_notes={k: b.notes for k, b in packs.items()},
        classify_version=classify_rules.RULE_VERSION,
        comparison=comparison,
    )
    report_path = out / REPORT_FILE
    report_path.write_bytes(report.encode("utf-8"))
    if comparison is not None:
        (out / COMPARISON_JSON_FILE).write_bytes(_comparison_json_bytes(comparison))

    summary: dict[str, object] = {
        "run_id": loaded.run_id,
        "source": index.source,
        "verdict": judged.verdict.verdict.value,
        "policy_version": judged.verdict.policy_version,
        "judge_version": judged.verdict.rule_version,
        "classify_version": classify_rules.RULE_VERSION,
        "report_format": REPORT_FORMAT,
        "llm": llm,
        "release_version": provider.release_version if provider is not None else None,
        "checks": {c.check_id: c.status.value for c in judged.checks},
        "clusters": len(classification.clusters),
        "rule_decided": len(classification.rule_decided),
        "llm_targets": len(classification.llm_targets),
        "packs": len(packs),
        "analysed": sum(1 for a in analyses.values() if a.attempts),
        "provider_calls": calls,
        "outcomes": {
            f"C{numbers[k]}": (a.outcome.value if a.outcome is not None else a.skipped_reason)
            for k, a in analyses.items()
        },
        "notes": list(loaded.notes),
        "input_digest": digest,
        "report_sha256": _sha256(report),
    }
    if comparison is not None:
        summary["comparison_rule_version"] = comparison.rule_version
        summary["comparison_verdict"] = comparison.comparison_verdict.value
        summary["gate_verdict"] = comparison.gate.gate_verdict.value
        summary["compare_base_run_id"] = comparison.base.run_id
        summary["compare_base_input_digest"] = comparison.base.input_digest
        summary["comparison_counts"] = {k.value: v for k, v in comparison.counts.items()}
        summary["comparison_reasons"] = list(comparison.reasons)
        summary["gate_reasons"] = list(comparison.gate.reasons)
        summary["gate_warning"] = comparison.gate.warning
    (out / SUMMARY_FILE).write_bytes(
        (json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    )
    return AnalyzeResult(
        run_id=loaded.run_id,
        judged=judged,
        classification=classification,
        packs=packs,
        analyses=analyses,
        provider_calls=calls,
        report_path=report_path,
        summary=summary,
        comparison=comparison,
    )
