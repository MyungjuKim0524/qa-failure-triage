"""Shared constants and helpers for LLM adapter tests. Synthetic values only.

Kept in a uniquely named module (not ``conftest``) so that test modules can import it
regardless of collection order; ``conftest`` would clash with other test directories'
``conftest`` modules (see ``tests/unit/guardrails/guardrail_corpus.py``).
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from qa_agent.domain.models import EvidencePack

ROOT = Path(__file__).resolve().parents[3]
PACK_DIR = ROOT / "tests" / "fixtures" / "packs"
SANITIZER_CONFIG = ROOT / "config" / "sanitizer.toml"

# Synthetic stand-ins for the env values (never real ones).
SYNTH_KEY = "SYNTHkey-llm-0000-0001"
SYNTH_URL = "https://qa-failure-triage-0000.agent.example/agent/v1/run"
SYNTH_ENV = {"QA_BEMYAGENT_URL": SYNTH_URL, "QA_BEMYAGENT_API_KEY": SYNTH_KEY}

VALID_OUTPUT = {
    "category": "PRODUCT_DEFECT",
    "hypothesis": "E3 stops after the first placeholder, so {course} stays unreplaced (E1).",
    "evidence_refs": ["E1", "E3"],
    "suspected_files": ["backend/app/services/template_render.py"],
    "confidence": "HIGH",
    "next_check": "Remove the break in E3 and rerun the template test.",
    "insufficient_evidence": False,
}


class FakeTime:
    """Monotonic clock whose sleep advances time and is recorded."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def load_pack(name: str) -> EvidencePack:
    return EvidencePack.model_validate_json((PACK_DIR / name).read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


class _RawBody(httpx.SyncByteStream):
    """Undecoded body as a real transport delivers it (decoded only when read)."""

    def __init__(self, data: bytes) -> None:
        self.data = data

    def __iter__(self):
        yield self.data


def _broken_gzip(request: httpx.Request) -> httpx.Response:
    # As in the review reproduction: httpx decodes ``content`` while the Response is
    # created, so the error surfaces before any status is available.
    return httpx.Response(200, headers={"content-encoding": "gzip"}, content=b"not gzip at all")


def _broken_gzip_streamed(request: httpx.Request) -> httpx.Response:
    # As over the network: the status arrives first, decoding fails while reading.
    return httpx.Response(
        200, headers={"content-encoding": "gzip"}, stream=_RawBody(b"not gzip at all")
    )


def _deeply_nested(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, content=b"[" * 200_000)


# HTTP 200 bodies that cannot be read as an answer: (handler, reason, recorded status).
BAD_200_BODIES = {
    "broken-gzip": (_broken_gzip, "BODY_UNDECODABLE", None),
    "broken-gzip-streamed": (_broken_gzip_streamed, "BODY_UNDECODABLE", 200),
    "deeply-nested-json": (_deeply_nested, "BODY_NOT_JSON", 200),
}
