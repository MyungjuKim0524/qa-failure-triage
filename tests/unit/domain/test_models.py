import pytest
from pydantic import ValidationError

from qa_agent.domain import (
    AnalysisOutcome,
    Category,
    CheckResult,
    CheckStatus,
    Counts,
    EvidencePack,
    RunVerdict,
    TestCaseResult,
    TestStatus,
    Tool,
    TriageOutput,
    Verdict,
)


def _counts(**kw: int) -> Counts:
    base = {"total": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0}
    base.update(kw)
    return Counts(**base)


# ---- counts invariant
def test_counts_invariant_ok() -> None:
    c = _counts(total=228, passed=227, skipped=1)
    assert c.total == 228


@pytest.mark.parametrize("bad", [{"total": 5, "passed": 4}, {"total": 1, "passed": 1, "failed": 1}])
def test_counts_invariant_violation(bad: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        _counts(**bad)


def test_counts_negative_rejected() -> None:
    with pytest.raises(ValidationError):
        _counts(total=0, passed=1, failed=-1)


def test_counts_from_statuses() -> None:
    c = Counts.from_statuses([TestStatus.PASSED, TestStatus.FAILED, TestStatus.SKIPPED])
    assert (c.total, c.passed, c.failed, c.errors, c.skipped) == (3, 1, 1, 0, 1)


# ---- check result (convention v1)
def test_check_status_values() -> None:
    assert {s.value for s in CheckStatus} == {"PASS", "FAIL", "NOT_RUN", "N/A"}


def test_check_pass_ok() -> None:
    CheckResult(
        check_id="pytest-unit",
        required=True,
        status=CheckStatus.PASS,
        counts=_counts(total=1, passed=1),
    )


def test_not_run_requires_reason() -> None:
    with pytest.raises(ValidationError):
        CheckResult(check_id="e2e", required=True, status=CheckStatus.NOT_RUN)
    CheckResult(
        check_id="e2e", required=True, status=CheckStatus.NOT_RUN, reason="evidence_expired"
    )


def test_na_rules_ac012() -> None:
    with pytest.raises(ValidationError):  # required cannot be N/A
        CheckResult(check_id="x", required=True, status=CheckStatus.NA, reason="r")
    with pytest.raises(ValidationError):  # reason mandatory
        CheckResult(check_id="x", required=False, status=CheckStatus.NA)
    CheckResult(check_id="x", required=False, status=CheckStatus.NA, reason="optional job")


def test_pass_with_failures_rejected() -> None:
    with pytest.raises(ValidationError):
        CheckResult(
            check_id="x",
            required=True,
            status=CheckStatus.PASS,
            counts=_counts(total=2, passed=1, failed=1),
        )


def test_models_are_frozen_and_forbid_extra() -> None:
    r = CheckResult(check_id="x", required=True, status=CheckStatus.FAIL)
    with pytest.raises(ValidationError):
        r.status = CheckStatus.PASS  # type: ignore[misc]
    with pytest.raises(ValidationError):
        CheckResult(check_id="x", required=True, status=CheckStatus.FAIL, bogus=1)  # type: ignore[call-arg]


# ---- enums
def test_enum_values_match_prd_glossary() -> None:
    assert {v.value for v in Verdict} == {"PASS", "FAIL", "BLOCKED", "UNSTABLE"}
    assert {s.value for s in TestStatus} == {"PASSED", "FAILED", "ERROR", "SKIPPED"}
    assert {c.value for c in Category} == {
        "PRODUCT_DEFECT",
        "TEST_DEFECT",
        "ENVIRONMENT",
        "FLAKY",
        "NOT_RUN",
        "TO_INVESTIGATE",
    }
    assert {o.value for o in AnalysisOutcome} == {
        "ACCEPTED",
        "REJECTED_UNGROUNDED",
        "PROVIDER_INVALID",
        "PROVIDER_ERROR",
        "BLOCKED_BY_GUARDRAIL",
    }


def test_test_case_and_verdict() -> None:
    TestCaseResult(test_key="a::b", tool=Tool.PYTEST, status=TestStatus.FAILED, duration_ms=3)
    v = RunVerdict(
        verdict=Verdict.BLOCKED, reasons=["e2e NOT_RUN"], policy_version="1", rule_version="1"
    )
    assert v.verdict is Verdict.BLOCKED
    with pytest.raises(ValidationError):
        TestCaseResult(test_key="", tool=Tool.PYTEST, status=TestStatus.PASSED)


# ---- contract models
PACK = {
    "pack_version": "1",
    "contract": "triage-v1",
    "cluster": {"test_key": "t", "tool": "vitest", "occurrences": 1},
    "deterministic_facts": {
        "check_status": "FAIL",
        "attempts": [{"n": 1, "status": "FAILED"}],
        "base_status": "PASSED",
        "changed_files_count": 3,
    },
    "evidence": [
        {"ref": "E1", "kind": "failure_message", "source": "junit:v.xml#c", "text": "x"},
        {"ref": "E3", "kind": "diff_hunk", "source": "git:a..b:p", "text": "y"},
    ],
    "allowed_categories": [
        "PRODUCT_DEFECT",
        "TEST_DEFECT",
        "ENVIRONMENT",
        "FLAKY",
        "TO_INVESTIGATE",
    ],
}


def test_pack_roundtrip() -> None:
    pack = EvidencePack.model_validate(PACK)
    assert pack.model_dump(mode="json") == PACK


def test_pack_rejects_unknown_field_and_version() -> None:
    with pytest.raises(ValidationError):
        EvidencePack.model_validate({**PACK, "env": {"KEY": "v"}})
    with pytest.raises(ValidationError):
        EvidencePack.model_validate({**PACK, "pack_version": "2"})


def test_pack_rejects_duplicate_and_bad_refs() -> None:
    ev = PACK["evidence"]
    with pytest.raises(ValidationError):
        EvidencePack.model_validate({**PACK, "evidence": [ev[0], ev[0]]})
    with pytest.raises(ValidationError):
        EvidencePack.model_validate({**PACK, "evidence": [{**ev[0], "ref": "X1"}]})
    with pytest.raises(ValidationError):
        EvidencePack.model_validate({**PACK, "evidence": [{**ev[0], "kind": "env_dump"}]})


OUT = {
    "category": "TEST_DEFECT",
    "hypothesis": "h",
    "evidence_refs": ["E1"],
    "suspected_files": ["a.py"],
    "confidence": "LOW",
    "next_check": "n",
    "insufficient_evidence": False,
}


def test_output_ok_and_limits() -> None:
    assert TriageOutput.model_validate(OUT).category is Category.TEST_DEFECT
    TriageOutput.model_validate({**OUT, "hypothesis": "h" * 600, "next_check": "n" * 300})
    for bad in (
        {"hypothesis": ""},
        {"hypothesis": "h" * 601},
        {"next_check": "n" * 301},
        {"evidence_refs": []},
        {"confidence": "CERTAIN"},
        {"category": "SOMETHING_ELSE"},
    ):
        with pytest.raises(ValidationError):
            TriageOutput.model_validate({**OUT, **bad})


def test_output_insufficient_requires_to_investigate() -> None:
    with pytest.raises(ValidationError):
        TriageOutput.model_validate({**OUT, "insufficient_evidence": True})
    TriageOutput.model_validate(
        {**OUT, "insufficient_evidence": True, "category": "TO_INVESTIGATE"}
    )


def test_output_cannot_carry_verdict_ac024() -> None:
    for field in ("verdict", "run_verdict", "check_status"):
        with pytest.raises(ValidationError):
            TriageOutput.model_validate({**OUT, field: "PASS"})
    assert not {"verdict", "run_verdict", "status"} & set(TriageOutput.model_fields)
