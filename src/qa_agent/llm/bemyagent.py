"""be-myagent release endpoint (ARCHITECTURE "LLM contract", DEPLOYMENT, DEC-005/013).

Request: ``POST <release URL>/agent/v1/run`` with header ``x-api-key`` and body
``{"input_value": <pack JSON>, "input_type": "chat", "output_type": "chat"}``.
Answer text: ``outputs[0].outputs[0].results.message.text``.

- The URL and key come only from ``QA_BEMYAGENT_URL`` / ``QA_BEMYAGENT_API_KEY``. The
  key is sent only in the ``x-api-key`` header of a request to that exact URL, and never
  appears in ``repr``, replies, reasons or exceptions (SEC-001 / AC-039).
- Redirects are not followed (the key would go to another URL); a redirect is FATAL.
- An HTTP 2xx whose body is not JSON or lacks the answer path is INVALID, not OK: the
  platform answers session-limit and similar notices with HTTP 200 (AC-022).
- The request body has exactly the three documented fields. ``session_id`` is never
  sent, so every pack gets a new session (T-109b, from MEAS-001: a sent ``session_id``
  is reused, and evaluation needs independent calls per pack). A payload that is not
  exactly a ``str`` is not sent (INC-001: hidden attributes must not reach the body).
- ``guardrail.blocked`` true in a 2xx body is PLATFORM_BLOCKED (PROVIDER_INVALID, not
  retried); a ``guardrail`` that is present but unreadable is INVALID. A missing
  ``guardrail`` is accepted: the platform check never replaces this project's guardrails.
- Replies carry only a summary of ``guardrail`` (status codes) and response
  diagnostics (content type, server, body size, a short error code), never content.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import urlsplit

import httpx

from qa_agent.llm.provider import (
    PROMPT_VERSION,
    PlatformGuardrail,
    ProviderReply,
    ReplyKind,
    ResponseDiagnostics,
)

URL_ENV = "QA_BEMYAGENT_URL"
KEY_ENV = "QA_BEMYAGENT_API_KEY"
RUN_PATH_SUFFIX = "/agent/v1/run"
DEFAULT_TIMEOUT_S = 120.0  # Playground answers took up to about one minute (T-108)
MAX_BODY_BYTES = 1_000_000
MAX_ERROR_BODY_BYTES = 16_384  # error bodies are read only for an error code
REQUEST_FIELDS = ("input_value", "input_type", "output_type")  # ARCHITECTURE, INC-001
_WORD = re.compile(r"^[A-Za-z0-9_\-]{1,32}$")
_CODE = re.compile(r"^[A-Za-z0-9_.:\-]{1,64}$")
_HEADER_VALUE = re.compile(r"^[A-Za-z0-9 ._/;=+,()\-]{1,100}$")
_MAX_CATEGORIES = 10
# printable ASCII, no spaces (header-safe); fullmatch, so no trailing newline (REV-022 N-4)
_KEY_OK = re.compile(r"[\x21-\x7e]+")
_RETRY_AFTER = re.compile(r"^\s*([0-9]{1,6})(?:\.[0-9]+)?\s*$")


class ProviderConfigError(ValueError):
    """Missing or unusable provider settings. Messages name variables, never values."""


def _validate_url(url: str) -> str:
    try:
        parts = urlsplit(url)
    except ValueError:
        raise ProviderConfigError(f"{URL_ENV} is not a valid URL") from None
    if parts.scheme != "https" or not parts.hostname:
        raise ProviderConfigError(f"{URL_ENV} must be an https URL with a host")
    if parts.username is not None or parts.password is not None:
        raise ProviderConfigError(f"{URL_ENV} must not contain credentials")
    if parts.query or parts.fragment:
        raise ProviderConfigError(f"{URL_ENV} must not contain a query or fragment")
    if not parts.path.endswith(RUN_PATH_SUFFIX):
        raise ProviderConfigError(f"{URL_ENV} must end with {RUN_PATH_SUFFIX}")
    return url


def _answer_text(body: Any) -> str | None:
    """``outputs[0].outputs[0].results.message.text`` or None when any step is missing."""
    node: Any = body
    for step in ("outputs", 0, "outputs", 0, "results", "message", "text"):
        if isinstance(step, int):
            if not isinstance(node, list) or len(node) <= step:
                return None
        elif not isinstance(node, dict) or step not in node:
            return None
        node = node[step]
    return node if isinstance(node, str) else None


def _word(value: Any) -> str | None:
    if value is None:
        return None
    return value if isinstance(value, str) and _WORD.fullmatch(value) else "?"


def _platform_guardrail(body: Any) -> tuple[bool, PlatformGuardrail | None]:
    """``(readable, summary)`` of ``body["guardrail"]``: ``(True, None)`` when absent,
    ``(False, None)`` when present but not an object with a boolean ``blocked``."""
    if not isinstance(body, dict) or "guardrail" not in body:
        return True, None
    node = body["guardrail"]
    if not isinstance(node, dict) or type(node.get("blocked")) is not bool:
        return False, None
    sides = {}
    for side in ("input", "output"):
        part = node.get(side)
        part = part if isinstance(part, dict) else {}
        sides[side] = (_word(part.get("status")), _word(part.get("action")))
    categories: list[str] = []
    for side in ("input", "output"):
        part = node.get(side)
        items = part.get("categories") if isinstance(part, dict) else None
        if isinstance(items, list):
            categories.extend(_word(item) or "?" for item in items)
    return True, PlatformGuardrail(
        blocked=node["blocked"],
        input_status=sides["input"][0],
        input_action=sides["input"][1],
        output_status=sides["output"][0],
        output_action=sides["output"][1],
        categories=tuple(categories[:_MAX_CATEGORIES]),
    )


def _header(headers: httpx.Headers, name: str) -> str | None:
    value = headers.get(name)
    if value is None:
        return None
    return value if _HEADER_VALUE.fullmatch(value) else "?"


def _error_code(body: Any) -> str | None:
    if not isinstance(body, dict):
        return None
    for key in ("code", "error_code", "error", "detail", "type"):
        value = body.get(key)
        if isinstance(value, dict):
            value = value.get("code", value.get("type"))
        if isinstance(value, str) and _CODE.fullmatch(value):
            return value
    return None


def _diagnostics(
    response: httpx.Response, body_bytes: int | None = None, error_code: str | None = None
) -> ResponseDiagnostics:
    return ResponseDiagnostics(
        content_type=_header(response.headers, "content-type"),
        server=_header(response.headers, "server"),
        body_bytes=body_bytes,
        error_code=error_code,
    )


def _error_body_diagnostics(response: httpx.Response) -> ResponseDiagnostics:
    """Reads at most MAX_ERROR_BODY_BYTES of an error body, for its size and code only.
    A failure while reading never changes how the status is classified."""
    data = bytearray()
    try:
        for chunk in response.iter_bytes():
            data.extend(chunk)
            if len(data) > MAX_ERROR_BODY_BYTES:
                return _diagnostics(response)
    except httpx.HTTPError:
        return _diagnostics(response)
    try:
        code = _error_code(json.loads(bytes(data))) if data else None
    except (ValueError, RecursionError):
        code = None
    return _diagnostics(response, len(data), code)


def _retry_after(headers: httpx.Headers) -> float | None:
    m = _RETRY_AFTER.match(headers.get("retry-after", ""))
    return float(m.group(1)) if m else None


class BeMyAgentProvider:
    """One be-myagent release. ``transmit`` performs one POST and classifies the result."""

    name = "be-myagent"

    def __init__(
        self,
        *,
        url: str,
        api_key: str,
        release_version: str,
        prompt_version: str = PROMPT_VERSION,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        transport: httpx.BaseTransport | None = None,
        perf_counter: Callable[[], float] = time.perf_counter,
    ) -> None:
        if not api_key or not _KEY_OK.fullmatch(api_key):
            raise ProviderConfigError(f"{KEY_ENV} is empty or contains unusable characters")
        if not release_version:
            raise ProviderConfigError("release_version is required (analysis record, AC-025)")
        self._url = _validate_url(url)
        self._api_key = api_key
        self._release_version = release_version
        self._prompt_version = prompt_version
        self._perf_counter = perf_counter
        self._client = httpx.Client(transport=transport, timeout=timeout_s, follow_redirects=False)

    @classmethod
    def from_env(
        cls,
        *,
        release_version: str,
        environ: Mapping[str, str] | None = None,
        **kwargs: Any,
    ) -> BeMyAgentProvider:
        env = os.environ if environ is None else environ
        url = env.get(URL_ENV, "").strip()
        key = env.get(KEY_ENV, "").strip()
        if not url:
            raise ProviderConfigError(f"{URL_ENV} is not set")
        if not key:
            raise ProviderConfigError(f"{KEY_ENV} is not set")
        return cls(url=url, api_key=key, release_version=release_version, **kwargs)

    @property
    def release_version(self) -> str:
        return self._release_version

    @property
    def prompt_version(self) -> str:
        return self._prompt_version

    def __repr__(self) -> str:
        host = urlsplit(self._url).hostname
        return f"BeMyAgentProvider(host={host!r}, release={self._release_version!r}, key=set)"

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> BeMyAgentProvider:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def transmit(self, payload: str) -> ProviderReply:
        if type(payload) is not str:  # INC-001: a str subclass may carry hidden attributes
            return ProviderReply(ReplyKind.FATAL, reason="PAYLOAD_NOT_STR")
        request_body = {"input_value": payload, "input_type": "chat", "output_type": "chat"}
        request = self._client.build_request(
            "POST",
            self._url,
            json=request_body,
            headers={"x-api-key": self._api_key, "accept": "application/json"},
        )
        start = self._perf_counter()
        # Exception texts are never used: they may quote the URL or response content.
        try:
            response = self._client.send(request, stream=True)
        except httpx.HTTPError as exc:
            return self._request_failure(exc, None, start)
        try:
            return self._classify(response, start)
        except httpx.HTTPError as exc:  # while reading the body
            return self._request_failure(exc, response.status_code, start)
        finally:
            response.close()

    def _elapsed(self, start: float) -> int:
        return max(0, round((self._perf_counter() - start) * 1000))

    def _request_failure(
        self, exc: httpx.HTTPError, status: int | None, start: float
    ) -> ProviderReply:
        latency = self._elapsed(start)
        if isinstance(exc, httpx.TimeoutException):
            return ProviderReply(ReplyKind.TIMEOUT, status, latency, reason="TIMEOUT")
        if isinstance(exc, httpx.DecodingError):  # e.g. a body that is not valid gzip
            return ProviderReply(ReplyKind.INVALID, status, latency, reason="BODY_UNDECODABLE")
        if isinstance(exc, httpx.TransportError):
            return ProviderReply(ReplyKind.TRANSIENT, status, latency, reason="CONNECTION_ERROR")
        return ProviderReply(ReplyKind.FATAL, status, latency, reason="REQUEST_ERROR")

    def _classify(self, response: httpx.Response, start: float) -> ProviderReply:
        status = response.status_code
        if 200 <= status < 300:
            response.read()  # decoding errors surface here, with the status known
        latency = self._elapsed(start)
        if status == 429 or status == 408 or status >= 500:
            return ProviderReply(
                ReplyKind.TRANSIENT,
                http_status=status,
                latency_ms=latency,
                reason=f"HTTP_{status}",
                retry_after_s=_retry_after(response.headers),
                diagnostics=_diagnostics(response),
            )
        if 300 <= status < 400:
            return ProviderReply(
                ReplyKind.FATAL,
                status,
                latency,
                reason="REDIRECT_NOT_FOLLOWED",
                diagnostics=_diagnostics(response),
            )
        if not 200 <= status < 300:
            return ProviderReply(
                ReplyKind.FATAL,
                status,
                latency,
                reason=f"HTTP_{status}",
                diagnostics=_error_body_diagnostics(response),
            )
        content = response.content
        diagnostics = _diagnostics(response, len(content))

        def invalid(reason: str, guardrail: PlatformGuardrail | None = None) -> ProviderReply:
            return ProviderReply(
                ReplyKind.INVALID,
                status,
                latency,
                reason=reason,
                guardrail=guardrail,
                diagnostics=diagnostics,
            )

        if len(content) > MAX_BODY_BYTES:
            return invalid("BODY_TOO_LARGE")
        try:
            body = json.loads(content)
        except (ValueError, RecursionError):  # RecursionError: deeply nested body
            return invalid("BODY_NOT_JSON")
        readable, guardrail = _platform_guardrail(body)
        if not readable:
            return invalid("GUARDRAIL_UNREADABLE")
        if guardrail is not None and guardrail.blocked:
            return ProviderReply(
                ReplyKind.PLATFORM_BLOCKED,
                status,
                latency,
                reason="PLATFORM_GUARDRAIL_BLOCKED",
                guardrail=guardrail,
                diagnostics=diagnostics,
            )
        text = _answer_text(body)
        if text is None:
            return invalid("ANSWER_PATH_MISSING", guardrail)
        return ProviderReply(
            ReplyKind.OK, status, latency, text=text, guardrail=guardrail, diagnostics=diagnostics
        )
