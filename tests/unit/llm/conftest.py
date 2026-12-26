"""Fixtures for LLM adapter tests (no network; MockTransport only).

Constants and helpers live in ``llm_fixtures``; this file holds fixtures only.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from llm_fixtures import SANITIZER_CONFIG, SYNTH_ENV, FakeTime, load_pack

from qa_agent.domain.models import EvidencePack
from qa_agent.llm import CallLimiter, TriageAnalyzer


@pytest.fixture
def pack01() -> EvidencePack:
    return load_pack("pack-01-product-defect.json")


@pytest.fixture
def fake_time() -> FakeTime:
    return FakeTime()


@pytest.fixture
def limiter(fake_time: FakeTime) -> CallLimiter:
    return CallLimiter(monotonic=fake_time.monotonic, sleep=fake_time.sleep)


@pytest.fixture
def make_analyzer(tmp_path: Path, limiter: CallLimiter):
    """Analyzer with the production default validator (output guardrail only)."""

    def make(provider, **kwargs) -> TriageAnalyzer:
        kwargs.setdefault("environ", dict(SYNTH_ENV))
        kwargs.setdefault("log_dir", tmp_path / "logs")
        kwargs.setdefault("clock", lambda: "2026-12-21T00:00:00+00:00")
        kwargs.setdefault("limiter", limiter)
        return TriageAnalyzer(provider, sanitizer_config=SANITIZER_CONFIG, **kwargs)

    return make


class NetworkBlocked(AssertionError):
    pass


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch):
    """Blocks every socket connection and name lookup for the test (AC-048)."""
    import socket

    def refuse(*args, **kwargs):
        raise NetworkBlocked("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    return NetworkBlocked
