"""Evaluation runner (T-207b): frozen split x conditions x repeats -> predictions + raw output.

``run_evaluation`` is the library entry point; ``qa-agent eval run`` (``eval/cli.py``) wires
the real GitHub client and provider into it. The predictions follow the ``records.py`` contract
and are scored by ``qa-agent eval score`` (AC-032).

Order (nothing is sent before step 6):

1. arguments; the frozen dataset (``load_dataset``, done by the caller) and the split's cases;
   every label ``run_ref`` parsed (``runs.py``).
2. **split gate** (``split_gate``, FU-011 handoff, REV-027/029). ``--split dev``: every case must
   be an INJ dev case whose run is a collected lab run (``collection.json`` from GitHub) that no
   test-split or GT-REAL label uses, outside the backup, with no GT-REAL ``ROLE.txt``; one
   violation refuses the whole run. ``--split test`` with ``--llm bemyagent`` needs
   ``--confirm-test-split SEND-TEST-SPLIT:<release-version>``. Only runs that passed this gate
   get ``analyze_run(allow_gt_real=True)``, and only with ``llm="bemyagent"``.
3. the output folder (new or empty, not in a store, not in the Git tree except ``data/``).
4. the change source and the provider are created (the key is read only now). ``llm="fake"``
   takes a :class:`FakeProvider` only, for B2 as for B3 (REV-029 RC-2); live sending is
   ``llm="bemyagent"`` only.
5. **prepare** (no LLM): per run, base and diff (DEC-038 A), ``analyze_run(llm="none")`` with the
   same base and diff as B3 (``prepare/<run id>/``), case -> cluster mapping, B2 packs. A case
   that cannot be mapped, or a B2 pack that cannot be built, stops the run here.
6. B-CI and B1 rows; then for each repeat B2 (one call per LLM-routed case) and B3
   (``analyze_run`` with the provider, per run), in that order, sequentially.

Not sent (DEC-041): an LLM-routed case of a run without base or diff gets
``not_sent=NO_BASE_DIFF`` on its rows of every condition of this invocation (when the change
source was consulted); a cluster the per-run limit skipped gets ``RUN_CLUSTER_LIMIT``.

Output folder::

    run.json            run record (conditions, split, repeats, provider, label/split sha256,
                        start/end, gate, per-run base, per-case route, call plan and counts)
    predictions.jsonl   Prediction rows (canonical JSONL), written when every repeat finished
    calls.jsonl         one line per LLM analysis, in call order
    prepare/<run id>/   analyze_run(llm="none") output: report, summary, pack-build log
    raw/B3/r<k>/<run id>/          analyze_run output (report, summary, transmission audit,
                                   analysis log, pack-build log) and packs/C<n>.json
    raw/B2/r<k>/<case id>/         logs/ (transmission audit, analysis log) and pack.json

``packs/*.json`` and ``pack.json`` are envelopes (run id, split, condition) around the sent pack,
so ``qa-agent llm call --pack`` refuses them as Evidence Packs (BL-032).
"""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from qa_agent.collect.collector import INDEX_NAME, CollectionIndex
from qa_agent.collect.diff_source import DiffSource
from qa_agent.domain.models import (
    AnalysisOutcome,
    Category,
    CheckStatus,
    EvidencePack,
    Verdict,
)
from qa_agent.eval.b2 import B2Pack, B2PackError, build_b2_pack
from qa_agent.eval.changes import BaseResult, ChangeSource
from qa_agent.eval.dataset import SPLITS, Dataset, LabelRecord, file_sha256
from qa_agent.eval.records import NO_BASE_DIFF, RUN_CLUSTER_LIMIT, Prediction, render_predictions
from qa_agent.eval.runs import (
    STORE_ARCHIVE,
    STORE_LAB,
    RunFacts,
    RunRef,
    RunRefError,
    load_facts,
    parse_run_ref,
    read_role,
    run_dir_of,
    run_kind,
)
from qa_agent.guardrails.sanitizer import Sanitizer, SanitizerConfigError, load_secret_env_names
from qa_agent.llm import CallLimiter, ClusterAnalysis, FakeProvider, LLMProvider, TriageAnalyzer
from qa_agent.llm.bemyagent import KEY_ENV
from qa_agent.report.cli import (
    DEFAULT_POLICY,
    DEFAULT_SANITIZER,
    GT_REAL_ROLES,
    LLM_MODES,
    SENDABLE_ROLES,
    AnalyzeError,
    AnalyzeResult,
    UsageError,
    analyze_run,
    provider_call_count,
)
from qa_agent.rules.classify import FailureCluster

RUNNER_VERSION = "1"
RECORD_SCHEMA = "eval-run-1"
RUN_CONDITIONS = ("B-CI", "B1", "B2", "B3")
LLM_CONDITIONS = frozenset({"B2", "B3"})
MAX_REPEATS = 10
RECORD_FILE = "run.json"
PREDICTIONS_FILE = "predictions.jsonl"
CALLS_FILE = "calls.jsonl"
PREPARE_DIR = "prepare"
RAW_DIR = "raw"
PACK_ENVELOPE = "qa-agent-eval-pack-1"
CONFIRM_PREFIX = "SEND-TEST-SPLIT:"
CHECK_KEY_PREFIX = "check::"
NO_BASE_DIFF_SHARE = "no_base_diff_share"  # run.json: DEC-041 re-review check (REV-033 N-4)
_PROTECTED_DIR = "evidence-archive"
# B-CI (EVALUATION_PLAN §3): the run conclusion as it is. Only "success" reads as PASS.
_CI_FAIL = frozenset({"failure", "timed_out", "startup_failure"})
_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class RunnerUsageError(Exception):
    """Bad arguments, dataset or environment (exit 2). Nothing is written, nothing is sent."""


class GateError(RunnerUsageError):
    """The split gate refused the run (exit 2): no provider, no request, no output folder."""


class RunnerError(Exception):
    """The evaluation could not finish (exit 1). The output folder keeps what was done."""


# ------------------------------------------------------------------------------ config
@dataclass(frozen=True)
class RunConfig:
    split: str
    conditions: tuple[str, ...]
    out: Path
    stores: Mapping[str, Path]
    repeats: int = 3
    llm: str = "none"
    release_version: str | None = None  # required with llm="bemyagent" (confirmation, record)
    model_label: str | None = None  # model name as the platform shows it (recorded only)
    confirm_test_split: str | None = None
    policy_path: Path = DEFAULT_POLICY
    sanitizer_config: Path = DEFAULT_SANITIZER
    environ: Mapping[str, str] | None = None
    labels_file: str = "gt-v1.jsonl"
    splits_file: str = "splits-v1.json"


@dataclass(frozen=True)
class GateResult:
    split: str
    allow_gt_real_runs: frozenset[int]  # analyze_run(allow_gt_real=True) only for these
    confirmation: str | None


@dataclass(frozen=True)
class CaseMatch:
    route: str  # "RULE" (rule decided or check key) or "LLM" (no rule decided the cluster)
    cluster: FailureCluster | None
    matched_clusters: int
    category: Category | None  # the rule category; None when the route is LLM


@dataclass
class PreparedRun:
    facts: RunFacts
    base: BaseResult | None  # None: the change source was not consulted
    diff_ok: bool
    diff_reason: str | None
    changed_files_count: int | None
    diff: DiffSource | None
    result: AnalyzeResult
    numbers: dict[str, int] = field(default_factory=dict)  # cluster_key -> C<n>

    @property
    def sendable(self) -> bool:
        return self.base is not None and self.base.base is not None and self.diff_ok


@dataclass
class RunOutcome:
    out: Path
    record: dict[str, Any]
    predictions: list[Prediction]
    provider_calls: int


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# -------------------------------------------------------------------------- entry point
def run_evaluation(
    dataset: Dataset,
    config: RunConfig,
    *,
    provider_factory: Callable[[], LLMProvider] | None = None,
    changes_factory: Callable[[], ChangeSource] | None = None,
    clock: Callable[[], str] = _now,
) -> RunOutcome:
    """Run the conditions on one split. Raises :class:`RunnerUsageError` (incl.
    :class:`GateError`) before anything is created, :class:`RunnerError` afterwards."""
    conditions = _validate(config, provider_factory, changes_factory)
    cases = dataset.cases(config.split)
    if not cases:
        raise RunnerUsageError(f"split {config.split!r} has no cases")
    refs = _parse_refs(dataset)
    run_dirs = {c.case_id: _run_dir(refs[c.case_id], config.stores) for c in cases}
    gate = split_gate(dataset, config, cases, refs, run_dirs)
    problem = _output_problem(config.out, config.stores)
    if problem is not None:
        raise RunnerUsageError(problem)
    sanitizer = _sanitizer(config) if "B2" in conditions else None
    if config.llm == "bemyagent":
        _require_key_masking(config.sanitizer_config)

    changes = changes_factory() if changes_factory is not None else None
    provider = provider_factory() if provider_factory is not None else None
    if provider is not None:
        _check_provider(config, provider)
    # SF-1 (SEC-002, AC-040): one limiter for every B2 analyzer and every B3 analyze_run, so the
    # per-minute cap holds for the whole evaluation, not per case or per run.
    limiter = CallLimiter() if provider is not None else None

    out = config.out
    out.mkdir(parents=True, exist_ok=True)
    record = _new_record(dataset, config, conditions, gate, provider, changes, clock())
    _write_record(out, record)
    try:
        outcome = _execute(
            dataset,
            config,
            conditions,
            cases,
            refs,
            run_dirs,
            gate,
            sanitizer,
            changes,
            provider,
            limiter,
            record,
            clock,
        )
    except (RunnerError, RunRefError, AnalyzeError, UsageError, B2PackError) as exc:
        record.update(status="failed", ended_at=clock(), error=_safe_error(exc))
        _write_record(out, record)
        raise RunnerError(_safe_error(exc)) from None
    except Exception as exc:  # unexpected: type name only (it may quote evidence)
        record.update(status="failed", ended_at=clock(), error=type(exc).__name__)
        _write_record(out, record)
        raise
    return outcome


def _safe_error(exc: Exception) -> str:
    if isinstance(exc, RunnerError | RunRefError):
        return str(exc)
    return f"{type(exc).__name__}: {exc}"  # analyze/B2 messages never quote evidence


# ---------------------------------------------------------------------------- validation
def _validate(
    config: RunConfig,
    provider_factory: Callable[[], LLMProvider] | None,
    changes_factory: Callable[[], ChangeSource] | None,
) -> tuple[str, ...]:
    if config.split not in SPLITS:
        raise RunnerUsageError(f"--split must be one of {', '.join(SPLITS)}")
    unknown = [c for c in config.conditions if c not in RUN_CONDITIONS]
    if not config.conditions or unknown:
        raise RunnerUsageError(f"--condition must be among {', '.join(RUN_CONDITIONS)}")
    conditions = tuple(c for c in RUN_CONDITIONS if c in config.conditions)
    if type(config.repeats) is not int or not 1 <= config.repeats <= MAX_REPEATS:
        raise RunnerUsageError(f"--repeats must be an integer from 1 to {MAX_REPEATS}")
    if config.llm not in LLM_MODES:
        raise RunnerUsageError(f"--llm must be one of {', '.join(LLM_MODES)}")
    wants_llm = bool(LLM_CONDITIONS & set(conditions))
    if wants_llm and config.llm == "none":
        raise RunnerUsageError("B2 and B3 need --llm fake or --llm bemyagent")
    if not wants_llm and config.llm != "none":
        raise RunnerUsageError("--llm is only used with B2 or B3")
    if (config.llm == "none") != (provider_factory is None):
        raise RunnerUsageError("a provider is used exactly when --llm is not none")
    if wants_llm and changes_factory is None:
        raise RunnerUsageError(
            "B2 and B3 need --diff-source github: a pack without base and diff is never sent"
            " (DEC-038 B)"
        )
    if config.llm == "bemyagent" and not config.release_version:
        raise RunnerUsageError("--release-version is required with --llm bemyagent (AC-025)")
    if config.llm != "bemyagent" and config.release_version:
        raise RunnerUsageError("--release-version is only used with --llm bemyagent")
    if config.confirm_test_split is not None and not (
        config.split == "test" and config.llm == "bemyagent"
    ):
        raise RunnerUsageError(
            "--confirm-test-split is only used with --split test --llm bemyagent"
        )
    for name in (STORE_ARCHIVE, STORE_LAB):
        if name not in config.stores:
            raise RunnerUsageError(f"no folder given for the {name!r} store")
    return conditions


def _parse_refs(dataset: Dataset) -> dict[str, RunRef]:
    refs: dict[str, RunRef] = {}
    problems: list[str] = []
    for label in dataset.labels:
        try:
            refs[label.case_id] = parse_run_ref(label.run_ref)
        except RunRefError as exc:
            problems.append(f"{label.case_id}: {exc}")
    if problems:
        raise RunnerUsageError("labels with an unusable run_ref: " + "; ".join(problems))
    by_run: dict[int, set[str]] = {}
    for ref in refs.values():
        by_run.setdefault(ref.run_id, set()).add(ref.text)
    clash = sorted(str(run) for run, texts in by_run.items() if len(texts) > 1)
    if clash:
        raise RunnerUsageError(f"runs named with different run_ref text: {clash}")
    return refs


def _run_dir(ref: RunRef, stores: Mapping[str, Path]) -> Path:
    return run_dir_of(ref, stores)


def _sanitizer(config: RunConfig) -> Sanitizer:
    try:
        return Sanitizer.from_config(config.sanitizer_config, config.environ)
    except (SanitizerConfigError, OSError):  # config errors may quote file content
        raise RunnerUsageError("--sanitizer-config could not be loaded") from None


def _require_key_masking(sanitizer_config: Path) -> None:
    """The same rule as ``qa-agent analyze``/``llm call``: a live run masks the key value."""
    try:
        names = load_secret_env_names(sanitizer_config)
    except (SanitizerConfigError, OSError):
        raise RunnerUsageError("--sanitizer-config could not be loaded") from None
    if KEY_ENV not in names:
        raise RunnerUsageError(f"--sanitizer-config must list {KEY_ENV} in [secret_env].names")


def _check_provider(config: RunConfig, provider: LLMProvider) -> None:
    # REV-029 RC-2: B2 bypasses analyze_run, so its own check keeps "fake" fake.
    if config.llm == "fake" and not isinstance(provider, FakeProvider):
        raise RunnerUsageError("--llm fake uses the fake provider only")
    if config.llm == "bemyagent" and provider.release_version != config.release_version:
        raise RunnerUsageError("the provider's release is not --release-version")


# -------------------------------------------------------------------------------- gate
def split_gate(
    dataset: Dataset,
    config: RunConfig,
    cases: Sequence[LabelRecord],
    refs: Mapping[str, RunRef],
    run_dirs: Mapping[str, Path],
) -> GateResult:
    """FU-011 handoff: refuse before any provider exists. Fail closed on anything unexpected.

    Messages name case ids and reasons only (no path, no file content)."""
    if config.split == "dev":
        other_runs = {
            refs[label.case_id].run_id
            for label in dataset.labels
            if dataset.split_of[label.case_id] != "dev" or label.source == "REAL"
        }
        archive = config.stores[STORE_ARCHIVE].resolve()
        problems = []
        for label in cases:
            why = _dev_problem(
                dataset, label, refs[label.case_id], run_dirs[label.case_id], other_runs, archive
            )
            if why is not None:
                problems.append(f"{label.case_id}: {why}")
        if problems:
            raise GateError(
                "dev split gate refused the run, nothing was sent: " + "; ".join(problems)
            )
        approved = (
            frozenset(refs[c.case_id].run_id for c in cases)
            if config.llm == "bemyagent"
            else frozenset()
        )
        return GateResult("dev", approved, None)
    if config.llm != "bemyagent":  # B-CI, B1 or fake: nothing leaves the machine
        return GateResult("test", frozenset(), None)
    expected = f"{CONFIRM_PREFIX}{config.release_version}"
    if config.confirm_test_split != expected:
        raise GateError(
            "--split test with --llm bemyagent sends the test split (GT-REAL included) to the"
            " model; it needs --confirm-test-split SEND-TEST-SPLIT:<release-version> naming the"
            " frozen release (DEC-037). Nothing was sent"
        )
    return GateResult("test", frozenset(refs[c.case_id].run_id for c in cases), expected)


def _dev_problem(
    dataset: Dataset,
    label: LabelRecord,
    ref: RunRef,
    run_dir: Path,
    other_runs: set[int],
    archive: Path,
) -> str | None:
    if dataset.split_of[label.case_id] != "dev":
        return "not a dev-split case"
    if label.source != "INJ":
        return "GT-REAL case"
    if ref.store != STORE_LAB:
        return "run_ref names the GT-REAL backup store"
    if ref.run_id in other_runs:
        return "its run is also a test-split or GT-REAL run"
    resolved = run_dir.resolve()
    if resolved == archive or archive in resolved.parents:
        return "its run folder is inside the GT-REAL backup"
    if run_kind(run_dir) != "collected":
        return "its run folder is not a collected run (no collection.json)"
    try:
        index = CollectionIndex.model_validate_json((run_dir / INDEX_NAME).read_bytes())
    except (OSError, ValueError):
        return "its run index is unreadable"
    if index.source != "github" or index.run_id != ref.run_id:
        return "its run index is not a GitHub collection of this run"
    role = read_role(run_dir)
    if role is not None and role not in SENDABLE_ROLES:
        shown = role if role in GT_REAL_ROLES else "unknown"
        return f"its run folder has ROLE {shown}"
    return None


# ------------------------------------------------------------------------------ output
def _within(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


def _output_problem(out: Path, stores: Mapping[str, Path]) -> str | None:
    """Why ``out`` cannot hold this run, or None. Names paths given by the user only."""
    resolved = out.resolve()
    if _PROTECTED_DIR in {part.lower() for part in resolved.parts}:
        return f"refusing to write under {_PROTECTED_DIR}/ (read-only ground truth)"
    for name, root in stores.items():
        if _within(resolved, root.resolve()) or _within(root.resolve(), resolved):
            return f"the output must not be the {name!r} store, inside it or around it"
    for parent in (resolved, *resolved.parents):
        if (parent / ".git").exists():
            data = parent / "data"
            if not (resolved == data or data in resolved.parents):
                return "the output must be outside the Git work tree or under its data/ directory"
            break
    if resolved.exists():
        if not resolved.is_dir():
            return f"the output is not a folder: {out}"
        if any(resolved.iterdir()):
            return f"the output folder is not empty, use a new one: {out}"
    return None


def _write_record(out: Path, record: Mapping[str, Any]) -> None:
    text = json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    tmp = out / (RECORD_FILE + ".tmp")
    tmp.write_bytes(text.encode("utf-8"))
    tmp.replace(out / RECORD_FILE)


def _append_jsonl(path: Path, row: Mapping[str, Any]) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _new_record(
    dataset: Dataset,
    config: RunConfig,
    conditions: tuple[str, ...],
    gate: GateResult,
    provider: LLMProvider | None,
    changes: ChangeSource | None,
    started: str,
) -> dict[str, Any]:
    return {
        "schema": RECORD_SCHEMA,
        "runner_version": RUNNER_VERSION,
        "status": "running",
        "started_at": started,
        "ended_at": None,
        "split": config.split,
        "conditions": list(conditions),
        "repeats": {c: (config.repeats if c in LLM_CONDITIONS else 1) for c in conditions},
        "llm": config.llm,
        "provider": None
        if provider is None
        else {
            "name": provider.name,
            "release_version": provider.release_version,
            "prompt_version": provider.prompt_version,
            "model": config.model_label,
        },
        "labels_file": config.labels_file,
        "labels_sha256": dataset.labels_sha256,
        "splits_file": config.splits_file,
        "splits_sha256": dataset.splits_sha256,
        "policy_sha256": _file_sha(config.policy_path),
        "sanitizer_config_sha256": _file_sha(config.sanitizer_config),
        "base_diff_checked": changes is not None,
        "gate": {
            "split": gate.split,
            "allow_gt_real_runs": sorted(gate.allow_gt_real_runs),
            "test_split_confirmation": gate.confirmation,
        },
    }


def _file_sha(path: Path) -> str | None:
    try:
        return file_sha256(path)
    except Exception:  # recorded only; analyze_run reports a real problem
        return None


# ------------------------------------------------------------------------------- execute
def _execute(
    dataset: Dataset,
    config: RunConfig,
    conditions: tuple[str, ...],
    cases: Sequence[LabelRecord],
    refs: Mapping[str, RunRef],
    run_dirs: Mapping[str, Path],
    gate: GateResult,
    sanitizer: Sanitizer | None,
    changes: ChangeSource | None,
    provider: LLMProvider | None,
    limiter: CallLimiter | None,
    record: dict[str, Any],
    clock: Callable[[], str],
) -> RunOutcome:
    out = config.out
    prepared = _prepare(config, cases, refs, run_dirs, changes, out)
    matches = _map_cases(cases, refs, prepared)
    no_base = {
        c.case_id
        for c in cases
        if changes is not None
        and matches[c.case_id].route == "LLM"
        and not prepared[refs[c.case_id].run_id].sendable
    }
    b2_packs = _b2_packs(cases, refs, prepared, matches, no_base, sanitizer, conditions)
    record["runs"] = [_run_entry(p) for _, p in sorted(prepared.items())]
    record["cases"] = [
        _case_entry(c, refs[c.case_id], matches[c.case_id], prepared, no_base) for c in cases
    ]
    record["plan"] = _plan(conditions, config.repeats, cases, refs, prepared, matches, no_base)
    record["not_sent"] = {NO_BASE_DIFF: sorted(no_base), RUN_CLUSTER_LIMIT: {}}
    if changes is not None:
        record[NO_BASE_DIFF_SHARE] = _no_base_share(cases, matches, no_base)
    _write_record(out, record)

    rows: list[Prediction] = []
    if "B-CI" in conditions:
        rows += [_ci_row(c, prepared[refs[c.case_id].run_id], c.case_id in no_base) for c in cases]
    if "B1" in conditions:
        rows += [
            _b1_row(c, matches[c.case_id], prepared[refs[c.case_id].run_id], c.case_id in no_base)
            for c in cases
        ]
    calls = _Calls(out / CALLS_FILE)
    limit_cases: dict[str, list[str]] = {}
    for repeat in range(1, config.repeats + 1) if LLM_CONDITIONS & set(conditions) else ():
        assert provider is not None and limiter is not None
        if "B2" in conditions:
            rows += _run_b2(
                config,
                cases,
                refs,
                prepared,
                matches,
                no_base,
                b2_packs,
                provider,
                limiter,
                repeat,
                calls,
                gate,
            )
        if "B3" in conditions:
            b3_rows = _run_b3(
                config,
                cases,
                refs,
                prepared,
                matches,
                no_base,
                provider,
                limiter,
                repeat,
                calls,
                gate,
            )
            limited = sorted(r.case_id for r in b3_rows if r.not_sent == RUN_CLUSTER_LIMIT)
            if limited:
                limit_cases[f"B3 r{repeat}"] = limited
            rows += b3_rows
    order = {c: i for i, c in enumerate(RUN_CONDITIONS)}
    rows.sort(key=lambda p: (order[p.condition], p.repeat, p.case_id))
    text = render_predictions(rows)
    (out / PREDICTIONS_FILE).write_bytes(text.encode("utf-8"))
    record.update(
        status="completed",
        ended_at=clock(),
        predictions_file=PREDICTIONS_FILE,
        predictions_sha256=file_sha256(out / PREDICTIONS_FILE),
        predictions_rows=len(rows),
        provider_calls=calls.provider_calls,
        analyses=calls.seq,
    )
    record["not_sent"][RUN_CLUSTER_LIMIT] = limit_cases
    _write_record(out, record)
    return RunOutcome(out, record, rows, calls.provider_calls)


# ------------------------------------------------------------------------------- prepare
def _prepare(
    config: RunConfig,
    cases: Sequence[LabelRecord],
    refs: Mapping[str, RunRef],
    run_dirs: Mapping[str, Path],
    changes: ChangeSource | None,
    out: Path,
) -> dict[int, PreparedRun]:
    prepared: dict[int, PreparedRun] = {}
    for case in sorted(cases, key=lambda c: refs[c.case_id].run_id):
        ref = refs[case.case_id]
        if ref.run_id in prepared:
            continue
        with tempfile.TemporaryDirectory(prefix="qa-eval-") as work:
            facts = load_facts(ref, run_dirs[case.case_id], Path(work))
        base, diff, diff_ok, reason, count = _change(changes, facts)
        sendable = base is not None and base.base is not None and diff_ok
        result = analyze_run(
            facts.run_dir,
            out / PREPARE_DIR / str(ref.run_id),
            llm="none",
            policy_path=config.policy_path,
            sanitizer_config=config.sanitizer_config,
            diff_source=diff if sendable else None,
            base=base.base if sendable and base is not None else None,
            environ=config.environ,
        )
        numbers = {c.cluster_key: n for n, c in enumerate(result.classification.clusters, 1)}
        prepared[ref.run_id] = PreparedRun(
            facts, base, diff_ok, reason, count, diff if sendable else None, result, numbers
        )
    return prepared


def _change(
    changes: ChangeSource | None, facts: RunFacts
) -> tuple[BaseResult | None, DiffSource | None, bool, str | None, int | None]:
    """(base, diff source, diff obtained, why not, changed file count) of one run."""
    if changes is None:
        return None, None, False, "change_source_not_used", None
    base = changes.base_for(facts)
    if base.base is None:
        return base, None, False, base.reason, None
    head, repo = facts.head_sha, facts.index.repo
    if head is None or not repo:
        return base, None, False, "no_head_or_repository", None
    diff = changes.diff_source(repo)
    try:
        changed = diff.changed_files(base.base, head)
    except Exception as exc:  # GitHub text never reaches the record
        return base, diff, False, f"diff_error:{type(exc).__name__}", None
    return base, diff, True, None, len(changed)


def map_case(label: LabelRecord, result: AnalyzeResult) -> CaseMatch:
    """Case -> cluster by the label ``test_key`` (T-207b ④). ``check::<check_id>``: a case with
    no failed test; the check's status decides (NOT_RUN -> NOT_RUN, else TO_INVESTIGATE)."""
    key = label.test_key
    if key.startswith(CHECK_KEY_PREFIX):
        check_id = key[len(CHECK_KEY_PREFIX) :]
        status = {c.check_id: c.status for c in result.judged.checks}.get(check_id)
        if status is None:
            raise RunnerError(f"{label.case_id}: test_key names an unknown check")
        category = Category.NOT_RUN if status is CheckStatus.NOT_RUN else Category.TO_INVESTIGATE
        return CaseMatch("RULE", None, 0, category)
    matches = [c for c in result.classification.clusters if c.test_key == key]
    if not matches:
        raise RunnerError(f"{label.case_id}: no failure cluster of its run has the label test_key")
    cluster = matches[0]  # classification order: test failures, flaky, steps
    if cluster.category is None:
        return CaseMatch("LLM", cluster, len(matches), None)
    return CaseMatch("RULE", cluster, len(matches), cluster.category)


def _map_cases(
    cases: Sequence[LabelRecord],
    refs: Mapping[str, RunRef],
    prepared: Mapping[int, PreparedRun],
) -> dict[str, CaseMatch]:
    matches: dict[str, CaseMatch] = {}
    problems: list[str] = []
    for case in cases:
        try:
            matches[case.case_id] = map_case(case, prepared[refs[case.case_id].run_id].result)
        except RunnerError as exc:
            problems.append(str(exc))
    if problems:
        raise RunnerError("cases that cannot be matched (nothing was sent): " + "; ".join(problems))
    return matches


def _b2_packs(
    cases: Sequence[LabelRecord],
    refs: Mapping[str, RunRef],
    prepared: Mapping[int, PreparedRun],
    matches: Mapping[str, CaseMatch],
    no_base: set[str],
    sanitizer: Sanitizer | None,
    conditions: tuple[str, ...],
) -> dict[str, B2Pack]:
    """B2 packs are built once, before any request: a case that has none stops the run."""
    if "B2" not in conditions:
        return {}
    assert sanitizer is not None
    packs: dict[str, B2Pack] = {}
    problems: list[str] = []
    for case in cases:
        match = matches[case.case_id]
        if match.route != "LLM" or case.case_id in no_base:
            continue
        assert match.cluster is not None
        run = prepared[refs[case.case_id].run_id]
        skeleton = run.result.packs[match.cluster.cluster_key].pack
        try:
            packs[case.case_id] = build_b2_pack(skeleton, run.facts.failure_log, sanitizer)
        except B2PackError as exc:
            problems.append(f"{case.case_id}: {exc}")
    if problems:
        raise RunnerError("B2 packs that cannot be built (nothing sent): " + "; ".join(problems))
    return packs


def _no_base_share(
    cases: Sequence[LabelRecord], matches: Mapping[str, CaseMatch], no_base: set[str]
) -> dict[str, Any]:
    """DEC-041 re-review condition: NO_BASE_DIFF over 1/3 of the LLM-routed cases. Reported
    (run.json, summary warning); the run itself goes on and its exit code does not change."""
    llm_cases = sum(1 for c in cases if matches[c.case_id].route == "LLM")
    return {
        "no_base_diff": len(no_base),
        "llm_cases": llm_cases,
        "exceeds_one_third": 3 * len(no_base) > llm_cases,
    }


def _plan(
    conditions: tuple[str, ...],
    repeats: int,
    cases: Sequence[LabelRecord],
    refs: Mapping[str, RunRef],
    prepared: Mapping[int, PreparedRun],
    matches: Mapping[str, CaseMatch],
    no_base: set[str],
) -> dict[str, int]:
    """Analyses planned before any request (retries come on top)."""
    plan: dict[str, int] = {}
    if "B2" in conditions:
        llm_cases = [c for c in cases if matches[c.case_id].route == "LLM"]
        plan["B2"] = repeats * sum(1 for c in llm_cases if c.case_id not in no_base)
    if "B3" in conditions:
        runs = {refs[c.case_id].run_id for c in cases}
        plan["B3"] = repeats * sum(
            len(prepared[r].result.classification.llm_targets) for r in runs if prepared[r].sendable
        )
    return plan


def _run_entry(run: PreparedRun) -> dict[str, Any]:
    facts, result = run.facts, run.result
    return {
        "run_id": facts.run_id,
        "run_ref": facts.ref.text,
        "store": facts.ref.store,
        "kind": facts.kind,
        "role": facts.role if facts.role in GT_REAL_ROLES | SENDABLE_ROLES else None,
        "event": facts.latest.event,
        "conclusion": facts.latest.conclusion,
        "b_ci_verdict": ci_verdict(facts.latest.conclusion).value,
        "verdict": result.judged.verdict.verdict.value,
        "head_sha": facts.head_sha,
        "base": run.base.base if run.base else None,
        "base_method": run.base.method if run.base else None,
        "pull_request": run.base.pull_request if run.base else None,
        "pull_request_rule": run.base.pull_request_rule if run.base else None,
        "no_base_reason": (run.base.reason if run.base else "change_source_not_used")
        if not run.sendable
        else None,
        "diff_reason": run.diff_reason,
        "changed_files_count": run.changed_files_count,
        "sendable": run.sendable,
        "clusters": len(result.classification.clusters),
        "rule_decided": len(result.classification.rule_decided),
        "llm_targets": len(result.classification.llm_targets),
        "raw_log_chars": facts.raw_log_chars,
        "failed_steps": len(facts.failed_steps),
        "failure_log_source": facts.failure_log_source,
        "report_sha256": result.summary.get("report_sha256"),
    }


def _case_entry(
    case: LabelRecord,
    ref: RunRef,
    match: CaseMatch,
    prepared: Mapping[int, PreparedRun],
    no_base: set[str],
) -> dict[str, Any]:
    run = prepared[ref.run_id]
    return {
        "case_id": case.case_id,
        "source": case.source,
        "run_id": ref.run_id,
        "key": "check" if case.test_key.startswith(CHECK_KEY_PREFIX) else "test",
        "route": match.route,
        "cluster": f"C{run.numbers[match.cluster.cluster_key]}" if match.cluster else None,
        "cluster_key": match.cluster.cluster_key if match.cluster else None,
        "matched_clusters": match.matched_clusters,
        "rule_category": match.category.value if match.category else None,
        "not_sent": NO_BASE_DIFF if case.case_id in no_base else None,
    }


# ---------------------------------------------------------------------------- B-CI / B1
def ci_verdict(conclusion: str | None) -> Verdict:
    """B-CI: ``success`` is PASS; failure-like conclusions are FAIL; anything else (cancelled,
    skipped, neutral, none) did not show the change works, so it is BLOCKED."""
    if conclusion == "success":
        return Verdict.PASS
    if conclusion in _CI_FAIL:
        return Verdict.FAIL
    return Verdict.BLOCKED


def _ci_row(case: LabelRecord, run: PreparedRun, no_base: bool) -> Prediction:
    return Prediction(
        case_id=case.case_id,
        condition="B-CI",
        repeat=1,
        reported_verdict=ci_verdict(run.facts.latest.conclusion),
        not_sent=NO_BASE_DIFF if no_base else None,
    )


def _clusters(run: PreparedRun) -> dict[str, int]:
    c = run.result.classification
    return {"clusters_total": len(c.clusters), "clusters_by_rule": len(c.rule_decided)}


def _b1_row(case: LabelRecord, match: CaseMatch, run: PreparedRun, no_base: bool) -> Prediction:
    return Prediction(
        case_id=case.case_id,
        condition="B1",
        repeat=1,
        reported_verdict=run.result.judged.verdict.verdict,
        category=match.category or Category.TO_INVESTIGATE,
        not_sent=NO_BASE_DIFF if no_base else None,
        **_clusters(run),
    )


# -------------------------------------------------------------------------------- B2 / B3
class _Calls:
    """``calls.jsonl``: one line per analysis, in the order the requests were made."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.seq = 0
        self.provider_calls = 0

    def add(
        self,
        condition: str,
        repeat: int,
        run_id: int,
        cluster: str,
        cluster_key: str,
        case_ids: list[str],
        analysis: ClusterAnalysis,
    ) -> None:
        self.seq += 1
        sent = provider_call_count({cluster_key: analysis})
        self.provider_calls += sent
        _append_jsonl(
            self.path,
            {
                "seq": self.seq,
                "condition": condition,
                "repeat": repeat,
                "run_id": run_id,
                "cluster": cluster,
                "cluster_key": cluster_key,
                "case_ids": case_ids,
                "attempts": len(analysis.attempts),
                "provider_calls": sent,
                "outcome": analysis.outcome.value if analysis.outcome else None,
                "skipped_reason": analysis.skipped_reason,
                "latency_ms": [a.latency_ms for a in analysis.attempts],
                "first_at": analysis.attempts[0].created_at if analysis.attempts else None,
                "last_at": analysis.attempts[-1].created_at if analysis.attempts else None,
            },
        )


def _llm_row(
    condition: str,
    repeat: int,
    case: LabelRecord,
    match: CaseMatch,
    run: PreparedRun,
    *,
    analysis: ClusterAnalysis | None,
    pack_chars: int | None,
    no_base: bool,
) -> Prediction:
    common: dict[str, Any] = {
        "case_id": case.case_id,
        "condition": condition,
        "repeat": repeat,
        "reported_verdict": run.result.judged.verdict.verdict,
        "raw_log_chars": run.facts.raw_log_chars,
        **_clusters(run),
    }
    if match.route == "RULE":
        return Prediction(**common, category=match.category, handled_by="RULE")
    if no_base:
        return Prediction(
            **common, category=Category.TO_INVESTIGATE, handled_by="LLM", not_sent=NO_BASE_DIFF
        )
    assert analysis is not None
    if analysis.outcome is None:
        if analysis.skipped_reason != "RUN_CLUSTER_LIMIT":
            raise RunnerError(f"{case.case_id}: analysis skipped ({analysis.skipped_reason})")
        return Prediction(
            **common,
            category=Category.TO_INVESTIGATE,
            handled_by="LLM",
            not_sent=RUN_CLUSTER_LIMIT,
        )
    accepted = analysis.outcome is AnalysisOutcome.ACCEPTED and analysis.output is not None
    last = analysis.attempts[-1]
    return Prediction(
        **common,
        category=analysis.category,
        suspected_files=list(analysis.output.suspected_files) if accepted else [],
        outcome=analysis.outcome,
        handled_by="LLM",
        latency_ms=last.latency_ms,
        pack_chars=pack_chars,
    )


def _envelope(
    path: Path,
    *,
    pack: EvidencePack,
    run_id: int,
    split: str,
    condition: str,
    repeat: int,
    cluster_key: str,
    case_ids: list[str],
) -> None:
    dumped = pack.model_dump_json()
    body = {
        "envelope": PACK_ENVELOPE,
        "note": "evaluation record, not an Evidence Pack file (BL-032)",
        "run_id": run_id,
        "split": split,
        "condition": condition,
        "repeat": repeat,
        "cluster_key": cluster_key,
        "case_ids": case_ids,
        "pack_sha256": _sha256(dumped),
        "pack": json.loads(dumped),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        (json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    )


def _run_b2(
    config: RunConfig,
    cases: Sequence[LabelRecord],
    refs: Mapping[str, RunRef],
    prepared: Mapping[int, PreparedRun],
    matches: Mapping[str, CaseMatch],
    no_base: set[str],
    b2_packs: Mapping[str, B2Pack],
    provider: LLMProvider,
    limiter: CallLimiter,
    repeat: int,
    calls: _Calls,
    gate: GateResult,
) -> list[Prediction]:
    rows: list[Prediction] = []
    for case in cases:
        match, run = matches[case.case_id], prepared[refs[case.case_id].run_id]
        analysis = None
        pack_chars = None
        if match.route == "LLM" and case.case_id not in no_base:
            assert match.cluster is not None
            if config.llm == "bemyagent" and run.facts.run_id not in gate.allow_gt_real_runs:
                raise RunnerError(f"{case.case_id}: run did not pass the split gate")
            built = b2_packs[case.case_id]
            folder = config.out / RAW_DIR / "B2" / f"r{repeat}" / case.case_id
            _envelope(
                folder / "pack.json",
                pack=built.pack,
                run_id=run.facts.run_id,
                split=config.split,
                condition="B2",
                repeat=repeat,
                cluster_key=match.cluster.cluster_key,
                case_ids=[case.case_id],
            )
            analyzer = TriageAnalyzer(
                provider,
                validator=None,
                sanitizer_config=config.sanitizer_config,
                limiter=limiter,
                log_dir=folder / "logs",
                environ=config.environ,
            )
            analysis = analyzer.analyze(
                built.pack, run_id=str(run.facts.run_id), cluster_ref=match.cluster.cluster_key
            )
            calls.add(
                "B2",
                repeat,
                run.facts.run_id,
                f"C{run.numbers[match.cluster.cluster_key]}",
                match.cluster.cluster_key,
                [case.case_id],
                analysis,
            )
            pack_chars = built.size_chars
        rows.append(
            _llm_row(
                "B2",
                repeat,
                case,
                match,
                run,
                analysis=analysis,
                pack_chars=pack_chars,
                no_base=case.case_id in no_base,
            )
        )
    return rows


def _run_b3(
    config: RunConfig,
    cases: Sequence[LabelRecord],
    refs: Mapping[str, RunRef],
    prepared: Mapping[int, PreparedRun],
    matches: Mapping[str, CaseMatch],
    no_base: set[str],
    provider: LLMProvider,
    limiter: CallLimiter,
    repeat: int,
    calls: _Calls,
    gate: GateResult,
) -> list[Prediction]:
    results: dict[int, AnalyzeResult] = {}
    for run_id, run in sorted(prepared.items()):
        if not run.sendable or not run.result.classification.llm_targets:
            continue  # nothing to send: the prepare result is the B3 result
        allow = config.llm == "bemyagent" and run_id in gate.allow_gt_real_runs
        if config.llm == "bemyagent" and not allow:
            raise RunnerError(f"run {run_id} did not pass the split gate")
        folder = config.out / RAW_DIR / "B3" / f"r{repeat}" / str(run_id)
        result = analyze_run(
            run.facts.run_dir,
            folder,
            llm=config.llm,
            policy_path=config.policy_path,
            sanitizer_config=config.sanitizer_config,
            provider=provider,
            diff_source=run.diff,
            base=run.base.base if run.base else None,
            environ=config.environ,
            allow_gt_real=allow,
            limiter=limiter,
        )
        if (result.judged, result.classification) != (
            run.result.judged,
            run.result.classification,
        ):
            raise RunnerError(f"run {run_id}: the rule path differs from the prepare run")
        for cluster in result.classification.llm_targets:
            key = cluster.cluster_key
            case_ids = [
                c.case_id
                for c in cases
                if refs[c.case_id].run_id == run_id
                and matches[c.case_id].cluster is not None
                and matches[c.case_id].cluster.cluster_key == key  # type: ignore[union-attr]
            ]
            _envelope(
                folder / "packs" / f"C{run.numbers[key]}.json",
                pack=result.packs[key].pack,
                run_id=run_id,
                split=config.split,
                condition="B3",
                repeat=repeat,
                cluster_key=key,
                case_ids=case_ids,
            )
            calls.add(
                "B3", repeat, run_id, f"C{run.numbers[key]}", key, case_ids, result.analyses[key]
            )
        results[run_id] = result

    rows: list[Prediction] = []
    for case in cases:
        match, run = matches[case.case_id], prepared[refs[case.case_id].run_id]
        analysis = pack_chars = None
        if match.route == "LLM" and case.case_id not in no_base:
            assert match.cluster is not None
            result = results[run.facts.run_id]
            analysis = result.analyses[match.cluster.cluster_key]
            pack_chars = result.packs[match.cluster.cluster_key].size_chars
        rows.append(
            _llm_row(
                "B3",
                repeat,
                case,
                match,
                run,
                analysis=analysis,
                pack_chars=pack_chars,
                no_base=case.case_id in no_base,
            )
        )
    return rows
