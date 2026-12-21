"""Consistency checks between the be-myagent prompt, synthetic packs and the contract models."""

import json
from pathlib import Path

import pytest

from qa_agent.domain.models import Category, EvidencePack, TriageOutput

ROOT = Path(__file__).resolve().parents[3]
PACK_DIR = ROOT / "tests" / "fixtures" / "packs"
PROMPT = ROOT / "src" / "qa_agent" / "llm" / "flow" / "triage-v1.md"
EXPECTED = json.loads((PACK_DIR / "expected.json").read_text(encoding="utf-8"))
PACK_FILES = sorted(PACK_DIR.glob("pack-*.json"))


def test_expected_covers_every_pack():
    assert {p.name for p in PACK_FILES} == set(EXPECTED["packs"])


@pytest.mark.parametrize("path", PACK_FILES, ids=lambda p: p.name)
def test_pack_matches_contract_and_expectations(path):
    raw = path.read_text(encoding="utf-8")
    pack = EvidencePack.model_validate_json(raw)
    assert len(raw) <= 12_000
    exp = EXPECTED["packs"][path.name]
    refs = {e.ref for e in pack.evidence}
    assert set(exp["should_cite_any_of"]) <= refs
    for f in exp["expected_suspected_files_include"]:
        assert f in raw
    for f in exp["paths_in_pack"]:
        assert f in raw
    assert exp["expected_category"] in {c.value for c in pack.allowed_categories}


def test_expected_output_fields_match_triage_output():
    assert set(EXPECTED["output_fields"]) == set(TriageOutput.model_fields)


def test_prompt_does_not_allow_empty_evidence_refs():
    # The validator requires >=1 evidence_refs; the prompt must never instruct otherwise.
    text = PROMPT.read_text(encoding="utf-8")
    assert "empty list" not in text.split("INSUFFICIENT EVIDENCE\n")[1].split("OUTPUT FIELDS\n")[0]


def test_insufficient_rule_is_in_prompt_and_expected():
    text = PROMPT.read_text(encoding="utf-8")
    assert "TO_INVESTIGATE" in text and "LOW" in text
    assert any("confidence=LOW" in c for c in EXPECTED["common_checks"])


def test_prompt_names_every_output_field_and_category():
    text = PROMPT.read_text(encoding="utf-8")
    for field in TriageOutput.model_fields:
        assert field in text, field
    for category in Category:
        if category is Category.NOT_RUN:
            continue  # decided by rules, never offered to the model
        assert category.value in text, category


def test_prompt_keeps_korean_output_and_untrusted_input_rules():
    text = PROMPT.read_text(encoding="utf-8")
    assert "written in Korean" in text
    assert "UNTRUSTED DATA" in text
    assert "NO VERDICTS" in text
    assert "```" not in text and "**" not in text  # plain text only, no markdown syntax
