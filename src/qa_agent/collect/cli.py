"""CLI for the collect area: ``collect``, ``verify-archive``, ``import-archive``.

Exit codes: 0 success, 1 verification/collection failure, 2 usage or environment error.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from qa_agent.collect.collector import CollectError, Collector
from qa_agent.collect.github_client import GitHubClient, GitHubError, validate_repo
from qa_agent.collect.importer import BackupImportError, import_backup
from qa_agent.collect.raw_store import MANIFEST_NAME, RawStore, RawStoreError, verify_manifest

_PROTECTED_DIR = "evidence-archive"


def register(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("collect", help="collect one GitHub Actions run into the raw store")
    p.add_argument("--repo", required=True, help="OWNER/NAME")
    p.add_argument("--run-id", required=True, type=int)
    p.add_argument("--root", type=Path, help="raw store root (default data/raw/OWNER/NAME)")
    p.set_defaults(func=_cmd_collect)

    p = subparsers.add_parser("verify-archive", help="verify files against MANIFEST.sha256")
    p.add_argument("path", type=Path, help="directory holding MANIFEST.sha256")
    p.add_argument("--strict", action="store_true", help="also fail on files the manifest omits")
    p.set_defaults(func=_cmd_verify)

    p = subparsers.add_parser("import-archive", help="import the evidence backup into a raw store")
    p.add_argument("--src", required=True, type=Path, help="backup directory (read only)")
    p.add_argument("--root", required=True, type=Path, help="raw store root")
    p.add_argument("--run-id", action="append", type=int, help="limit to this run (repeatable)")
    p.set_defaults(func=_cmd_import)


def _err(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)


def _is_protected(path: Path) -> bool:
    return _PROTECTED_DIR in {part.lower() for part in path.resolve().parts}


def _cmd_collect(args: argparse.Namespace) -> int:
    try:
        owner, _, name = args.repo.partition("/")
        validate_repo(owner, name)
    except ValueError as exc:
        _err(str(exc))
        return 2
    root: Path = args.root or Path("data") / "raw" / owner / name
    if _is_protected(root):
        _err(f"refusing to write under {_PROTECTED_DIR}/ (read-only ground truth)")
        return 2
    try:
        client = GitHubClient.from_env()
    except GitHubError as exc:
        _err(str(exc))
        return 2
    with client:
        try:
            result = Collector(client, RawStore(root)).collect_run(owner, name, args.run_id)
        except (CollectError, RawStoreError) as exc:
            _err(str(exc))
            return 1
    print(
        f"run {result.run_id}: attempts={result.attempts} "
        f"created={len(result.write.created)} unchanged={len(result.write.unchanged)} "
        f"replaced={len(result.write.replaced)}"
    )
    for art in result.artifacts:
        print(f"  artifact {art.name}: {art.status}")
    for warning in result.warnings:
        print(f"  warning: {warning}")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    path: Path = args.path
    if not (path / MANIFEST_NAME).is_file():
        _err(f"no {MANIFEST_NAME} in {path}")
        return 2
    report = verify_manifest(path, strict=args.strict)
    for rel in report.mismatched:
        print(f"MISMATCH {rel}")
    for rel in report.missing:
        print(f"MISSING  {rel}")
    for rel in report.unlisted:
        print(f"UNLISTED {rel}" + ("" if args.strict else " (not covered by manifest)"))
    for item in report.malformed:
        print(f"MALFORMED manifest {item}")
    print(f"checked {report.checked} files: {'OK' if report.ok else 'FAILED'}")
    return 0 if report.ok else 1


def _cmd_import(args: argparse.Namespace) -> int:
    if _is_protected(args.root):
        _err(f"refusing to write under {_PROTECTED_DIR}/ (read-only ground truth)")
        return 2
    try:
        result = import_backup(args.src, RawStore(args.root), run_ids=args.run_id)
    except (BackupImportError, RawStoreError) as exc:
        _err(str(exc))
        return 1
    print(
        f"imported runs={len(result.runs)} created={len(result.write.created)} "
        f"unchanged={len(result.write.unchanged)} replaced={len(result.write.replaced)}"
    )
    return 0
