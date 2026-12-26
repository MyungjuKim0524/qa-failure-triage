"""Scorer handling of not-sent cases and zero-cluster runs (DEC-041, EVALUATION_PLAN §5 v0.8)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from eval_builders import b3_repeat, ci_baseline, label_rows, pred, write_dataset
from pydantic import ValidationError

from qa_agent.eval.dataset import Dataset, freeze, load_dataset
from qa_agent.eval.records import NO_BASE_DIFF, RUN_CLUSTER_LIMIT, Prediction
from qa_agent.eval.scorer import ScoreResult, ScoringError, render_result, score


def _dataset(root: Path, drop: str | None = None) -> Dataset:
    rows = [r for r in label_rows() if r["case_id"] != drop]
    labels, splits = write_dataset(root, rows)
    if drop is not None:  # keep the split file consistent with the labels
        obj = json.loads(splits.read_text(encoding="utf-8"))
        obj = {k: [c for c in v if c != drop] for k, v in obj.items()}
        splits.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8", newline="\n")
    freeze(labels, splits)
    return load_dataset(labels, splits)


def _score(ds: Dataset, rows: list[Prediction]) -> ScoreResult:
    return score(ds, rows, split="test", predictions_sha256="0" * 64)


def _not_sent_b3(case_id: str, reason: str, repeat: int = 1) -> Prediction:
    return pred(
        case_id,
        repeat=repeat,
        category="TO_INVESTIGATE",
        handled_by="LLM",
        not_sent=reason,
        raw_log_chars=1000,
        reported_verdict="FAIL",
    )


def _replace(rows: list[Prediction], new: Prediction) -> list[Prediction]:
    return [
        new if (p.case_id, p.condition, p.repeat) == (new.case_id, new.condition, new.repeat) else p
        for p in rows
    ]


def _metrics(result: ScoreResult) -> list[dict[str, object]]:
    return [c.model_dump(mode="json") for c in result.conditions]


def test_no_base_diff_leaves_every_condition_like_a_dataset_without_the_case(
    tmp_path: Path,
) -> None:
    rows = ci_baseline() + b3_repeat(1) + b3_repeat(2)
    for repeat in (1, 2):
        rows = _replace(rows, _not_sent_b3("p3", NO_BASE_DIFF, repeat))
    rows = _replace(rows, pred("p3", "B-CI", reported_verdict="FAIL", not_sent=NO_BASE_DIFF))
    result = _score(_dataset(tmp_path / "full"), rows)
    oracle = _score(
        _dataset(tmp_path / "without", drop="p3"), [p for p in rows if p.case_id != "p3"]
    )
    assert result.excluded_no_base_diff == ["p3"]
    assert (result.n_cases, result.split_cases) == (5, 6)
    assert _metrics(result) == _metrics(oracle)
    assert "p3" not in {row.case_id for row in result.cases}


def test_one_marked_row_excludes_the_case_from_every_condition(tmp_path: Path) -> None:
    rows = _replace(ci_baseline() + b3_repeat(), _not_sent_b3("p3", NO_BASE_DIFF))
    result = _score(_dataset(tmp_path), rows)  # B-CI's p3 row carries no marker
    ci = next(c for c in result.conditions if c.condition == "B-CI")
    assert ci.n_cases == 5 and result.excluded_no_base_diff == ["p3"]


def test_no_base_diff_case_with_an_outcome_elsewhere_is_refused(tmp_path: Path) -> None:
    rows = b3_repeat(1) + b3_repeat(2)
    rows = _replace(rows, _not_sent_b3("p3", NO_BASE_DIFF, 1))  # repeat 2 still ACCEPTED
    with pytest.raises(ScoringError, match="NO_BASE_DIFF have an LLM outcome"):
        _score(_dataset(tmp_path), rows)


def test_every_case_no_base_diff_is_refused(tmp_path: Path) -> None:
    rows = [
        pred(c, "B-CI", reported_verdict="FAIL", not_sent=NO_BASE_DIFF)
        for c in ("e1", "n1", "p2", "p3", "r1", "t1")
    ]
    with pytest.raises(ScoringError, match="every case"):
        _score(_dataset(tmp_path), rows)


def test_no_base_diff_rows_are_still_required(tmp_path: Path) -> None:
    rows = [p for p in _replace(b3_repeat(), _not_sent_b3("p3", NO_BASE_DIFF))]
    rows += [p for p in ci_baseline() if p.case_id != "p3"]
    with pytest.raises(ScoringError, match=r"B-CI repeat 1: missing cases \['p3'\]"):
        _score(_dataset(tmp_path), rows)


def test_cluster_limit_case_stays_in_n_as_an_abstention(tmp_path: Path) -> None:
    ds = _dataset(tmp_path)
    base = _score(ds, b3_repeat()).conditions[0].per_repeat[0]
    rows = _replace(b3_repeat(), _not_sent_b3("p2", RUN_CLUSTER_LIMIT))
    rep = _score(ds, rows).conditions[0].per_repeat[0]
    assert rep.n == base.n == 6
    assert rep.cluster_limit_cases == ["p2"] and base.cluster_limit_cases == []
    # out of the evidence-rate denominator (no attempt) ...
    assert (base.llm_attempts, rep.llm_attempts) == (4, 3)
    assert rep.evidence_valid_rate == pytest.approx(1 / 3)  # p3 ACCEPTED of p3, t1, r1
    # ... and of the rule-handled numerator (e1, n1 only)
    assert rep.rule_case_share == base.rule_case_share == pytest.approx(2 / 6)
    # an abstention in classification: p2 was PRODUCT_DEFECT and right before
    assert base.classification is not None and rep.classification is not None
    assert rep.classification.abstained == base.classification.abstained + 1
    assert rep.classification.accuracy == pytest.approx(base.classification.accuracy - 1 / 6)
    assert rep.hit_eligible == base.hit_eligible and rep.hit_at_1 < base.hit_at_1


def test_rescoring_with_not_sent_rows_is_identical(tmp_path: Path) -> None:
    ds = _dataset(tmp_path)
    rows = _replace(b3_repeat(), _not_sent_b3("p2", RUN_CLUSTER_LIMIT))
    rows = _replace(rows, _not_sent_b3("p3", NO_BASE_DIFF))
    assert render_result(_score(ds, rows)) == render_result(_score(ds, list(reversed(rows))))


def test_zero_cluster_run_counts_as_zero_clusters(tmp_path: Path) -> None:
    counts = {"p2": (2, 0), "p3": (1, 0), "t1": (1, 0), "e1": (1, 1), "n1": (0, 0), "r1": (1, 0)}
    rows = [
        p.model_copy(
            update={
                "clusters_total": counts[p.case_id][0],
                "clusters_by_rule": counts[p.case_id][1],
            }
        )
        for p in b3_repeat()
    ]
    rep = _score(_dataset(tmp_path), rows).conditions[0].per_repeat[0]
    assert rep.llm_call_reduction == pytest.approx(1 / 6)  # n1's run adds 0 and 0


@pytest.mark.parametrize(
    "fields",
    [
        {"outcome": "ACCEPTED", "handled_by": "LLM"},
        {"pack_chars": 10, "raw_log_chars": 10, "handled_by": "LLM"},
        {"suspected_files": ["a.py"], "handled_by": "LLM"},
        {"handled_by": "RULE", "category": "TO_INVESTIGATE"},
    ],
)
def test_a_not_sent_row_carries_nothing_sent(fields: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        pred("p2", not_sent=NO_BASE_DIFF, **fields)


def test_a_cluster_limit_row_abstains() -> None:
    with pytest.raises(ValidationError):
        pred("p2", not_sent=RUN_CLUSTER_LIMIT, category="PRODUCT_DEFECT", handled_by="LLM")
    pred("p2", not_sent=RUN_CLUSTER_LIMIT, category="TO_INVESTIGATE", handled_by="LLM")
    with pytest.raises(ValidationError):
        pred("p2", not_sent="SOMETHING_ELSE")


def test_zero_clusters_are_valid_but_rule_count_is_bounded() -> None:
    pred("n1", clusters_total=0, clusters_by_rule=0)
    with pytest.raises(ValidationError):
        pred("n1", clusters_total=0, clusters_by_rule=1)
