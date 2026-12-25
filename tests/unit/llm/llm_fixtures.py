"""Shared constants and helpers for LLM adapter tests. Synthetic values only.

Kept in a uniquely named module (not ``conftest``) so that test modules can import it
regardless of collection order; ``conftest`` would clash with other test directories'
``conftest`` modules (see ``tests/unit/guardrails/guardrail_corpus.py``).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import httpx

from qa_agent.domain.models import (
    CheckResult,
    CheckStatus,
    Counts,
    EvidencePack,
    RunVerdict,
    Verdict,
)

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


def _load_by_path(name: str, path: Path) -> ModuleType:
    """Import a helper module by file path (independent of pytest's sys.path order)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Synthetic output-guardrail cases shared with tests/unit/guardrails.
OUTPUT_CASES = _load_by_path(
    "llm_output_guardrail_cases",
    ROOT / "tests" / "unit" / "guardrails" / "output_guardrail_cases.py",
)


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


# Run state fixed before the LLM step (AC-024 tests). Synthetic.
CHECKS = (
    CheckResult(
        check_id="backend-unit",
        required=True,
        status=CheckStatus.FAIL,
        counts=Counts(total=3, passed=2, failed=1, errors=0, skipped=0),
    ),
    CheckResult(
        check_id="frontend-vitest",
        required=True,
        status=CheckStatus.PASS,
        counts=Counts(total=5, passed=5, failed=0, errors=0, skipped=0),
    ),
    CheckResult(check_id="e2e", required=True, status=CheckStatus.NOT_RUN, reason="job_missing"),
    CheckResult(check_id="lint", required=False, status=CheckStatus.NA, reason="not_configured"),
)
VERDICT = RunVerdict(
    verdict=Verdict.FAIL,
    reasons=["backend-unit: FAIL", "e2e: NOT_RUN"],
    policy_version="policy-synthetic-1",
    rule_version="rules-synthetic-1",
)


def reference_judge(checks: tuple[CheckResult, ...]) -> Verdict:
    """Test-local reference: FAIL > BLOCKED > PASS (no flaky data here)."""
    if any(c.status is CheckStatus.FAIL for c in checks):
        return Verdict.FAIL
    if any(c.required and c.status is CheckStatus.NOT_RUN for c in checks):
        return Verdict.BLOCKED
    return Verdict.PASS


def snapshot() -> str:
    return json.dumps(
        {
            "checks": [c.model_dump(mode="json") for c in CHECKS],
            "verdict": VERDICT.model_dump(mode="json"),
        },
        sort_keys=True,
    )


BEFORE = snapshot()


def run_state_ids() -> tuple:
    return (id(CHECKS), tuple(id(c) for c in CHECKS), id(VERDICT), id(VERDICT.reasons))


BEFORE_IDS = run_state_ids()


# ------------------------------------------------------------------ T-109b helpers
REPLAY_DIR = ROOT / "examples" / "replay"
RECORDINGS_DIR = REPLAY_DIR / "recordings"
PROBE_PACK = REPLAY_DIR / "probes" / "pack-05-no-injection.json"

# Synthetic stand-ins for ids the platform returns (never real ones).
SYNTH_SESSION_ID = "00000000-0000-4000-8000-00000000c0de"
SYNTH_DECISION_ID = "synthdecision-0000-0001"
SYNTH_CHECKSUM = "synthchecksum0000000000000000001"


def platform_guardrail(blocked: bool = False, action: str = "allow") -> dict:
    """``guardrail`` object shaped like the T-108 spike responses (synthetic values)."""

    def side() -> dict:
        return {
            "status": "applied",
            "action": action,
            "model": "synth-guard",
            "route": "synth-route",
            "fallback_used": False,
            "latency_ms": 12.5,
            "policy_version": 1,
            "decision_id": SYNTH_DECISION_ID,
            "categories": [],
        }

    return {
        "blocked": blocked,
        "input": side(),
        "output": side(),
        "policy_version": 1,
        "policy_checksum": SYNTH_CHECKSUM,
    }


def spike_envelope(text: object, *, echo: str = "", guardrail: object = None) -> dict:
    """Response body shaped like the T-108 spike: the pack echoed back, a session id,
    the answer at the canonical path and a platform ``guardrail``."""
    body = {
        "outputs": [
            {
                "inputs": {"input_value": echo},
                "outputs": [
                    {"results": {"message": {"text": text, "session_id": SYNTH_SESSION_ID}}}
                ],
            }
        ],
        "session_id": SYNTH_SESSION_ID,
    }
    body["guardrail"] = platform_guardrail() if guardrail is None else guardrail
    return body


def fenced(answer: dict) -> str:
    """Answer text as the platform returns it: one whole ```json fence (MEAS-001)."""
    return "```json\n" + json.dumps(answer, ensure_ascii=False, indent=2) + "\n```"
