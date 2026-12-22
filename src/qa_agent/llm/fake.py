"""FakeProvider: scripted replies for tests (no network, NFR-004)."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from typing import Any

from qa_agent.llm.provider import PROMPT_VERSION, ProviderReply, ReplyKind

Script = Callable[[str], ProviderReply]


def ok(answer: str | Any, *, latency_ms: int = 1) -> ProviderReply:
    """HTTP 200 carrying ``answer`` (a str is used as is, anything else is JSON-encoded)."""
    text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
    return ProviderReply(ReplyKind.OK, http_status=200, latency_ms=latency_ms, text=text)


def failure(
    kind: ReplyKind,
    http_status: int | None = None,
    *,
    reason: str = "FAKE",
    retry_after_s: float | None = None,
) -> ProviderReply:
    if kind is ReplyKind.OK:
        raise ValueError("use ok() for successful replies")
    return ProviderReply(
        kind, http_status=http_status, latency_ms=1, reason=reason, retry_after_s=retry_after_s
    )


class FakeProvider:
    """Returns the scripted replies in order (or the result of a function of the payload).

    ``payloads`` keeps what was transmitted, so tests can check that only guarded,
    masked payloads reach a provider.
    """

    name = "fake"

    def __init__(
        self,
        replies: Iterable[ProviderReply] | Script,
        *,
        release_version: str = "fake-release",
        prompt_version: str = PROMPT_VERSION,
    ) -> None:
        self._script: Script | None = replies if callable(replies) else None
        self._queue: list[ProviderReply] = [] if callable(replies) else list(replies)
        self._release_version = release_version
        self._prompt_version = prompt_version
        self.payloads: list[str] = []

    @property
    def release_version(self) -> str:
        return self._release_version

    @property
    def prompt_version(self) -> str:
        return self._prompt_version

    def transmit(self, payload: str) -> ProviderReply:
        self.payloads.append(payload)
        if self._script is not None:
            return self._script(payload)
        if not self._queue:
            raise AssertionError("FakeProvider: no scripted reply left")
        return self._queue.pop(0)
