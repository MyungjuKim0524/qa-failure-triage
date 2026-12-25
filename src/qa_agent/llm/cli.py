"""``qa-agent llm call``: analyse one Evidence Pack through the guarded path (T-109b).

    qa-agent llm call --pack <file> --out <dir> --provider bemyagent --release <ver>
                      [--model <name>] [--name <stem>]
    qa-agent llm call --pack <file> --out <dir> --provider replay [--replay-dir <dir>]

The pack goes through :class:`~qa_agent.llm.analysis.TriageAnalyzer` (input guardrail,
one request per attempt, output guardrail, analysis record), like every other send.

- be-myagent: URL and key come only from ``QA_BEMYAGENT_URL`` / ``QA_BEMYAGENT_API_KEY``
  (DEC-013). Nothing here prints or stores them; messages name the variables only.
- Output: ``<out>/<name>.json`` (format ``qa-agent-llm-call/1``) and ``<out>/logs/``
  (transmission audit, analysis records). The result holds metadata, HTTP status,
  platform guardrail summary, response diagnostics and, only for an ACCEPTED answer
  that the output guardrail did not mask, the canonical answer text. It never holds the
  request, the full response, the echoed pack, session ids, the key, the URL or local
  paths. Before writing, the result is checked for the key, the URL, its host and local
  path patterns; on a hit nothing is written (exit 3).
- ``--out`` inside the working directory must be under ``data/`` (Git excluded).

Exit codes: 0 ACCEPTED, 1 another outcome, 2 usage or configuration error, 3 the result
failed the leak check and was not written.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TextIO
from urllib.parse import urlsplit

from pydantic import ValidationError

from qa_agent.domain.models import AnalysisOutcome, EvidencePack
from qa_agent.llm.analysis import AnalysisRecord, TriageAnalyzer
from qa_agent.llm.bemyagent import KEY_ENV, URL_ENV, BeMyAgentProvider, ProviderConfigError
from qa_agent.llm.limits import CallLimiter
from qa_agent.llm.provider import LLMProvider, ProviderReply
from qa_agent.llm.replay import REPLAY_LABEL, ReplayError, ReplayProvider

CALL_FORMAT = "qa-agent-llm-call/1"
DEFAULT_REPLAY_DIR = Path("examples/replay/recordings")
DEFAULT_SANITIZER_CONFIG = Path("config/sanitizer.toml")
EXIT_ACCEPTED, EXIT_NOT_ACCEPTED, EXIT_USAGE, EXIT_LEAK = 0, 1, 2, 3

_NAME = re.compile(r"[A-Za-z0-9_.\-]{1,64}")
# Local path shapes that must never reach a result file: drive paths, UNC paths, user
# folders. Pack paths are repository-relative and do not match.
LOCAL_PATH_PATTERNS = (
    re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]"),
    re.compile(r"\\\\[^\\\s]+\\"),
    re.compile(r"(?i)(?:^|[\\/])(?:Users|home)[\\/][^\\/\s]+"),
)


def register(subparsers: argparse._SubParsersAction) -> None:
    llm = subparsers.add_parser("llm", help="LLM adapter commands")
    sub = llm.add_subparsers(dest="llm_command", metavar="<llm-command>", required=True)
    call = sub.add_parser(
        "call",
        help="analyse one Evidence Pack through the guarded path and write the result",
    )
    call.add_argument("--pack", type=Path, required=True, help="Evidence Pack JSON file")
    call.add_argument("--out", type=Path, required=True, help="output directory (data/...)")
    call.add_argument("--provider", choices=("bemyagent", "replay"), required=True)
    call.add_argument("--release", help="release version, required for bemyagent (e.g. v0.2)")
    call.add_argument("--model", help="model name shown for the release (metadata only)")
    call.add_argument("--name", help="result file stem (default: pack file stem)")
    call.add_argument("--replay-dir", type=Path, default=DEFAULT_REPLAY_DIR)
    call.add_argument("--sanitizer-config", type=Path, default=DEFAULT_SANITIZER_CONFIG)
    call.set_defaults(func=handle_call)


def handle_call(args: argparse.Namespace) -> int:
    return run_call(args)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def leak_findings(text: str, secrets: tuple[str, ...]) -> list[str]:
    """Names of the checks that ``text`` fails (never the matched values)."""
    found = [f"secret-{i}" for i, value in enumerate(secrets) if value and value in text]
    for i, pattern in enumerate(LOCAL_PATH_PATTERNS):
        if pattern.search(text):
            found.append(f"local-path-{i}")
    return found


def _secrets(environ: Mapping[str, str], use_env: bool) -> tuple[str, ...]:
    values: list[str] = []
    if use_env:
        url = environ.get(URL_ENV, "").strip()
        values += [environ.get(KEY_ENV, "").strip(), url]
        try:
            host = urlsplit(url).hostname
        except ValueError:
            host = None
        if host:
            values.append(host)
    for name in ("USERPROFILE", "HOME", "USERNAME", "USER", "COMPUTERNAME"):
        value = environ.get(name, "").strip()
        if len(value) >= 3:
            values.append(value)
    return tuple(values)


def _guardrail_json(reply: ProviderReply | None) -> dict[str, Any] | None:
    g = reply.guardrail if reply is not None else None
    if g is None:
        return None
    return {
        "blocked": g.blocked,
        "input_status": g.input_status,
        "input_action": g.input_action,
        "output_status": g.output_status,
        "output_action": g.output_action,
        "categories": list(g.categories),
    }


def _response_json(reply: ProviderReply | None) -> dict[str, Any] | None:
    d = reply.diagnostics if reply is not None else None
    if d is None:
        return None
    return {
        "content_type": d.content_type,
        "server": d.server,
        "body_bytes": d.body_bytes,
        "error_code": d.error_code,
    }


def _attempt_json(record: AnalysisRecord, reply: ProviderReply | None) -> dict[str, Any]:
    keep_text = (
        record.outcome is AnalysisOutcome.ACCEPTED
        and not record.output_masked
        and reply is not None
        and reply.text is not None
    )
    return {
        "attempt": record.attempt,
        "http_status": record.http_status,
        "latency_ms": record.latency_ms,
        "outcome": str(record.outcome),
        "reason": record.reason,
        "reply_kind": str(reply.kind) if reply is not None else None,
        "platform_guardrail": _guardrail_json(reply),
        "response": _response_json(reply),
        "text": reply.text if keep_text and reply is not None else None,
    }


def run_call(
    args: argparse.Namespace,
    *,
    environ: Mapping[str, str] | None = None,
    transport: object | None = None,
    cwd: Path | None = None,
    clock: Callable[[], str] = _now,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """``environ`` defaults to ``os.environ``; ``transport`` (an httpx transport) and
    ``cwd`` exist for tests."""
    env: Mapping[str, str] = os.environ if environ is None else environ
    out_stream = sys.stdout if stdout is None else stdout
    err_stream = sys.stderr if stderr is None else stderr
    base = (Path.cwd() if cwd is None else cwd).resolve()

    def usage(message: str) -> int:
        print(f"qa-agent llm call: {message}", file=err_stream)
        return EXIT_USAGE

    def resolve(path: Path) -> Path:
        return (path if path.is_absolute() else base / path).resolve()

    name = args.name or Path(args.pack).stem
    if not _NAME.fullmatch(name):
        return usage("--name must be 1-64 letters, digits, '_', '.', '-'")
    out_dir = resolve(args.out)
    if _is_within(out_dir, base) and not _is_within(out_dir, base / "data"):
        return usage("--out inside the working directory must be under data/ (Git excluded)")
    if out_dir.exists() and not out_dir.is_dir():
        return usage("--out is not a directory")
    result_path = out_dir / f"{name}.json"
    if result_path.exists():
        return usage("result file already exists; choose another --name or --out")

    try:
        pack_text = resolve(args.pack).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return usage("--pack is not a readable UTF-8 file")
    try:
        pack = EvidencePack.model_validate_json(pack_text)
    except ValidationError:
        return usage("--pack is not a valid Evidence Pack")

    provider: LLMProvider
    model: str | None = args.model
    if args.provider == "bemyagent":
        if not args.release:
            return usage("--release is required with --provider bemyagent")
        try:
            kwargs: dict[str, Any] = {} if transport is None else {"transport": transport}
            provider = BeMyAgentProvider.from_env(
                release_version=args.release, environ=env, **kwargs
            )
        except ProviderConfigError as exc:  # names variables, never values
            return usage(str(exc))
        mode = "LIVE"
    else:
        try:
            replay = ReplayProvider.from_dir(resolve(args.replay_dir))
        except ReplayError as exc:  # names files and fields, never text
            return usage(f"replay recordings: {exc}")
        if args.release and args.release != replay.release_version:
            return usage("--release differs from the recordings' release")
        if model and model != replay.model:
            return usage("--model differs from the recordings' model")
        provider, model, mode = replay, replay.model, "REPLAY"

    attempts: list[dict[str, Any]] = []

    def observe(record: AnalysisRecord, reply: ProviderReply | None) -> None:
        attempts.append(_attempt_json(record, reply))

    try:
        analyzer = TriageAnalyzer(
            provider,
            sanitizer_config=resolve(args.sanitizer_config),
            limiter=CallLimiter(),
            log_dir=out_dir / "logs",
            environ=environ,
            clock=clock,
            reply_observer=observe,
        )
    except Exception:  # config errors may quote file content; report the option only
        _close(provider)
        return usage("--sanitizer-config could not be loaded")
    try:
        result = analyzer.analyze(pack, cluster_ref=name)
    finally:
        _close(provider)

    last = result.attempts[-1]
    document = {
        "format": CALL_FORMAT,
        "mode": mode,
        "label": REPLAY_LABEL if mode == "REPLAY" else None,
        "name": name,
        "pack_file": Path(args.pack).name,
        "provider": provider.name,
        "release": provider.release_version,
        "model": model,
        "prompt_version": provider.prompt_version,
        "input_hash": last.input_hash,
        "pack_size": last.pack_size,
        "masked_count": last.masked_count,
        "outcome": str(last.outcome),
        "reason": last.reason,
        "attempt_count": len(result.attempts),
        "attempts": attempts,
        "output": last.output,
        "output_masked": last.output_masked,
        "recorded_at": clock(),
    }
    text = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
    hits = leak_findings(text, _secrets(env, mode == "LIVE"))
    if hits:
        print(f"qa-agent llm call: result not written, leak check failed: {hits}", file=err_stream)
        return EXIT_LEAK
    out_dir.mkdir(parents=True, exist_ok=True)
    result_path.write_text(text, encoding="utf-8", newline="\n")

    status = last.http_status if last.http_status is not None else "-"
    latency = last.latency_ms if last.latency_ms is not None else "-"
    # Never print an absolute path: relative to the working directory, else the name only.
    shown = result_path.relative_to(base) if _is_within(result_path, base) else result_path.name
    if mode == "REPLAY":
        print(f"{REPLAY_LABEL}: recorded answer, not a live call", file=out_stream)
    print(
        f"{name}\t{mode}\tHTTP {status}\t{last.outcome}\t{last.reason or '-'}"
        f"\t{latency} ms\tattempts={len(result.attempts)}\t-> {shown}",
        file=out_stream,
    )
    return EXIT_ACCEPTED if last.outcome is AnalysisOutcome.ACCEPTED else EXIT_NOT_ACCEPTED


def _close(provider: LLMProvider) -> None:
    if isinstance(provider, BeMyAgentProvider):
        provider.close()
