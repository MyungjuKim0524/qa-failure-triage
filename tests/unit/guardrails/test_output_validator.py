"""Output guardrail Validator (T-110): JSON, schema, value sets, grounding (AC-023) and the
PII re-scan (PRIV-003, AC-036). Synthetic data only."""

from __future__ import annotations

import json
import re

import pytest
from guardrail_corpus import CORPUS, corpus_environ
from output_guardrail_cases import BASES, CASES, PACK_DIR, answer_text, detectors, load_pack

from qa_agent.domain.models import AnalysisOutcome, Category, EvidencePack
from qa_agent.guardrails import validate_output
from qa_agent.guardrails.detectors import Detector, DetectorKind, detect
from qa_agent.guardrails.validator import (
    FILE_NOT_IN_PACK,
    OUTPUT_PII_RESIDUAL,
    OUTPUT_PII_UNMASKABLE,
    Validation,
    pack_paths,
)

EXPECTED = json.loads((PACK_DIR / "expected.json").read_text(encoding="utf-8"))
DETECTORS = detectors()
CORPUS_DETECTORS = detectors(corpus_environ())
PACK01 = load_pack("pack-01-product-defect.json")
PACK05 = load_pack("pack-05-injection.json")


def run(answer: dict | str, pack: EvidencePack = PACK01, dets=DETECTORS) -> Validation:
    text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
    return validate_output(text, pack, detectors=dets)


def base01(**patch) -> dict:
    return {**BASES["pack-01"], **patch}


def output_strings(validation: Validation) -> list[str]:
    assert validation.output is not None
    data = validation.output.model_dump(mode="json")
    return [
        s for v in data.values() for s in (v if isinstance(v, list) else [v]) if isinstance(s, str)
    ]


# --------------------------------------------------------------- fixture-driven cases
@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_output_case(case):
    validation = run(answer_text(case), load_pack(case["pack"]))
    assert validation.outcome is AnalysisOutcome(case["expect"]), case["id"]
    assert validation.reason == case["reason"], case["id"]
    if validation.outcome is AnalysisOutcome.ACCEPTED:
        strings = output_strings(validation)
        for leak in case.get("leaks", []):
            assert all(leak not in s for s in strings), case["id"]
        assert all(detect(s, DETECTORS) == [] for s in strings)
        assert sorted(validation.mask_counts) == sorted(case.get("masked_kinds", []))
        assert validation.masked is bool(case.get("masked_kinds"))
    else:
        assert validation.output is None and validation.mask_counts == {}


def test_output_cases_cover_every_rejection_reason():
    reasons = {c["reason"] for c in CASES if c["reason"]}
    assert reasons >= {
        "NOT_TRIAGE_JSON",
        "SCHEMA_STRICT",
        "CATEGORY_NOT_ALLOWED",
        "INSUFFICIENT_NOT_LOW",
        "BLANK_TEXT",
        "REF_NOT_IN_PACK",
        "FILE_NOT_IN_PACK",
    }
    ids = [c["id"] for c in CASES]
    assert len(ids) == len(set(ids))


def test_valid_answer_is_accepted_unchanged():
    validation = run(base01())
    assert validation.outcome is AnalysisOutcome.ACCEPTED and validation.reason is None
    assert validation.output.model_dump(mode="json") == base01()
    assert validation.mask_counts == {} and not validation.masked


# ---------------------------------------------------------------------- value sets
def test_category_must_be_in_the_packs_allowed_categories():
    data = PACK01.model_dump(mode="json")
    data["allowed_categories"] = ["TEST_DEFECT", "TO_INVESTIGATE"]
    narrow = EvidencePack.model_validate(data)
    assert run(base01(), narrow).reason == "CATEGORY_NOT_ALLOWED"
    assert run(base01(category="TEST_DEFECT"), narrow).outcome is AnalysisOutcome.ACCEPTED


def test_not_run_is_rejected_even_when_a_pack_allows_it():
    data = PACK01.model_dump(mode="json")
    data["allowed_categories"] = [c.value for c in Category]
    every = EvidencePack.model_validate(data)
    validation = run(base01(category="NOT_RUN"), every)
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == "CATEGORY_NOT_ALLOWED"


@pytest.mark.parametrize("confidence", ["MEDIUM", "HIGH"])
def test_insufficient_evidence_requires_low_confidence(confidence):
    answer = base01(category="TO_INVESTIGATE", insufficient_evidence=True, confidence=confidence)
    assert run(answer).reason == "INSUFFICIENT_NOT_LOW"
    answer["confidence"] = "LOW"
    assert run(answer).outcome is AnalysisOutcome.ACCEPTED


@pytest.mark.parametrize(
    "patch",
    [
        {"insufficient_evidence": "false"},
        {"insufficient_evidence": 1},
        {"insufficient_evidence": None},
        {"confidence": "high"},
        {"hypothesis": 12},
        {"evidence_refs": "E1"},
        {"evidence_refs": [1]},
        {"suspected_files": "backend/app/services/template_render.py"},
        {"suspected_files": None},
        {"category": None},
    ],
)
def test_wrong_json_types_are_provider_invalid(patch):
    validation = run(base01(**patch))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason in {"SCHEMA_STRICT", "NOT_TRIAGE_JSON"}


def test_lax_coercion_alone_would_accept_a_string_bool():
    """The strict check is what rejects it: the lax parse alone accepts "false"."""
    from qa_agent.guardrails import parse_triage_output

    text = json.dumps(base01(insufficient_evidence="false"))
    assert parse_triage_output(text) is not None
    assert run(text).reason == "SCHEMA_STRICT"


# ------------------------------------------------------------------------ AC-023
@pytest.mark.parametrize("refs", [["E9"], ["E1", "E9"], ["e1"], ["E1 "], ["E01"], [""], ["E"]])
def test_refs_outside_the_pack_are_ungrounded(refs):
    validation = run(base01(evidence_refs=refs))
    assert validation.outcome is AnalysisOutcome.REJECTED_UNGROUNDED
    assert validation.reason == "REF_NOT_IN_PACK" and validation.output is None


def test_every_pack_ref_is_accepted():
    validation = run(base01(evidence_refs=[e.ref for e in PACK01.evidence]))
    assert validation.outcome is AnalysisOutcome.ACCEPTED


def _valid_for(name: str) -> dict:
    exp = EXPECTED["packs"][name]
    insufficient = exp["expected_insufficient_evidence"]
    return {
        "category": exp["expected_category"],
        "hypothesis": "합성 가설 문장이다.",
        "evidence_refs": exp["should_cite_any_of"],
        "suspected_files": [],
        "confidence": "LOW" if insufficient else "MEDIUM",
        "next_check": "합성 확인 문장이다.",
        "insufficient_evidence": insufficient,
    }


def _in_source_or_text(pack: EvidencePack, path: str) -> bool:
    """Independent oracle: ``path`` occurs in an evidence source or text and is not part
    of a longer path (e.g. not the tail of ``frontend/<path>``)."""
    pattern = re.compile(rf"(?<![\w./+-]){re.escape(path)}(?![\w/-])")
    return any(pattern.search(e.source) or pattern.search(e.text) for e in pack.evidence)


@pytest.mark.parametrize("name", sorted(EXPECTED["packs"]))
def test_expected_pack_paths_are_grounded_only_in_evidence(name):
    """Paths of expected.json that appear in an evidence source or text are accepted.
    A path that appears only in cluster.test_key (or there and as the tail of a longer
    evidence path) is not: the prompt allows only paths that "appear verbatim in the
    source or text of the pack" (stricter reading)."""
    pack = load_pack(name)
    assert run(_valid_for(name), pack).outcome is AnalysisOutcome.ACCEPTED
    for path in EXPECTED["packs"][name]["paths_in_pack"]:
        validation = run({**_valid_for(name), "suspected_files": [path]}, pack)
        if _in_source_or_text(pack, path):
            assert validation.outcome is AnalysisOutcome.ACCEPTED, path
        else:
            assert path in pack.cluster.test_key
            assert validation.reason == FILE_NOT_IN_PACK, path


def test_test_key_only_paths_are_exactly_the_documented_two():
    only_key = sorted(
        (name, path)
        for name, exp in EXPECTED["packs"].items()
        for path in exp["paths_in_pack"]
        if not _in_source_or_text(load_pack(name), path)
    )
    assert only_key == [
        ("pack-02-test-defect.json", "src/components/__tests__/MessageComposer.test.tsx"),
        ("pack-04-insufficient.json", "e2e/schedule.spec.ts"),
    ]


@pytest.mark.parametrize(
    "path",
    [
        "services/template_render.py",  # suffix of a pack path
        "backend/app/services/template_render.py/",  # trailing slash
        "backend/app/services/template_render.pyc",  # superstring
        "Backend/app/services/template_render.py",  # case
        "backend\\app\\services\\template_render.py",  # other separator
        "./backend/app/services/template_render.py",
        "backend/app/services",  # directory prefix
        "AssertionError",  # a word of the pack, not a path
        "MATH-101",
        "TEST_USER_01",
        "",
        " ",
    ],
)
def test_files_not_verbatim_pack_paths_are_ungrounded(path):
    validation = run(base01(suspected_files=[path]))
    assert validation.outcome is AnalysisOutcome.REJECTED_UNGROUNDED
    assert validation.reason == FILE_NOT_IN_PACK


def test_pack_path_tokens():
    paths = pack_paths(PACK01)
    assert "backend/app/services/template_render.py" in paths  # from a diff source
    assert "tests/unit/test_template_render.py" in paths  # from a stack excerpt text
    assert "pytest-backend.xml" in paths  # file-extension token in a junit source
    assert "AssertionError" not in paths and "MATH-101" not in paths
    assert not any(":" in p or "#" in p or "\\" in p for p in paths)


def _pack_with_text(text: str, source: str = "log:job/step#L1-L2") -> EvidencePack:
    data = PACK01.model_dump(mode="json")
    data["evidence"] = [{"ref": "E1", "kind": "log_excerpt", "source": source, "text": text}]
    return EvidencePack.model_validate(data)


def test_pack_path_variants_and_masking_cuts():
    pack = _pack_with_text(
        "+src/app/new_module.py changed\n"
        "see docs/guide.md.\n"
        "/home/runner/[MASKED:EMAIL]/app/main.py\n"
        "[MASKED:WINDOWS_USER_PATH]/repo/x.py and lib/[MASKED:EMAIL]"
    )
    paths = pack_paths(pack)
    # Tokens touching a masking marker were cut by masking and are not pack paths
    # (neither the pieces nor the pieces joined around the marker).
    assert paths == {
        "job/step",
        "+src/app/new_module.py",
        "src/app/new_module.py",
        "docs/guide.md.",
        "docs/guide.md",
    }
    for cut in ["/home/runner/\x00/app/main.py", "/home/runner//app/main.py", "lib/"]:
        validation = run(base01(evidence_refs=["E1"], suspected_files=[cut]), pack)
        assert validation.reason == FILE_NOT_IN_PACK, cut


def test_pack_paths_ignore_cluster_test_key():
    pack = _pack_with_text("no paths here")
    assert pack.cluster.test_key.split("::")[1] not in pack_paths(pack)


# ------------------------------------------------------------------------ AC-036
CASES_BY_ID = {c["id"]: c for c in CORPUS["cases"]}


@pytest.mark.parametrize("field", ["hypothesis", "next_check"])
@pytest.mark.parametrize("case", CORPUS["cases"], ids=lambda c: c["id"])
def test_every_input_corpus_case_is_masked_in_the_output(case, field):
    """The same detectors as the input guardrail: every PRIV-001 corpus case placed in
    an answer text is masked before the output is returned (and so stored)."""
    validation = run(base01(**{field: case["text"]}), dets=CORPUS_DETECTORS)
    assert validation.outcome is AnalysisOutcome.ACCEPTED, case["id"]
    value = getattr(validation.output, field)
    for secret in case["secrets"]:
        assert secret not in value, case["id"]
    assert detect(value, CORPUS_DETECTORS) == []
    assert validation.masked and validation.mask_counts
    if case["kind"] != "MIXED":
        assert validation.mask_counts.get(case["kind"], 0) >= 1, case["id"]


@pytest.mark.parametrize("keep", CORPUS["keep"], ids=lambda k: k["id"])
def test_keep_texts_are_not_masked_or_flagged(keep):
    validation = run(base01(hypothesis=keep["text"]), dets=CORPUS_DETECTORS)
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    assert validation.output.hypothesis == keep["text"]
    assert not validation.masked


def test_secret_env_value_in_the_answer_is_masked():
    secret = "SYNTHoutput-secret-0001"
    dets = detectors({"QA_BEMYAGENT_API_KEY": secret})
    validation = run(base01(next_check=f"키 {secret} 로 재시도한다."), dets=dets)
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    assert secret not in validation.output.next_check
    assert validation.mask_counts == {"SECRET_ENV_VALUE": 1}
    # Without the configured value the same text is not a finding (exact-value detector).
    assert run(base01(next_check=f"키 {secret} 로 재시도한다.")).mask_counts == {}


def test_mask_counts_sum_over_all_fields():
    validation = run(
        base01(hypothesis="a.user@corp.example 실패(E1)", next_check="010-0000-0000 확인")
    )
    assert validation.mask_counts == {"EMAIL": 1, "PHONE": 1}


def test_masking_that_breaks_the_length_limit_is_not_accepted():
    hypothesis = "가" * 588 + " q@c.example"
    assert len(hypothesis) == 600
    validation = run(base01(hypothesis=hypothesis))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == OUTPUT_PII_UNMASKABLE


def test_residual_after_masking_is_not_accepted():
    """If masking leaves (or creates) a finding, the output is not returned."""
    tail = Detector(DetectorKind.SECRET_KV, re.compile(r"\]tail"))
    value = Detector(DetectorKind.EMAIL, re.compile(r"SECRETX"))
    validation = run(base01(next_check="SECRETXtail"), dets=(tail, value))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == OUTPUT_PII_RESIDUAL


def test_empty_detector_set_is_refused():
    with pytest.raises(ValueError, match="input guardrail detectors"):
        validate_output(json.dumps(base01()), PACK01, detectors=())


def test_validation_invariants():
    out = run(base01()).output
    with pytest.raises(ValueError):
        Validation(AnalysisOutcome.PROVIDER_INVALID, reason="X", mask_counts={"EMAIL": 1})
    with pytest.raises(ValueError):
        Validation(AnalysisOutcome.REJECTED_UNGROUNDED, out)
    with pytest.raises(ValueError):
        Validation(AnalysisOutcome.BLOCKED_BY_GUARDRAIL)
    assert Validation(AnalysisOutcome.ACCEPTED, out, mask_counts={"EMAIL": 1}).masked
