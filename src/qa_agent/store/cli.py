"""CLI ``qa-agent db rebuild`` (T-302): reload runs from the raw evidence into the database.

::

    qa-agent db rebuild (--store DIR | --backup DIR) [--run ID ...] [--analysis-log FILE ...]
                        [--policy FILE] [--sanitizer-config FILE] [--discard-analysis]

- ``--store``: a RawStore root (``MANIFEST.sha256`` and ``runs/<id>/collection.json``).
- ``--backup``: the frozen backup layout (``evidence-archive/``). Its manifest is verified and
  the runs are imported into a temporary store first; the backup is only read.
- Default runs: every run of the store (``--store``) or of the backup (``--backup``).
- ``--analysis-log``: ``analysis.jsonl`` files; their records of each run are loaded with it.
  Every field is type-checked before any database connection; a bad line is a usage error
  (exit 2, line number and field name only). A run is refused when an ``analysis_id`` stored
  for it is missing from the given logs (no log, an empty log, only other runs' records),
  unless ``--discard-analysis`` is given (analysis cannot be rebuilt from the evidence).
- Output per run: ``ci_run.id`` and, per table, the rows this load wrote or upserted
  (``test_case=N`` counts the test cases the run touched, not new rows).
- The database is ``QA_DATABASE_URL`` (``store.db.database_url``); the URL is only shown
  redacted. Each run is one transaction; a failed run leaves nothing of that load.

Exit codes: 0 every run loaded, 1 at least one run failed (the others are loaded),
2 usage or environment error (nothing loaded). Errors name the run and a reason or an
exception type, never evidence text or the URL.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from qa_agent.collect.importer import BackupImportError, import_backup
from qa_agent.collect.raw_store import MANIFEST_NAME, RawStore, RawStoreError
from qa_agent.guardrails.sanitizer import Sanitizer, SanitizerConfigError
from qa_agent.llm.analysis import AnalysisRecord
from qa_agent.rules.policy import Policy, PolicyError, load_policy
from qa_agent.store.db import DatabaseUrlError, database_url, make_engine, redact_url
from qa_agent.store.rebuild import rebuild_run, stored_run_ids
from qa_agent.store.repository import LoadError, read_analysis_log

DEFAULT_POLICY = Path("config/policy.academy.toml")
DEFAULT_SANITIZER = Path("config/sanitizer.toml")


class UsageError(Exception):
    """Bad arguments or environment (exit 2)."""


def register(subparsers: argparse._SubParsersAction) -> None:
    db = subparsers.add_parser("db", help="database commands (Phase 3)")
    sub = db.add_subparsers(dest="db_command", metavar="<db command>", required=True)
    p = sub.add_parser(
        "rebuild",
        help="judge and classify runs again from the raw evidence and load them",
        epilog="Output: per run, the rows written or upserted per table; test_case=N counts "
        "the test cases the run touched, not new rows (REV-035 N-9).",
    )
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--store", type=Path, help="RawStore root")
    src.add_argument("--backup", type=Path, help="frozen backup root (evidence-archive layout)")
    p.add_argument("--run", type=int, action="append", dest="runs", help="run id (repeatable)")
    p.add_argument("--analysis-log", type=Path, action="append", default=[], help="analysis.jsonl")
    p.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    p.add_argument("--sanitizer-config", type=Path, default=DEFAULT_SANITIZER)
    p.add_argument(
        "--discard-analysis", action="store_true", help="allow deleting stored analysis rows"
    )
    p.set_defaults(func=_cmd_rebuild)


def _err(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)


@contextmanager
def _open_store(args: argparse.Namespace) -> Iterator[tuple[RawStore, list[int]]]:
    if args.store is not None:
        try:
            store = RawStore(args.store)
        except RawStoreError as exc:
            raise UsageError(f"--store unreadable ({type(exc).__name__})") from None
        yield store, args.runs or stored_run_ids(store)
        return
    with tempfile.TemporaryDirectory(prefix="qa-agent-rebuild-") as work:
        store = RawStore(Path(work))
        try:
            result = import_backup(args.backup, store, run_ids=args.runs)
        except BackupImportError as exc:
            raise UsageError(f"backup import failed: {exc}") from None
        yield store, result.runs


def _records(paths: list[Path]) -> list[AnalysisRecord] | None:
    if not paths:
        return None
    records: list[AnalysisRecord] = []
    for path in paths:
        try:
            records += read_analysis_log(path)
        except OSError:
            raise UsageError(f"--analysis-log unreadable: {path.name}") from None
        except LoadError as exc:
            raise UsageError(f"--analysis-log {path.name}: {exc}") from None
    return records


def _cmd_rebuild(args: argparse.Namespace) -> int:
    try:
        return _rebuild(args)
    except UsageError as exc:
        _err(str(exc))
        return 2
    except Exception as exc:  # no traceback or message: it may quote evidence or the URL
        _err(f"unexpected error ({type(exc).__name__})")
        return 1


def _check_source(args: argparse.Namespace) -> None:
    """Before any database connection: the source folder has a manifest."""
    flag, root = ("--store", args.store) if args.store is not None else ("--backup", args.backup)
    if not (root / MANIFEST_NAME).is_file():
        raise UsageError(f"{flag} has no {MANIFEST_NAME}")


def _rebuild(args: argparse.Namespace) -> int:
    _check_source(args)
    try:
        url = database_url()
    except DatabaseUrlError as exc:
        raise UsageError(str(exc)) from None
    try:
        policy = load_policy(args.policy)
        sanitizer = Sanitizer.from_config(args.sanitizer_config)
    except (PolicyError, SanitizerConfigError, OSError) as exc:
        raise UsageError(f"configuration could not be loaded ({type(exc).__name__})") from None
    records = _records(args.analysis_log)
    engine = make_engine(url, connect_args={"connect_timeout": 5})
    try:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            raise UsageError(
                f"database not reachable at {redact_url(url)} ({type(exc).__name__})"
            ) from None
        with _open_store(args) as (store, run_ids):
            return _load_all(
                engine, store, run_ids, policy, sanitizer, records, args.discard_analysis
            )
    finally:
        engine.dispose()


def _load_all(
    engine: Engine,
    store: RawStore,
    run_ids: list[int],
    policy: Policy,
    sanitizer: Sanitizer,
    records: list[AnalysisRecord] | None,
    discard: bool,
) -> int:
    failed = 0
    collected_at = datetime.now(UTC)
    for run_id in run_ids:
        try:
            result = rebuild_run(
                engine,
                store,
                run_id,
                policy=policy,
                sanitizer=sanitizer,
                collected_at=collected_at,
                analyses=records,
                discard_analysis=discard,
            )
        except LoadError as exc:
            failed += 1
            _err(f"run {run_id}: not loaded: {exc}")
            continue
        except (SQLAlchemyError, RawStoreError, OSError, ValueError, TypeError, KeyError) as exc:
            failed += 1
            _err(f"run {run_id}: not loaded ({type(exc).__name__})")
            continue
        rows = " ".join(f"{k}={v}" for k, v in result.rows.items())
        notes = f" notes={','.join(result.notes)}" if result.notes else ""
        print(f"run {run_id}: ci_run.id={result.ci_run_id} {rows}{notes}")
    print(f"rebuild: {len(run_ids) - failed} loaded, {failed} failed")
    return 1 if failed else 0
