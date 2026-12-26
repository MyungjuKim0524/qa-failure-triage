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
    # 2xx but the platform's own guardrail blocked it (``guardrail.blocked`` is true):
    # PROVIDER_INVALID, not retried (MEAS-001, ARCHITECTURE "LLM contract").
    PLATFORM_BLOCKED = "PLATFORM_BLOCKED"
    TRANSIENT = "TRANSIENT"  # 429, 5xx, connection error: retried with backoff
    TIMEOUT = "TIMEOUT"  # no response within the timeout: retried once
    FATAL = "FATAL"  # other 4xx, redirects, unusable request: not retried


@dataclass(frozen=True)
class PlatformGuardrail:
    """Summary of the platform's own check result (``guardrail`` in the response).

    Only short status codes are kept (each a word of letters, digits and ``_``/``-``,
    else ``"?"``); no ids, checksums or model names. The platform check never replaces
    this project's guardrails.
    """

    blocked: bool
    input_status: str | None = None
    input_action: str | None = None
    output_status: str | None = None
    output_action: str | None = None
    categories: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResponseDiagnostics:
    """Response metadata for diagnosing failed calls (e.g. a 403 without body).

    Holds no body content: ``error_code`` is set only when the body is a JSON object
    whose error code field is a short code (letters, digits, ``_ . : -``).
    """

    content_type: str | None = None
    server: str | None = None
    body_bytes: int | None = None
    error_code: str | None = None


@dataclass(frozen=True)
class ProviderReply:
    kind: ReplyKind
    http_status: int | None = None
    latency_ms: int | None = None
    text: str | None = None  # set only when kind is OK
    reason: str | None = None  # short code, never response or request content
    retry_after_s: float | None = None  # from a Retry-After header, if any
    guardrail: PlatformGuardrail | None = None  # when the response had a ``guardrail``
    diagnostics: ResponseDiagnostics | None = None  # when a response arrived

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
