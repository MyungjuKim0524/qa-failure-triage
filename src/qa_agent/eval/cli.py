"""``qa-agent eval freeze|score|run``.

Exit codes: 0 success, 1 refused (frozen hash mismatch, unscorable predictions, result
conflict) or, for ``run``, the evaluation stopped after it started (the output folder and its
``run.json`` are kept), 2 usage or unreadable input (``run``: also every split-gate refusal;
nothing is created or sent). ``score`` and ``run`` need the hashes recorded in VERIFICATION.md;
if a freeze file exists it must agree with them.

``run`` (T-207b, ``eval/runner.py``): ``--llm none`` (default) for B-CI/B1, ``fake`` or
``bemyagent`` for B2/B3, which also need ``--diff-source github`` (read-only GitHub API,
``QA_GITHUB_TOKEN``). The be-myagent settings are read only after the split gate passed. The
GT-REAL backup is ``--archive-root`` (default ``evidence-archive``), the collected lab runs are
``--inj-store`` (default ``data/raw/MyungjuKim0524/AcademyMessageManager-lab``). ``--llm bemyagent``
also needs the freeze record (``--freeze-file``, default ``<labels>.freeze.json``) with the
same two hashes: fresh hashes of an edited split cannot open a live run (REV-033 N-2,
DEC-043 5). The summary warns when NO_BASE_DIFF exceeds 1/3 of the LLM-routed cases (DEC-041
re-review; the exit code stays 0).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from qa_agent.collect.github_client import GitHubClient, GitHubError
from qa_agent.eval.changes import ChangeSource, GitHubChanges
from qa_agent.eval.dataset import (
    SPLITS,
    Dataset,
    DatasetError,
    LabelFreezeError,
    default_freeze_path,
    freeze,
    load_dataset,
    read_freeze,
)
from qa_agent.eval.records import NO_BASE_DIFF, load_predictions
from qa_agent.eval.runner import (
    CONFIRM_PREFIX,
    MAX_REPEATS,
    NO_BASE_DIFF_SHARE,
    RUN_CONDITIONS,
    RunConfig,
    RunnerError,
    RunnerUsageError,
    run_evaluation,
)
from qa_agent.eval.runs import STORE_ARCHIVE, STORE_LAB
from qa_agent.eval.scorer import ResultConflictError, ScoringError, score, write_result
from qa_agent.llm import BeMyAgentProvider, FakeProvider, LLMProvider, ProviderConfigError
from qa_agent.report.cli import DEFAULT_POLICY, DEFAULT_SANITIZER, LLM_MODES, fake_answer

DEFAULT_LABELS = Path("eval/labels/gt-v1.jsonl")
DEFAULT_SPLITS = Path("eval/labels/splits-v1.json")
DEFAULT_ARCHIVE = Path("evidence-archive")
DEFAULT_INJ_STORE = Path("data/raw/MyungjuKim0524/AcademyMessageManager-lab")


def register(subparsers: argparse._SubParsersAction) -> None:
    eval_parser = subparsers.add_parser("eval", help="evaluation: freeze labels, score runs")
    eval_sub = eval_parser.add_subparsers(dest="eval_command", metavar="<eval-command>")
    eval_parser.set_defaults(func=lambda args: _usage(eval_parser))

    fr = eval_sub.add_parser("freeze", help="record the sha256 of the label and split files")
    _dataset_args(fr)
    fr.add_argument("--freeze-file", type=Path, help="default: <labels>.freeze.json")
    fr.add_argument("--force", action="store_true", help="replace a different existing record")
    fr.set_defaults(func=_cmd_freeze)

    sc = eval_sub.add_parser("score", help="score stored predictions (refuses changed labels)")
    _dataset_args(sc)
    sc.add_argument("--freeze-file", type=Path, help="default: <labels>.freeze.json")
    # Required: the authoritative hashes are the ones committed in VERIFICATION.md. The freeze
    # file is only a cross-check, so re-freezing with --force cannot re-bless changed labels.
    sc.add_argument("--labels-sha256", required=True, help="hash recorded in VERIFICATION.md")
    sc.add_argument("--splits-sha256", required=True, help="hash recorded in VERIFICATION.md")
    sc.add_argument("--predictions", type=Path, required=True)
    sc.add_argument("--split", choices=SPLITS, required=True)
    sc.add_argument("--out", type=Path, required=True)
    sc.add_argument("--overwrite", action="store_true", help="replace a different stored result")
    sc.set_defaults(func=_cmd_score)

    rn = eval_sub.add_parser(
        "run", help="run conditions on one frozen split and store predictions + raw output"
    )
    _dataset_args(rn)
    rn.add_argument("--freeze-file", type=Path, help="default: <labels>.freeze.json")
    rn.add_argument("--labels-sha256", required=True, help="hash recorded in VERIFICATION.md")
    rn.add_argument("--splits-sha256", required=True, help="hash recorded in VERIFICATION.md")
    rn.add_argument(
        "--condition",
        action="append",
        choices=RUN_CONDITIONS,
        required=True,
        help="repeat the option for several conditions",
    )
    rn.add_argument("--split", choices=SPLITS, required=True)
    rn.add_argument(
        "--repeats", type=int, default=3, help=f"B2/B3 repetitions, 1..{MAX_REPEATS} (default 3)"
    )
    rn.add_argument("--out", type=Path, required=True, help="new folder (outside Git or data/)")
    rn.add_argument("--llm", choices=LLM_MODES, default="none", help="default: none")
    rn.add_argument("--release-version", help="be-myagent release (required with bemyagent)")
    rn.add_argument("--model-label", help="model name as the platform shows it (recorded)")
    rn.add_argument(
        "--confirm-test-split",
        metavar=f"{CONFIRM_PREFIX}<release-version>",
        help="required to send the test split (GT-REAL included) with --llm bemyagent",
    )
    rn.add_argument("--diff-source", choices=("none", "github"), default="none")
    rn.add_argument("--archive-root", type=Path, default=DEFAULT_ARCHIVE)
    rn.add_argument("--inj-store", type=Path, default=DEFAULT_INJ_STORE)
    rn.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    rn.add_argument("--sanitizer-config", type=Path, default=DEFAULT_SANITIZER)
    rn.set_defaults(func=_cmd_run)


def _dataset_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    parser.add_argument("--splits", type=Path, default=DEFAULT_SPLITS)


def _usage(parser: argparse.ArgumentParser) -> int:
    parser.print_help()
    return 0


def _cmd_freeze(args: argparse.Namespace) -> int:
    try:
        record = freeze(args.labels, args.splits, freeze_path=args.freeze_file, force=args.force)
    except LabelFreezeError as exc:
        print(f"REFUSED: {exc}")
        return 1
    except DatasetError as exc:
        print(f"error: {exc}")
        return 2
    print(f"frozen {record.case_count} cases")
    print(f"labels sha256: {record.labels_sha256}")
    print(f"splits sha256: {record.splits_sha256}")
    print("record these two hashes in docs/records/VERIFICATION.md and commit before scoring")
    return 0


def _cmd_score(args: argparse.Namespace) -> int:
    try:
        dataset = load_dataset(
            args.labels,
            args.splits,
            expected_labels_sha256=args.labels_sha256,
            expected_splits_sha256=args.splits_sha256,
            freeze_path=args.freeze_file,
        )
    except LabelFreezeError as exc:
        print(f"REFUSED: {exc}")
        return 1
    except DatasetError as exc:
        print(f"error: {exc}")
        return 2
    try:
        predictions, digest = load_predictions(args.predictions)
    except DatasetError as exc:
        print(f"error: {exc}")
        return 2
    try:
        result = score(dataset, predictions, split=args.split, predictions_sha256=digest)
        stored = write_result(result, args.out, overwrite=args.overwrite)
    except (ScoringError, ResultConflictError) as exc:
        print(f"REFUSED: {exc}")
        return 1
    print(f"scored split={args.split} cases={result.n_cases} predictions sha256={digest}")
    for cond in result.conditions:
        macro = cond.mean["macro_f1"]
        fp = cond.mean["false_pass"]
        print(
            f"  {cond.condition}: repeats={len(cond.repeats)} n={cond.n_cases} "
            f"macro_f1={'n/a' if macro is None else f'{macro:.4f}'} "
            f"false_pass={'n/a' if fp is None else f'{fp:g}'}"
        )
    print(f"result {'written' if stored else 'unchanged'}: {args.out}")
    return 0


# ---------------------------------------------------------------------------------- run
def _cmd_run(args: argparse.Namespace) -> int:
    try:
        return _run_command(args)
    except Exception as exc:  # no traceback, no message (it may quote evidence)
        print(f"error: unexpected error ({type(exc).__name__})", file=sys.stderr)
        return 1


def _run_command(args: argparse.Namespace) -> int:
    try:
        dataset = load_dataset(
            args.labels,
            args.splits,
            expected_labels_sha256=args.labels_sha256,
            expected_splits_sha256=args.splits_sha256,
            freeze_path=args.freeze_file,
        )
    except LabelFreezeError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.llm == "bemyagent":  # before any setting is read (REV-033 N-2, DEC-043 5)
        problem = _freeze_record_problem(args, dataset)
        if problem is not None:
            print(f"REFUSED: {problem}", file=sys.stderr)
            return 2
    config = RunConfig(
        split=args.split,
        conditions=tuple(args.condition),
        out=args.out,
        stores={STORE_ARCHIVE: args.archive_root, STORE_LAB: args.inj_store},
        repeats=args.repeats,
        llm=args.llm,
        release_version=args.release_version,
        model_label=args.model_label,
        confirm_test_split=args.confirm_test_split,
        policy_path=args.policy,
        sanitizer_config=args.sanitizer_config,
        labels_file=args.labels.name,
        splits_file=args.splits.name,
    )
    resources = _Resources(args)
    try:
        outcome = run_evaluation(
            dataset,
            config,
            provider_factory=resources.provider if args.llm != "none" else None,
            changes_factory=resources.changes if args.diff_source == "github" else None,
        )
    except RunnerUsageError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    except RunnerError as exc:
        print(f"error: {exc} (record: {args.out})", file=sys.stderr)
        return 1
    finally:
        resources.close()
    record = outcome.record
    print(
        f"eval run split={record['split']} conditions={','.join(record['conditions'])}"
        f" cases={len(record['cases'])} runs={len(record['runs'])}"
    )
    print(
        f"  planned analyses={record['plan']} provider calls={outcome.provider_calls}"
        f" not sent {NO_BASE_DIFF}={len(record['not_sent'][NO_BASE_DIFF])}"
    )
    share = record.get(NO_BASE_DIFF_SHARE)
    if share is not None and share["exceeds_one_third"]:
        print(
            f"  WARNING: {NO_BASE_DIFF} {share['no_base_diff']}/{share['llm_cases']} exceeds 1/3"
            " of the LLM-routed cases (DEC-041 re-review)"
        )
    print(f"  predictions sha256={record['predictions_sha256']} rows={record['predictions_rows']}")
    print(f"  output: {args.out}")
    return 0


def _freeze_record_problem(args: argparse.Namespace, dataset: Dataset) -> str | None:
    """A live run needs the freeze record, and its hashes must be the dataset's."""
    path = args.freeze_file or default_freeze_path(args.labels)
    try:
        record = read_freeze(path)
    except FileNotFoundError:
        return (
            "--llm bemyagent needs the freeze record of the labels (eval freeze); nothing was sent"
        )
    except LabelFreezeError:
        return "--llm bemyagent: the freeze record cannot be read; nothing was sent"
    if (record.labels_sha256, record.splits_sha256) != (
        dataset.labels_sha256,
        dataset.splits_sha256,
    ):
        return "--llm bemyagent: the freeze record does not match the labels; nothing was sent"
    return None


class _Resources:
    """The GitHub client and the provider, created only when the runner asks for them (after
    the split gate) and closed when the command ends."""

    def __init__(self, args: argparse.Namespace) -> None:
        self._args = args
        self._client: GitHubClient | None = None
        self._provider: LLMProvider | None = None

    def changes(self) -> ChangeSource:
        try:
            self._client = GitHubClient.from_env()
        except GitHubError as exc:  # names the variable, never its value
            raise RunnerUsageError(str(exc)) from None
        return GitHubChanges(self._client)

    def provider(self) -> LLMProvider:
        if self._args.llm == "fake":
            self._provider = FakeProvider(fake_answer, release_version="fake-cli")
            return self._provider
        try:
            self._provider = BeMyAgentProvider.from_env(release_version=self._args.release_version)
        except ProviderConfigError as exc:  # names the variables, never their values
            raise RunnerUsageError(str(exc)) from None
        return self._provider

    def close(self) -> None:
        close = getattr(self._provider, "close", None)
        if callable(close):
            close()
        if self._client is not None:
            self._client.close()
