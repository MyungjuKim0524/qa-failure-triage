"""Fixtures for LLM adapter tests. Synthetic values only; no network (MockTransport)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from qa_agent.domain.models import EvidencePack
from qa_agent.llm import CallLimiter, TriageAnalyzer, schema_validator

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
    def make(provider, **kwargs) -> TriageAnalyzer:
        kwargs.setdefault("validator", schema_validator)
        kwargs.setdefault("environ", dict(SYNTH_ENV))
        kwargs.setdefault("log_dir", tmp_path / "logs")
        kwargs.setdefault("clock", lambda: "2026-12-21T00:00:00+00:00")
        kwargs.setdefault("limiter", limiter)
        return TriageAnalyzer(provider, sanitizer_config=SANITIZER_CONFIG, **kwargs)

    return make
