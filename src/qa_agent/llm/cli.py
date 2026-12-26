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
  that the output guardrail did not mask, the canonical answer text. The text is kept
  only when it is exactly the checked output: one whole fence removed (the Validator's
  rule), parsed with duplicate keys refused, equal to ``output``. Otherwise ``text`` is
  null and ``text_dropped`` names why (the guardrail reads the last of duplicate keys,
  so a raw text could hold values it never checked, REV-022 SF-1). It never holds the
  request, the full response, the echoed pack, session ids, the key, the URL or local
  paths.
- Leak check: the result and the lines this run appended to ``<out>/logs/*.jsonl`` are
  checked for the key, the URL, its host, account and machine names (case-insensitive,
  raw and JSON-escaped, in the serialized text) and local path patterns (in the decoded
  string keys and values, so JSON escapes such as ``\\"`` or ``\\uXXXX`` in a kept text
  are not taken for a UNC path, REV-023 SF-N1; a log line that is not JSON is checked
  as written). On a hit the result is not written, the fixed check names and log file
  names (never values) are printed with a do-not-share notice, exit 3. The log lines
  stay where they are: the transmission audit is not deleted (AC-037).
- ``--out`` inside the repository (the nearest folder above the working directory
  holding ``.git`` or ``pyproject.toml``) must be under ``<root>/data/`` (Git excluded).
- With ``--provider bemyagent`` the sanitizer config must list ``QA_BEMYAGENT_API_KEY``
  in ``[secret_env].names`` (the key is masked if it ever reaches a pack).

Exit codes: 0 ACCEPTED, 1 another outcome, 2 usage, configuration or write error, 3 the
leak check failed (result not written).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TextIO
from urllib.parse import urlsplit

from pydantic import ValidationError

from qa_agent.domain.models import AnalysisOutcome, EvidencePack
from qa_agent.guardrails.sanitizer import load_secret_env_names
from qa_agent.llm.analysis import (
    ANALYSIS_LOG_FILE,
    TRANSMISSION_AUDIT_FILE,
    AnalysisRecord,
    TriageAnalyzer,
)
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
# folders. Pack paths are repository-relative and do not match. They are applied to
# decoded strings, not to JSON text (REV-023 SF-N1).
LOCAL_PATH_PATTERNS = (
    re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]"),
    re.compile(r"\\\\[^\\\s]+\\"),
    re.compile(r"(?i)(?:^|[\\/])(?:Users|home)[\\/][^\\/\s]+"),
)
# Fixed check names, one per pattern above (REV-023 N-a): the same in every environment.
LOCAL_PATH_CHECKS = ("local-path-drive", "local-path-unc", "local-path-user")
# Environment values checked when present (3+ characters), named ``secret-env-<NAME>``.
ENV_VALUE_NAMES = ("USERPROFILE", "HOME", "USERNAME", "USER", "COMPUTERNAME")
LOG_FILES = (ANALYSIS_LOG_FILE, TRANSMISSION_AUDIT_FILE)
REPO_MARKERS = (".git", "pyproject.toml")
# Why an attempt's ``text`` is null (REV-022 SF-1).
TEXT_NOT_ACCEPTED, TEXT_OUTPUT_MASKED, TEXT_NOT_CANONICAL = (
    "NOT_ACCEPTED",
    "OUTPUT_MASKED",
    "NOT_CANONICAL",
)
# Same whole-fence rule as the output guardrail (qa_agent.guardrails.validator); a test
# pins the two patterns together.
_WHOLE_FENCE = re.compile(r"\A\s*```(?:json)?[ \t]*\r?\n(.*?)\r?\n[ \t]*```\s*\Z", re.DOTALL)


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


def _repo_root(start: Path) -> Path | None:
    """Nearest folder at or above ``start`` holding ``.git`` or ``pyproject.toml``."""
    for folder in (start, *start.parents):
        if any((folder / marker).exists() for marker in REPO_MARKERS):
            return folder
    return None


def _forms(value: str) -> set[str]:
    """``value`` as written raw and inside a JSON string, case-folded."""
    forms = {value}
    for ascii_only in (False, True):
        forms.add(json.dumps(value, ensure_ascii=ascii_only)[1:-1])
    return {form.casefold() for form in forms}


def _seen(value: str, folded_text: str) -> bool:
    return bool(value) and any(form in folded_text for form in _forms(value))


def _strings(data: Any) -> Iterator[str]:
    """Every string key and value in decoded JSON ``data``, at any depth."""
    stack = [data]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            yield item
        elif isinstance(item, Mapping):
            for key, value in item.items():
                if isinstance(key, str):
                    yield key
                stack.append(value)
        elif isinstance(item, list | tuple):
            stack.extend(item)


def _line_strings(text: str) -> Iterator[str]:
    """Decoded strings of each JSON line in ``text``; a line that is not JSON as is."""
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except (ValueError, RecursionError):
            yield line
        else:
            yield from _strings(data)


def leak_findings(
    text: str, secrets: tuple[tuple[str, str], ...], strings: Iterable[str] | None = None
) -> list[str]:
    """Fixed names of the checks that fail (never the matched values). ``secrets`` are
    (check label, value) pairs, compared case-insensitively, raw and JSON-escaped, in
    the serialized ``text`` (REV-022 N-1). Local path patterns run on ``strings``, the
    decoded strings of ``text`` (REV-023 SF-N1), or on ``text`` itself when not given."""
    folded = text.casefold()
    found = [f"secret-{i}" for i, value in secrets if _seen(value, folded)]
    decoded = [text] if strings is None else list(strings)
    for check, pattern in zip(LOCAL_PATH_CHECKS, LOCAL_PATH_PATTERNS, strict=True):
        if any(pattern.search(s) for s in decoded):
            found.append(check)
    return found


def _secrets(environ: Mapping[str, str], use_env: bool) -> tuple[tuple[str, str], ...]:
    """(check label, value) pairs; labels are fixed, never derived from values."""
    values: list[tuple[str, str]] = []
    if use_env:
        url = environ.get(URL_ENV, "").strip()
        values += [("key", environ.get(KEY_ENV, "").strip()), ("url", url)]
        try:
            hostname = urlsplit(url).hostname
        except ValueError:
            hostname = None
        host = ("host", hostname) if hostname else None
        if host:
            values.append(host)
    for name in ENV_VALUE_NAMES:
        value = environ.get(name, "").strip()
        if len(value) >= 3:
            values.append((f"env-{name}", value))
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


def _refuse_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [key for key, _ in pairs]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate key")
    return dict(pairs)


def _is_canonical(text: str, output: Mapping[str, Any] | None) -> bool:
    """``text`` is exactly the checked ``output``: one whole fence removed, no
    duplicate key at any level, nothing else in it."""
    if output is None:
        return False
    match = _WHOLE_FENCE.match(text)
    body = match.group(1) if match else text
    try:
        data = json.loads(body, object_pairs_hook=_refuse_duplicate_keys)
    except (ValueError, RecursionError):
        return False
    return isinstance(data, dict) and data == dict(output)


def _kept_text(
    record: AnalysisRecord, reply: ProviderReply | None
) -> tuple[str | None, str | None]:
    """(text, None) when the answer text may be kept, else (None, reason code)."""
    keep_text = (
        record.outcome is AnalysisOutcome.ACCEPTED
        and not record.output_masked
        and reply is not None
        and reply.text is not None
    )
    if not keep_text or reply is None or reply.text is None:
        answered = reply is not None and reply.text is not None
        if record.outcome is AnalysisOutcome.ACCEPTED and answered:
            return None, TEXT_OUTPUT_MASKED
        return None, TEXT_NOT_ACCEPTED
    if not _is_canonical(reply.text, record.output):
        return None, TEXT_NOT_CANONICAL
    return reply.text, None


def _attempt_json(record: AnalysisRecord, reply: ProviderReply | None) -> dict[str, Any]:
    text, dropped = _kept_text(record, reply)
    return {
        "attempt": record.attempt,
        "http_status": record.http_status,
        "latency_ms": record.latency_ms,
        "outcome": str(record.outcome),
        "reason": record.reason,
        "reply_kind": str(reply.kind) if reply is not None else None,
        "platform_guardrail": _guardrail_json(reply),
        "response": _response_json(reply),
        "text": text,
        "text_dropped": dropped,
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
    here = (Path.cwd() if cwd is None else cwd).resolve()
    # The data/ rule is anchored at the repository root, not the working directory, so
    # a run from a subfolder cannot write into tracked paths (REV-022 N-2).
    base = _repo_root(here) or here

    def usage(message: str) -> int:
        print(f"qa-agent llm call: {message}", file=err_stream)
        return EXIT_USAGE

    def resolve(path: Path) -> Path:
        return (path if path.is_absolute() else here / path).resolve()

    name = args.name or Path(args.pack).stem
    if not _NAME.fullmatch(name):
        return usage("--name must be 1-64 letters, digits, '_', '.', '-'")
    out_dir = resolve(args.out)
    if _is_within(out_dir, base) and not _is_within(out_dir, base / "data"):
        return usage("--out inside the repository must be under data/ (Git excluded)")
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
    sanitizer_config = resolve(args.sanitizer_config)
    if args.provider == "bemyagent":
        if not args.release:
            return usage("--release is required with --provider bemyagent")
        try:
            secret_names = load_secret_env_names(sanitizer_config)
        except Exception:  # config errors may quote file content; report the option only
            return usage("--sanitizer-config could not be loaded")
        if KEY_ENV not in secret_names:  # REV-022 N-3: the key detector must stay on
            return usage(f"--sanitizer-config must list {KEY_ENV} in [secret_env].names")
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

    log_dir = out_dir / "logs"
    try:
        analyzer = TriageAnalyzer(
            provider,
            sanitizer_config=sanitizer_config,
            limiter=CallLimiter(),
            log_dir=log_dir,
            environ=environ,
            clock=clock,
            reply_observer=observe,
        )
    except Exception:  # config errors may quote file content; report the option only
        _close(provider)
        return usage("--sanitizer-config could not be loaded")
    try:
        # Where this run's log lines start: only they are checked below (SF-2).
        offsets = {log: _size(log_dir / log) for log in LOG_FILES}
        result = analyzer.analyze(pack, cluster_ref=name)
    except OSError:  # the message would hold an absolute path; name the option only
        return usage("--out: could not write the logs")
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
    secrets = _secrets(env, mode == "LIVE")
    # Values in the serialized text; path patterns in the decoded strings (SF-N1).
    hits = leak_findings(text, secrets, _strings(json.loads(text)))
    try:
        log_hits = {
            log: found
            for log in LOG_FILES
            if (found := _log_findings(_appended(log_dir / log, offsets[log]), secrets))
        }
    except OSError:
        return usage("--out: could not read back the logs")
    if hits or log_hits:
        # File and check names only, never the matched values.
        if hits:
            note = f"result not written, leak check failed: {hits}"
        else:
            note = "result not written, log leak check failed"
        print(f"qa-agent llm call: {note}", file=err_stream)
        for log, found in log_hits.items():
            print(
                f"qa-agent llm call: lines this run added to logs/{log} failed the leak check:"
                f" {found}",
                file=err_stream,
            )
        if log_hits:
            print(
                "qa-agent llm call: do not share the logs/ files of this --out;"
                " tell Main the check names only",
                file=err_stream,
            )
        return EXIT_LEAK
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        result_path.write_text(text, encoding="utf-8", newline="\n")
    except OSError:  # the message would hold an absolute path; name the option only
        return usage("--out: could not write the result file")

    status = last.http_status if last.http_status is not None else "-"
    latency = last.latency_ms if last.latency_ms is not None else "-"
    # Never print an absolute path: relative to the working directory, else the name only.
    shown = result_path.relative_to(here) if _is_within(result_path, here) else result_path.name
    if mode == "REPLAY":
        print(f"{REPLAY_LABEL}: recorded answer, not a live call", file=out_stream)
    print(
        f"{name}\t{mode}\tHTTP {status}\t{last.outcome}\t{last.reason or '-'}"
        f"\t{latency} ms\tattempts={len(result.attempts)}\t-> {shown}",
        file=out_stream,
    )
    return EXIT_ACCEPTED if last.outcome is AnalysisOutcome.ACCEPTED else EXIT_NOT_ACCEPTED


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


def _log_findings(appended: str, secrets: tuple[tuple[str, str], ...]) -> list[str]:
    """:func:`leak_findings` for this run's log lines: each line decoded on its own."""
    return leak_findings(appended, secrets, _line_strings(appended))


def _appended(path: Path, offset: int) -> str:
    """Text written to ``path`` after byte ``offset`` (this run's lines)."""
    if not path.exists():
        return ""
    with path.open("rb") as fh:
        fh.seek(offset)
        return fh.read().decode("utf-8", errors="replace")


def _close(provider: LLMProvider) -> None:
    if isinstance(provider, BeMyAgentProvider):
        provider.close()
