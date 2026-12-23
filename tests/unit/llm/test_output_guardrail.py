"""TriageAnalyzer always applies the output guardrail before anything is stored
(T-110, AC-021, AC-023, AC-036; closes the REV-005 gap: ACCEPTED output stored without
the PRIV-003 re-scan). Synthetic data only; FakeProvider, no network."""

from __future__ import annotations

import json

import pytest
from llm_fixtures import SYNTH_KEY, VALID_OUTPUT, read_jsonl

from qa_agent.domain.models import AnalysisOutcome, Category, EvidencePack
from qa_agent.guardrails import Validation
from qa_agent.llm import FakeProvider, schema_validator
from qa_agent.llm.fake import ok

PII_EMAIL = "fixture.parent@academy.example"
PII_PHONE = "010-0000-0000"


def with_text(pack: EvidencePack, extra: str) -> EvidencePack:
    data = pack.model_dump(mode="json")
    data["evidence"][0]["text"] += extra
    return EvidencePack.model_validate(data)


def answer(**patch) -> dict:
    return {**VALID_OUTPUT, **patch}


# ------------------------------------------------------------------ PRIV-003 / AC-036
@pytest.mark.parametrize("validator", [None, schema_validator], ids=["default", "schema-extra"])
def test_pii_in_an_accepted_answer_is_masked_before_it_is_stored(make_analyzer, pack01, validator):
    """REV-005: with the old schema-only validator injected, the output is still re-scanned."""
    reply = answer(
        hypothesis=f"E1 알림이 {PII_EMAIL} 로 갔다(E3).",
        next_check=f"{PII_PHONE} 와 키 {SYNTH_KEY} 를 확인한다.",
    )
    analyzer = make_analyzer(FakeProvider([ok(reply)]), validator=validator)
    result = analyzer.analyze(pack01)

    assert result.outcome is AnalysisOutcome.ACCEPTED
    stored = analyzer.analysis_log_path.read_text(encoding="utf-8")
    for leak in (PII_EMAIL, PII_PHONE, SYNTH_KEY):
        assert leak not in stored
        assert leak not in result.output.hypothesis and leak not in result.output.next_check
    (rec,) = read_jsonl(analyzer.analysis_log_path)
    assert rec["output_masked"] is True
    assert rec["output_mask_counts"] == {"EMAIL": 1, "PHONE": 1, "SECRET_ENV_VALUE": 1}
    assert rec["output"]["hypothesis"] == "E1 알림이 [MASKED:EMAIL] 로 갔다(E3)."
    assert rec["output"] == result.output.model_dump(mode="json")
    assert result.attempts[0].output_masked


def test_clean_answer_is_not_flagged(make_analyzer, pack01):
    analyzer = make_analyzer(FakeProvider([ok(VALID_OUTPUT)]))
    analyzer.analyze(pack01)
    (rec,) = read_jsonl(analyzer.analysis_log_path)
    assert rec["output_masked"] is False and rec["output_mask_counts"] == {}


def test_rejected_attempts_store_no_output_and_no_flag(make_analyzer, pack01):
    bad = answer(evidence_refs=["E9"], hypothesis=f"{PII_EMAIL} (E9)")
    analyzer = make_analyzer(FakeProvider([ok(bad)]))
    analyzer.analyze(pack01)
    (rec,) = read_jsonl(analyzer.analysis_log_path)
    assert rec["output"] is None and rec["output_masked"] is False
    assert PII_EMAIL not in analyzer.analysis_log_path.read_text(encoding="utf-8")


def test_secret_env_added_after_construction_is_masked_in_the_output(make_analyzer, pack01):
    """The re-scan builds its detectors per call from sanitizer.toml, like the gate."""
    environ: dict[str, str] = {}
    secret = "SYNTHdatabase-value-0002"
    analyzer = make_analyzer(
        FakeProvider([ok(answer(next_check=f"{secret} 확인"))]), environ=environ
    )
    environ["QA_DATABASE_URL"] = secret
    result = analyzer.analyze(pack01)
    assert result.outcome is AnalysisOutcome.ACCEPTED
    assert secret not in result.output.next_check
    assert result.attempts[0].output_mask_counts == {"SECRET_ENV_VALUE": 1}


def test_extra_validator_output_object_is_never_stored(make_analyzer, pack01):
    """An injected validator that accepts with its own (unmasked) output cannot replace
    the guardrail's masked output."""
    reply = answer(hypothesis=f"{PII_EMAIL} (E1)")

    def sneaky(text: str, pack: EvidencePack) -> Validation:
        return schema_validator(text, pack)  # ACCEPTED with the raw, unmasked output

    analyzer = make_analyzer(FakeProvider([ok(reply)]), validator=sneaky)
    result = analyzer.analyze(pack01)
    assert result.outcome is AnalysisOutcome.ACCEPTED
    assert PII_EMAIL not in result.output.hypothesis
    assert PII_EMAIL not in analyzer.analysis_log_path.read_text(encoding="utf-8")


def test_extra_validator_cannot_accept_what_the_guardrail_rejects(make_analyzer, pack01):
    calls = []

    def always_accept(text: str, pack: EvidencePack) -> Validation:
        calls.append(text)
        return Validation(
            AnalysisOutcome.ACCEPTED, schema_validator(json.dumps(VALID_OUTPUT), pack).output
        )

    provider = FakeProvider([ok(answer(evidence_refs=["E9"]))])
    result = make_analyzer(provider, validator=always_accept).analyze(pack01)
    assert result.outcome is AnalysisOutcome.REJECTED_UNGROUNDED
    assert calls == []  # not consulted after a rejection


# ------------------------------------------------------------------------ AC-023
@pytest.mark.parametrize(
    "patch, reason",
    [
        ({"evidence_refs": ["E1", "E9"]}, "REF_NOT_IN_PACK"),
        ({"suspected_files": ["backend/app/services/missing.py"]}, "FILE_NOT_IN_PACK"),
    ],
)
def test_ungrounded_answer_is_rejected_not_retried_and_not_shown(
    make_analyzer, pack01, patch, reason
):
    provider = FakeProvider([ok(answer(**patch))])
    analyzer = make_analyzer(provider)
    result = analyzer.analyze(pack01, run_id="run-u")

    assert len(provider.payloads) == 1
    assert result.outcome is AnalysisOutcome.REJECTED_UNGROUNDED
    assert result.output is None and result.category is Category.TO_INVESTIGATE
    (rec,) = read_jsonl(analyzer.analysis_log_path)
    assert rec["outcome"] == "REJECTED_UNGROUNDED" and rec["reason"] == reason
    assert rec["output"] is None


def test_grounding_uses_the_transmitted_pack_not_the_original(make_analyzer, pack01):
    """A path that only the original pack contains (masked before sending) is not grounded."""
    original_path = f"/home/runner/{PII_EMAIL}/app/main.py"
    pack = with_text(pack01, f"\nloaded {original_path}")
    provider = FakeProvider([ok(answer(suspected_files=[original_path]))])
    result = make_analyzer(provider).analyze(pack)

    assert original_path not in provider.payloads[0]
    assert result.outcome is AnalysisOutcome.REJECTED_UNGROUNDED
    assert result.attempts[0].reason == "FILE_NOT_IN_PACK"


def test_category_outside_allowed_categories_is_invalid_and_retried(make_analyzer, pack01):
    data = pack01.model_dump(mode="json")
    data["allowed_categories"] = ["TEST_DEFECT", "TO_INVESTIGATE"]
    narrow = EvidencePack.model_validate(data)
    provider = FakeProvider([ok(VALID_OUTPUT), ok(answer(category="TEST_DEFECT"))])
    result = make_analyzer(provider).analyze(narrow)
    assert [r.reason for r in result.attempts] == ["CATEGORY_NOT_ALLOWED", None]
    assert result.outcome is AnalysisOutcome.ACCEPTED
    assert result.category is Category.TEST_DEFECT


# ------------------------------------------------------------------ fail closed
def test_missing_transmitted_payload_fails_closed(make_analyzer):
    analyzer = make_analyzer(FakeProvider([]))
    validation = analyzer._validate(json.dumps(VALID_OUTPUT), None)
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == "VALIDATOR_ERROR"


def test_output_guardrail_exception_fails_closed(make_analyzer, pack01, monkeypatch):
    import qa_agent.llm.analysis as analysis

    def boom(*args, **kwargs):
        raise RuntimeError("guardrail bug")

    monkeypatch.setattr(analysis, "validate_output", boom)
    result = make_analyzer(FakeProvider([ok(VALID_OUTPUT)] * 2)).analyze(pack01)
    assert result.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert {r.reason for r in result.attempts} == {"VALIDATOR_ERROR"}
    assert result.output is None


def test_sent_payload_is_not_kept_after_an_attempt(make_analyzer, pack01):
    analyzer = make_analyzer(FakeProvider([ok(VALID_OUTPUT)]))
    analyzer.analyze(pack01)
    assert analyzer._sent_payload is None
