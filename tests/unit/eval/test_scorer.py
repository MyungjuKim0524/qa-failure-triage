"""AC-032 (re-score gives identical values) and the metric definitions of EVALUATION_PLAN §4.

Hand-computed expectations are for ``b3_repeat`` over the 6 test cases:
  true PRODUCT: p2 p3 r1 | TEST: t1 | ENV: e1 | NOT_RUN: n1
  B3 says:      p2=PRODUCT p3=TEST t1=TEST e1=ENV n1=NOT_RUN r1=TO_INVESTIGATE
"""

import random
from pathlib import Path

import pytest
from eval_builders import b3_repeat, ci_baseline, label_rows, pred, write_dataset

from qa_agent.domain.models import Category
from qa_agent.eval.dataset import Dataset, freeze, load_dataset
from qa_agent.eval.scorer import (
    ResultConflictError,
    ScoringError,
    read_result,
    render_result,
    score,
    write_result,
)


@pytest.fixture
def dataset(tmp_path: Path) -> Dataset:
    labels, splits = write_dataset(tmp_path)
    freeze(labels, splits)
    return load_dataset(labels, splits)


def _score(ds: Dataset, preds, split: str = "test"):
    return score(ds, preds, split=split, predictions_sha256="0" * 64)


def _cond(result, name: str):
    return next(c for c in result.conditions if c.condition == name)


# ------------------------------------------------------------------ metric definitions
def test_classification_metrics_match_hand_computation(dataset: Dataset) -> None:
    rep = _cond(_score(dataset, b3_repeat()), "B3").per_repeat[0]
    cls = rep.classification
    assert cls is not None
    by = {c.category: c for c in cls.per_class}
    # PRODUCT: support 3, predicted 1, tp 1 -> F1 = 2*1/(3+1)
    assert (by[Category.PRODUCT_DEFECT].support, by[Category.PRODUCT_DEFECT].predicted) == (3, 1)
    assert by[Category.PRODUCT_DEFECT].f1 == 0.5
    assert by[Category.PRODUCT_DEFECT].precision == 1.0
    assert by[Category.PRODUCT_DEFECT].recall == pytest.approx(1 / 3)
    # TEST: support 1, predicted 2, tp 1 -> 2/3
    assert by[Category.TEST_DEFECT].f1 == pytest.approx(2 / 3)
    assert by[Category.ENVIRONMENT].f1 == 1.0 and by[Category.NOT_RUN].f1 == 1.0
    # FLAKY appears only in dev: no support, no prediction -> left out of the macro average
    assert by[Category.FLAKY].f1 is None and Category.FLAKY not in cls.macro_classes
    assert cls.macro_f1 == pytest.approx((0.5 + 2 / 3 + 1 + 1) / 4)
    assert cls.accuracy == pytest.approx(4 / 6)
    assert cls.abstained == 1 and cls.abstain_rate == pytest.approx(1 / 6)
    assert cls.selective_accuracy == pytest.approx(4 / 5)


def test_to_investigate_counts_as_wrong_not_as_a_class(dataset: Dataset) -> None:
    preds = [p.model_copy(update={"category": Category.TO_INVESTIGATE}) for p in b3_repeat()]
    cls = _cond(_score(dataset, preds), "B3").per_repeat[0].classification
    assert cls is not None
    assert cls.accuracy == 0.0 and cls.macro_f1 == 0.0 and cls.abstain_rate == 1.0
    assert cls.selective_accuracy is None  # nothing answered


def test_false_pass_counts_pass_reported_for_non_pass_expected(dataset: Dataset) -> None:
    result = _score(dataset, ci_baseline() + b3_repeat())
    ci = _cond(result, "B-CI").per_repeat[0]
    assert ci.false_pass == 1 and ci.false_pass_cases == ["n1"]  # green CI on a NOT_RUN case
    assert ci.classification is None  # B-CI has no categories: not applicable, not zero
    assert _cond(result, "B-CI").mean["macro_f1"] is None
    assert _cond(result, "B3").per_repeat[0].false_pass == 0
    flagged = {(r.condition, r.case_id) for r in result.cases if r.false_pass}
    assert flagged == {("B-CI", "n1")}


def test_hit_at_k_uses_label_category_and_normalised_paths(dataset: Dataset) -> None:
    rep = _cond(_score(dataset, b3_repeat()), "B3").per_repeat[0]
    # eligible: p2 p3 t1 r1. hit@1: p2, t1 -> 2/4. hit@3 adds p3 (its 2nd file) -> 3/4.
    assert rep.hit_eligible == 4
    assert rep.hit_at_1 == 0.5 and rep.hit_at_3 == 0.75

    preds = [
        p.model_copy(update={"suspected_files": [r".\src\b.py".replace(".\\", "./")]})
        if p.case_id == "p2"
        else p.model_copy(update={"suspected_files": ["src\\c.py"]})
        if p.case_id == "p3"
        else p
        for p in b3_repeat()
    ]
    rep2 = _cond(_score(dataset, preds), "B3").per_repeat[0]
    assert rep2.hit_at_1 == 0.75  # "./src/b.py" and "src\\c.py" match after normalisation


def test_evidence_valid_rate_and_outcomes(dataset: Dataset) -> None:
    rep = _cond(_score(dataset, b3_repeat()), "B3").per_repeat[0]
    # 4 responses (2 ACCEPTED, 1 REJECTED_UNGROUNDED, 1 PROVIDER_INVALID); rule cases have none
    assert rep.evidence_valid_rate == 0.5
    assert rep.outcome_counts == {
        "ACCEPTED": 2,
        "PROVIDER_INVALID": 1,
        "REJECTED_UNGROUNDED": 1,
    }


def test_rule_share_compression_latency_tokens(dataset: Dataset) -> None:
    rep = _cond(_score(dataset, b3_repeat()), "B3").per_repeat[0]
    assert rep.llm_call_reduction == pytest.approx(2 / 6)
    assert rep.compression_ratio == 10900 / 1090  # raw 10900 chars / pack 1090 chars
    assert (rep.latency.n, rep.latency.p50_ms, rep.latency.p95_ms) == (4, 200, 400)
    assert rep.tokens_estimated_total == 100


def test_groups_split_by_source_and_designer(dataset: Dataset) -> None:
    groups = _cond(_score(dataset, b3_repeat()), "B3").per_repeat[0].groups
    assert set(groups) == {
        "authored_by=INDEPENDENT",
        "authored_by=OWNER",
        "source=INJ",
        "source=REAL",
    }
    assert groups["source=REAL"].n == 1 and groups["source=REAL"].accuracy == 0.0
    assert groups["authored_by=INDEPENDENT"].n == 2  # p2 (correct) and n1 (correct)
    assert groups["authored_by=INDEPENDENT"].accuracy == 1.0
    assert groups["authored_by=OWNER"].n == 3 and groups["authored_by=OWNER"].false_pass == 0


def test_repeats_mean_and_consistency(dataset: Dataset) -> None:
    preds = b3_repeat(1) + b3_repeat(2, p3_category="PRODUCT_DEFECT") + b3_repeat(3)
    cond = _cond(_score(dataset, preds), "B3")
    assert cond.repeats == [1, 2, 3]
    # p3 is the only unstable case: 5 of 6 cases give the same category in all repeats
    assert cond.consistency == pytest.approx(5 / 6)
    f1 = [r.classification.macro_f1 for r in cond.per_repeat if r.classification]
    assert cond.mean["macro_f1"] == pytest.approx(sum(f1) / 3)
    assert cond.per_repeat[1].classification.accuracy == pytest.approx(5 / 6)


def test_single_repeat_has_no_consistency(dataset: Dataset) -> None:
    assert _cond(_score(dataset, b3_repeat()), "B3").consistency is None


def test_dev_split_scores_only_dev_cases(dataset: Dataset) -> None:
    preds = [
        pred("p1", category="PRODUCT_DEFECT", reported_verdict="FAIL"),
        pred("f1", category="FLAKY", reported_verdict="UNSTABLE"),
    ]
    cond = _cond(_score(dataset, preds, split="dev"), "B3")
    assert cond.per_repeat[0].classification.accuracy == 1.0


# ----------------------------------------------------------------- AC-032: same value again
def test_ac032_rescoring_gives_identical_result_bytes(dataset: Dataset, tmp_path: Path) -> None:
    preds = ci_baseline() + b3_repeat(1) + b3_repeat(2, p3_category="PRODUCT_DEFECT")
    first = _score(dataset, preds)
    second = _score(dataset, list(preds))
    assert render_result(first) == render_result(second)

    out = tmp_path / "scores" / "test.json"
    assert write_result(first, out) is True
    assert write_result(second, out) is False  # identical: no-op
    assert read_result(out) == first
    assert out.read_text(encoding="utf-8") == render_result(first)  # floats survive the round trip


def test_ac032_row_order_does_not_change_the_numbers(dataset: Dataset) -> None:
    preds = ci_baseline() + b3_repeat(1) + b3_repeat(2, p3_category="PRODUCT_DEFECT")
    shuffled = list(preds)
    random.Random(7).shuffle(shuffled)
    a, b = _score(dataset, preds), _score(dataset, shuffled)
    assert a.conditions == b.conditions and a.cases == b.cases


def test_ac032_label_file_order_does_not_change_the_numbers(tmp_path: Path) -> None:
    rows = label_rows()
    d1, d2 = tmp_path / "a", tmp_path / "b"
    ds = []
    for root, order in ((d1, rows), (d2, list(reversed(rows)))):
        labels, splits = write_dataset(root, order)
        freeze(labels, splits)
        ds.append(load_dataset(labels, splits))
    r1, r2 = _score(ds[0], b3_repeat()), _score(ds[1], b3_repeat())
    assert r1.conditions == r2.conditions


def test_changed_result_is_not_silently_replaced(dataset: Dataset, tmp_path: Path) -> None:
    out = tmp_path / "r.json"
    write_result(_score(dataset, b3_repeat()), out)
    other = _score(dataset, b3_repeat(p3_category="PRODUCT_DEFECT"))
    with pytest.raises(ResultConflictError):
        write_result(other, out)
    assert write_result(other, out, overwrite=True) is True


def test_result_records_hashes_and_has_no_timestamp(dataset: Dataset) -> None:
    result = _score(dataset, b3_repeat())
    assert result.labels_sha256 == dataset.labels_sha256
    assert result.splits_sha256 == dataset.splits_sha256
    text = render_result(result)
    assert "timestamp" not in text and "created_at" not in text


# ---------------------------------------------------------------------- strictness
def test_missing_case_is_refused(dataset: Dataset) -> None:
    with pytest.raises(ScoringError, match="missing cases"):
        _score(dataset, b3_repeat()[:-1])


def test_prediction_for_another_split_is_refused(dataset: Dataset) -> None:
    with pytest.raises(ScoringError, match="outside the 'test' split"):
        _score(dataset, b3_repeat() + [pred("p1", category="PRODUCT_DEFECT")])


def test_unknown_case_is_refused(dataset: Dataset) -> None:
    with pytest.raises(ScoringError, match="outside"):
        _score(dataset, b3_repeat() + [pred("nope", category="FLAKY")])


def test_duplicate_prediction_is_refused(dataset: Dataset) -> None:
    with pytest.raises(ScoringError, match="duplicate prediction"):
        _score(dataset, b3_repeat() + b3_repeat()[:1])


def test_repeat_numbers_must_be_contiguous(dataset: Dataset) -> None:
    with pytest.raises(ScoringError, match="repeats must be numbered"):
        _score(dataset, b3_repeat(1) + b3_repeat(3))


def test_incomplete_second_repeat_is_refused(dataset: Dataset) -> None:
    with pytest.raises(ScoringError, match="repeat 2: missing cases"):
        _score(dataset, b3_repeat(1) + b3_repeat(2)[:-2])


def test_partially_filled_field_is_refused(dataset: Dataset) -> None:
    preds = b3_repeat()
    preds[0] = preds[0].model_copy(update={"category": None})
    with pytest.raises(ScoringError, match="'category' is set for some cases only"):
        _score(dataset, preds)


def test_b0_may_cover_a_subset_of_cases(dataset: Dataset) -> None:
    preds = [
        pred("p2", "B0", category="PRODUCT_DEFECT"),
        pred("e1", "B0", category="ENVIRONMENT"),
    ]
    cond = _cond(_score(dataset, preds), "B0")
    assert cond.partial and cond.n_cases == 2
    assert cond.per_repeat[0].classification.accuracy == 1.0
    with pytest.raises(ScoringError, match="missing cases"):
        _score(dataset, [pred("p2", "B1", category="PRODUCT_DEFECT")])


def test_no_predictions_is_refused(dataset: Dataset) -> None:
    with pytest.raises(ScoringError, match="no predictions"):
        _score(dataset, [])
