"""LLM provider contract (ARCHITECTURE "LLM adapter", NFR-004).

A provider performs exactly one outbound request per :meth:`LLMProvider.transmit` call
and never raises for HTTP-level problems: it classifies the result into a
:class:`ProviderReply`. Retries, rate limits, the input guardrail and the analysis
record belong to :class:`qa_agent.llm.analysis.TriageAnalyzer`, which is the only caller
of ``transmit`` and always calls it through ``guarded_send`` (AC-035, AC-037).

A reply never carries the request payload, request headers or the API key. ``text`` is
the model's answer only (already extracted from the provider envelope).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

PROMPT_VERSION = "triage-v1"  # src/qa_agent/llm/flow/triage-v1.md


class ReplyKind(StrEnum):
    """How one request ended, before the answer text is validated."""

    OK = "OK"  # 2xx and the answer text was found in the envelope
    INVALID = "INVALID"  # 2xx but not an answer (notice, non-JSON body, path missing)
    TRANSIENT = "TRANSIENT"  # 429, 5xx, connection error: retried with backoff
    TIMEOUT = "TIMEOUT"  # no response within the timeout: retried once
    FATAL = "FATAL"  # other 4xx, redirects, unusable request: not retried


@dataclass(frozen=True)
class ProviderReply:
    kind: ReplyKind
    http_status: int | None = None
    latency_ms: int | None = None
    text: str | None = None  # set only when kind is OK
    reason: str | None = None  # short code, never response or request content
    retry_after_s: float | None = None  # from a Retry-After header, if any

    def __post_init__(self) -> None:
        if (self.kind is ReplyKind.OK) != (self.text is not None):
            raise ValueError("text is set exactly when kind is OK")


class LLMProvider(Protocol):
    """One outbound LLM endpoint fixed to one release (model + prompt)."""

    @property
    def name(self) -> str: ...

    @property
    def release_version(self) -> str: ...

    @property
    def prompt_version(self) -> str: ...

    def transmit(self, payload: str) -> ProviderReply:
        """Send the already guarded payload (one request). Must not raise for HTTP errors."""
        ...
