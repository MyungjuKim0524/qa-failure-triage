"""Cross-check contract models against the ARCHITECTURE field tables (1:1)."""

import json
import re
from pathlib import Path

from qa_agent.domain import (
    Category,
    CheckResult,
    EvidenceItem,
    EvidencePack,
    RunVerdict,
    TestCaseResult,
    TriageOutput,
)
from qa_agent.domain.models import DeterministicFacts, PackCluster

DOC = Path(__file__).resolve().parents[3] / "docs" / "engineering" / "ARCHITECTURE.md"
TEXT = DOC.read_text(encoding="utf-8")


def _output_table_fields() -> list[str]:
    section = TEXT.split("**출력 스키마**", 1)[1].split("**출력 가드레일", 1)[0]
    return re.findall(r"^\| (\w+) \| (?:str|bool) \|", section, flags=re.M)


def _pack_example() -> dict:
    section = TEXT.split("**Evidence Pack (입력, pack_version 1)**", 1)[1]
    return json.loads(re.search(r"```json\n(.*?)```", section, flags=re.S).group(1))


def _db_columns(table: str) -> list[str]:
    block = TEXT.split("## 데이터 모델", 1)[1].split("```text", 1)[1].split("```", 1)[0]
    m = re.search(rf"^{table}\s+\((.*?)\)\s*(?:←.*)?$", block, flags=re.M | re.S)
    assert m, table
    body = re.sub(r"UNIQUE\([^)]*\)", "", re.sub(r"\s+", " ", m.group(1)))
    cols = [c.strip() for c in body.split(",") if c.strip()]
    return [re.split(r"[\s\[]", c)[0] for c in cols]


def test_output_schema_table_matches_model() -> None:
    fields = _output_table_fields()
    assert fields == [
        "category",
        "hypothesis",
        "evidence_refs",
        "suspected_files",
        "confidence",
        "next_check",
        "insufficient_evidence",
    ]
    assert set(TriageOutput.model_fields) == set(fields)


def test_evidence_pack_example_matches_models() -> None:
    example = _pack_example()
    assert set(EvidencePack.model_fields) == set(example)
    assert set(PackCluster.model_fields) == set(example["cluster"])
    assert set(DeterministicFacts.model_fields) == set(example["deterministic_facts"])
    assert set(EvidenceItem.model_fields) == set(example["evidence"][0])
    # every kind in the document is a known EvidenceKind (and vice versa)
    from qa_agent.domain import EvidenceKind

    assert {e["kind"] for e in example["evidence"]} == {k.value for k in EvidenceKind}


def test_evidence_pack_example_validates_and_roundtrips() -> None:
    example = _pack_example()
    pack = EvidencePack.model_validate(example)
    assert pack.pack_version == "1"
    assert [c.value for c in pack.allowed_categories] == example["allowed_categories"]
    assert Category.NOT_RUN not in pack.allowed_categories
    dumped = pack.model_dump(mode="json")
    assert dumped["allowed_categories"] == example["allowed_categories"]
    assert dumped["evidence"] == example["evidence"]


def test_db_tables_match_models() -> None:
    check_cols = _db_columns("check_result")
    assert {"check_id", "required", "status", "reason"} <= set(check_cols)
    assert {"check_id", "required", "status", "reason", "counts"} == set(CheckResult.model_fields)
    verdict_cols = set(_db_columns("run_verdict")) - {"ci_run_id"}
    assert verdict_cols == set(RunVerdict.model_fields)
    result_cols = set(_db_columns("test_result")) - {
        "id",
        "ci_run_id",
        "test_case_id",
        "raw_artifact_id",
    }
    case_cols = set(_db_columns("test_case")) - {"id", "repository_id"}
    assert result_cols | case_cols == set(TestCaseResult.model_fields)
