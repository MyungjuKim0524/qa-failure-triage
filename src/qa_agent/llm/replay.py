"""ReplayProvider: recorded be-myagent answers for synthetic packs, no network (DEC-018,
AC-048, NFR-006).

A recording (``examples/replay/recordings/*.json``, format ``qa-agent-replay/1``) holds
only the canonical answer text (``outputs[0].outputs[0].results.message.text``) and
metadata: source (``spike`` or ``playground``, DEC-022), release, model, prompt version,
record time, the synthetic pack it answers and the SHA-256 of that pack's transmitted
payload. It never holds the full response, the echoed pack, session ids or local paths.

Lookup is by the SHA-256 of the exact payload ``guarded_send`` transmits (the sanitized,
serialized pack; the same value as the transmission audit's ``pack_sha256`` and the
analysis record's ``input_hash``). The answer still goes through the output guardrail
in :class:`~qa_agent.llm.analysis.TriageAnalyzer` like a live answer. A pack without a
recording is a FATAL reply ``REPLAY_NOT_RECORDED`` (explicit error, no retry, no
network). Several recordings of one pack are replayed in record order, then from the
first again.

Results produced with this provider must be labelled ``REPLAY_LABEL``: a recording is
not evidence that the LLM works now (DEC-018).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from qa_agent.llm.provider import PlatformGuardrail, ProviderReply, ReplyKind

REPLAY_FORMAT = "qa-agent-replay/1"
REPLAY_LABEL = "REPLAY(녹화 응답)"
RECORDING_SOURCES = ("spike", "playground")
NO_RELEASE = "없음"  # playground answers have no release (DEC-022)
NOT_RECORDED = "REPLAY_NOT_RECORDED"

_SHA256 = re.compile(r"[0-9a-f]{64}")
_NAME = re.compile(r"[A-Za-z0-9_.\-]{1,64}")
_PACK_FILE = re.compile(r"[A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)*")
_GUARDRAIL_FIELDS = (
    "blocked",
    "input_status",
    "input_action",
    "output_status",
    "output_action",
)
_FIELDS = frozenset(
    {
        "format",
        "id",
        "source",
        "release",
        "model",
        "prompt_version",
        "recorded_at",
        "pack_file",
        "pack_sha256",
        "http_status",
        "latency_ms",
        "platform_guardrail",
        "text",
    }
)


class ReplayError(ValueError):
    """A recording set that cannot be used. Messages name files and fields, never text."""


def payload_sha256(payload: str) -> str:
    """Replay key: SHA-256 of the transmitted payload (UTF-8), as in the audit record."""
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Recording:
    id: str
    source: str
    release: str
    model: str
    prompt_version: str
    recorded_at: str  # ISO 8601 with offset
    pack_file: str  # repository-relative path of the synthetic pack
    pack_sha256: str
    http_status: int
    latency_ms: int | None  # client-measured latency of the recorded call, if known
    platform_guardrail: PlatformGuardrail | None
    text: str

    @classmethod
    def from_mapping(cls, data: Any, *, origin: str = "recording") -> Recording:
        def fail(what: str) -> ReplayError:
            return ReplayError(f"{origin}: {what}")

        if not isinstance(data, dict):
            raise fail("not a JSON object")
        if set(data) != _FIELDS:
            raise fail("fields differ from the recording format")
        if data["format"] != REPLAY_FORMAT:
            raise fail("unknown format")
        for name in ("id", "release", "model", "prompt_version"):
            value = data[name]
            if not isinstance(value, str) or not (_NAME.fullmatch(value) or value == NO_RELEASE):
                raise fail(f"{name} is not a short name")
        if data["source"] not in RECORDING_SOURCES:
            raise fail("source must be spike or playground")
        if (data["source"] == "playground") != (data["release"] == NO_RELEASE):
            raise fail("release must be 없음 exactly for playground recordings")
        recorded_at = data["recorded_at"]
        try:
            stamp = datetime.fromisoformat(recorded_at) if isinstance(recorded_at, str) else None
        except ValueError:
            stamp = None
        if stamp is None or stamp.tzinfo is None:
            raise fail("recorded_at is not an ISO 8601 time with offset")
        pack_file = data["pack_file"]
        if (
            not isinstance(pack_file, str)
            or not _PACK_FILE.fullmatch(pack_file)
            or ".." in pack_file.split("/")
        ):
            raise fail("pack_file is not a repository-relative path")
        if not isinstance(data["pack_sha256"], str) or not _SHA256.fullmatch(data["pack_sha256"]):
            raise fail("pack_sha256 is not a SHA-256 hex digest")
        status = data["http_status"]
        if type(status) is not int or not 200 <= status < 300:
            raise fail("http_status must be a 2xx int")
        latency = data["latency_ms"]
        if latency is not None and (type(latency) is not int or latency < 0):
            raise fail("latency_ms must be null or a non-negative int")
        text = data["text"]
        if not isinstance(text, str) or not text.strip():
            raise fail("text is empty")
        return cls(
            id=data["id"],
            source=data["source"],
            release=data["release"],
            model=data["model"],
            prompt_version=data["prompt_version"],
            recorded_at=recorded_at,
            pack_file=pack_file,
            pack_sha256=data["pack_sha256"],
            http_status=status,
            latency_ms=latency,
            platform_guardrail=_guardrail(data["platform_guardrail"], fail),
            text=text,
        )

    def to_mapping(self) -> dict[str, Any]:
        guardrail = self.platform_guardrail
        return {
            "format": REPLAY_FORMAT,
            "id": self.id,
            "source": self.source,
            "release": self.release,
            "model": self.model,
            "prompt_version": self.prompt_version,
            "recorded_at": self.recorded_at,
            "pack_file": self.pack_file,
            "pack_sha256": self.pack_sha256,
            "http_status": self.http_status,
            "latency_ms": self.latency_ms,
            "platform_guardrail": None
            if guardrail is None
            else {
                "blocked": guardrail.blocked,
                "input_status": guardrail.input_status,
                "input_action": guardrail.input_action,
                "output_status": guardrail.output_status,
                "output_action": guardrail.output_action,
            },
            "text": self.text,
        }


def _guardrail(value: Any, fail: Any) -> PlatformGuardrail | None:
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != set(_GUARDRAIL_FIELDS):
        raise fail("platform_guardrail fields differ from the recording format")
    if type(value["blocked"]) is not bool:
        raise fail("platform_guardrail.blocked must be a bool")
    for name in _GUARDRAIL_FIELDS[1:]:
        item = value[name]
        if item is not None and (not isinstance(item, str) or not _NAME.fullmatch(item)):
            raise fail(f"platform_guardrail.{name} is not a short code")
    return PlatformGuardrail(**{name: value[name] for name in _GUARDRAIL_FIELDS})


def load_recordings(directory: Path) -> tuple[Recording, ...]:
    """All ``*.json`` recordings in ``directory`` (sorted by file name)."""
    if not directory.is_dir():
        raise ReplayError("replay directory not found")
    recordings = []
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ReplayError(f"{path.name}: not readable JSON") from None
        recordings.append(Recording.from_mapping(data, origin=path.name))
    return tuple(recordings)


class ReplayProvider:
    """Replays recordings by payload hash. One release, model and prompt per instance."""

    name = "replay"

    def __init__(self, recordings: Iterable[Recording]) -> None:
        items = tuple(recordings)
        if not items:
            raise ReplayError("no recordings")
        if len({r.id for r in items}) != len(items):
            raise ReplayError("recording ids are not unique")
        for field, values in (
            ("release", {r.release for r in items}),
            ("model", {r.model for r in items}),
            ("prompt_version", {r.prompt_version for r in items}),
        ):
            if len(values) != 1:
                raise ReplayError(f"recordings differ in {field}")
        by_pack: dict[str, list[Recording]] = {}
        for rec in sorted(items, key=lambda r: (r.recorded_at, r.id)):
            by_pack.setdefault(rec.pack_sha256, []).append(rec)
        self._recordings = items
        self._by_pack: Mapping[str, tuple[Recording, ...]] = {
            key: tuple(value) for key, value in by_pack.items()
        }
        self._next: dict[str, int] = {}
        self._release_version = items[0].release
        self._prompt_version = items[0].prompt_version
        self._model = items[0].model

    @classmethod
    def from_dir(cls, directory: Path) -> ReplayProvider:
        return cls(load_recordings(directory))

    @property
    def release_version(self) -> str:
        return self._release_version

    @property
    def prompt_version(self) -> str:
        return self._prompt_version

    @property
    def model(self) -> str:
        return self._model

    @property
    def recordings(self) -> tuple[Recording, ...]:
        return self._recordings

    def has_recording(self, payload: str) -> bool:
        return payload_sha256(payload) in self._by_pack

    def __repr__(self) -> str:
        return (
            f"ReplayProvider(release={self._release_version!r}, "
            f"recordings={len(self._recordings)}, packs={len(self._by_pack)})"
        )

    def transmit(self, payload: str) -> ProviderReply:
        if type(payload) is not str:
            return ProviderReply(ReplyKind.FATAL, reason="PAYLOAD_NOT_STR")
        key = payload_sha256(payload)
        candidates = self._by_pack.get(key)
        if not candidates:
            return ProviderReply(ReplyKind.FATAL, latency_ms=0, reason=NOT_RECORDED)
        index = self._next.get(key, 0)
        self._next[key] = (index + 1) % len(candidates)
        rec = candidates[index]
        guardrail = rec.platform_guardrail
        if guardrail is not None and guardrail.blocked:
            return ProviderReply(
                ReplyKind.PLATFORM_BLOCKED,
                rec.http_status,
                0,
                reason="PLATFORM_GUARDRAIL_BLOCKED",
                guardrail=guardrail,
            )
        return ProviderReply(ReplyKind.OK, rec.http_status, 0, text=rec.text, guardrail=guardrail)
