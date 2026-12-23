"""Synthetic output-guardrail cases (``tests/fixtures/guardrails/output_cases.json``).

Standalone (stdlib + qa_agent only) and uniquely named so that both the guardrail tests
and the LLM tests can use it: LLM tests load it by file path (see ``llm_fixtures``), which
does not depend on pytest's collection order.
"""

from __future__ import annotations

import json
from pathlib import Path

from qa_agent.domain.models import EvidencePack
from qa_agent.guardrails.detectors import Detector
from qa_agent.guardrails.sanitizer import detectors_from_config

ROOT = Path(__file__).resolve().parents[3]
CASES_PATH = ROOT / "tests" / "fixtures" / "guardrails" / "output_cases.json"
PACK_DIR = ROOT / "tests" / "fixtures" / "packs"
CONFIG_PATH = ROOT / "config" / "sanitizer.toml"

_RAW = json.loads(CASES_PATH.read_text(encoding="utf-8"))
BASES: dict[str, dict] = _RAW["bases"]


def load_pack(name: str) -> EvidencePack:
    return EvidencePack.model_validate_json((PACK_DIR / name).read_text(encoding="utf-8"))


def answer_text(case: dict) -> str:
    """The raw answer text of a case."""
    if "answer" in case:
        answer = case["answer"]
        return answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
    data = {**BASES[case["base"]], **case.get("patch", {})}
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if case.get("fence"):
        text = f"```json\n{text}\n```"
    return case.get("prefix", "") + text + case.get("suffix", "")


def detectors(environ: dict[str, str] | None = None) -> tuple[Detector, ...]:
    """The input guardrail's detectors (built-in + configured secret env values)."""
    return detectors_from_config(CONFIG_PATH, {} if environ is None else environ)


CASES: list[dict] = _RAW["cases"]
