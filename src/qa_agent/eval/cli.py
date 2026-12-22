"""``qa-agent eval freeze|score``. T-207b adds ``eval run`` next to these.

Exit codes: 0 success, 1 refused (frozen hash mismatch, unscorable predictions, result
conflict), 2 usage or unreadable input. ``score`` needs the hashes recorded in VERIFICATION.md;
if a freeze file exists it must agree with them.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from qa_agent.eval.dataset import (
    SPLITS,
    DatasetError,
    LabelFreezeError,
    freeze,
    load_dataset,
)
from qa_agent.eval.records import load_predictions
from qa_agent.eval.scorer import ResultConflictError, ScoringError, score, write_result

DEFAULT_LABELS = Path("eval/labels/gt-v1.jsonl")
DEFAULT_SPLITS = Path("eval/labels/splits-v1.json")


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
