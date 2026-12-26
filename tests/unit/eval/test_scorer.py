"""AC-032 (re-score gives identical values) and the metric definitions of EVALUATION_PLAN §4.

Hand-computed expectations are for ``b3_repeat`` over the 6 test cases:
  true PRODUCT: p2 p3 r1 | TEST: t1 | ENV: e1 | NOT_RUN: n1
  B3 says:      p2=PRODUCT p3=TEST t1=TEST e1=ENV n1=NOT_RUN r1=TO_INVESTIGATE
"""

import random
from pathlib import Path

import pytest
from eval_builders import TEST_IDS, b3_repeat, ci_baseline, label_rows, pred, write_dataset
from pydantic import ValidationError

from qa_agent.domain.models import Category
from qa_agent.eval.dataset import Dataset, freeze, load_dataset
from qa_agent.eval.records import Prediction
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
    assert rep.rule_case_share == pytest.approx(2 / 6)
    assert rep.llm_call_reduction is None  # no cluster counts given: not applicable
    # only the 4 LLM rows have a pack: raw 10000 chars / pack 1000 chars
    assert rep.compression_ratio == 10.0 and rep.compression_n == 4
    assert (rep.latency.n, rep.latency.p50_ms, rep.latency.p95_ms) == (4, 200, 400)
    assert rep.tokens_estimated_total == 100
    assert rep.llm_attempts == 4 and rep.llm_calls_sent == 4


# ----------------------------------------- evidence validity: every attempt is in the denominator
def test_evidence_valid_rate_counts_errors_and_blocks_as_attempts(dataset: Dataset) -> None:
    """1 timeout and 1 guardrail block must not drop out (old denominator gave 1.0 here)."""
    outcomes = {"t1": "PROVIDER_ERROR", "r1": "BLOCKED_BY_GUARDRAIL"}
    preds = [
        p.model_copy(update={"outcome": outcomes[p.case_id]}) if p.case_id in outcomes else p
        for p in b3_repeat()
    ]
    cond = _cond(_score(dataset, preds), "B3")
    rep = cond.per_repeat[0]
    assert rep.llm_attempts == 4 and rep.llm_calls_sent == 3  # the block was never sent
    assert rep.evidence_valid_rate == 0.5  # 2 ACCEPTED / 4 attempts (primary)
    assert rep.evidence_valid_rate_of_responses == 1.0  # 2 ACCEPTED / 2 responses (diagnostic)
    assert cond.mean["evidence_valid_rate"] == 0.5
    assert cond.mean["evidence_valid_rate_of_responses"] == 1.0
    assert rep.outcome_counts == {"ACCEPTED": 2, "BLOCKED_BY_GUARDRAIL": 1, "PROVIDER_ERROR": 1}


def test_llm_row_without_outcome_is_refused(dataset: Dataset) -> None:
    preds = [
        p.model_copy(update={"outcome": None}) if p.case_id == "t1" else p for p in b3_repeat()
    ]
    with pytest.raises(ScoringError, match="t1 was handled by the LLM but has no outcome"):
        _score(dataset, preds)


def test_rule_row_with_outcome_is_refused(dataset: Dataset) -> None:
    preds = [
        p.model_copy(update={"outcome": "ACCEPTED"}) if p.case_id == "e1" else p
        for p in b3_repeat()
    ]
    with pytest.raises(ScoringError, match="e1 was handled by rules but has an outcome"):
        _score(dataset, preds)


def _with(preds, case_id: str, **update):
    return [p.model_copy(update=update) if p.case_id == case_id else p for p in preds]


def test_rule_row_with_pack_chars_is_refused(dataset: Dataset) -> None:
    """Re-review repro 2: a pack on a rule row would inflate compression_n from 4 to 5."""
    preds = _with(b3_repeat(), "e1", pack_chars=1)
    with pytest.raises(ScoringError, match="e1 was handled by rules but has pack_chars"):
        _score(dataset, preds)


def test_rule_row_with_files_is_refused_but_empty_list_is_fine(dataset: Dataset) -> None:
    preds = _with(b3_repeat(), "n1", suspected_files=["src/a.py"])
    with pytest.raises(ScoringError, match="n1 was handled by rules but has suspected_files"):
        _score(dataset, preds)
    for allowed in ([], None):  # b3_repeat's rule rows already use []
        ok = _with(b3_repeat(), "n1", suspected_files=allowed)
        assert _cond(_score(dataset, ok), "B3").per_repeat[0].n == 6


def test_llm_row_relabelled_as_rule_with_only_outcome_removed_is_refused(
    dataset: Dataset,
) -> None:
    """Re-review repro 1: r1 (LLM, PROVIDER_INVALID) turned into RULE would lift the evidence
    rate from 0.50 to 0.67 without any other trace. Its pack_chars=400 now gives it away."""
    preds = _with(b3_repeat(), "r1", handled_by="RULE", outcome=None)
    with pytest.raises(ScoringError, match="r1 was handled by rules but has pack_chars"):
        _score(dataset, preds)


def test_rule_row_checks_do_not_change_the_baseline_values(dataset: Dataset) -> None:
    rep = _cond(_score(dataset, b3_repeat()), "B3").per_repeat[0]
    assert rep.evidence_valid_rate == 0.5
    assert rep.compression_n == 4 and rep.llm_attempts == 4
    assert rep.rule_case_share == pytest.approx(2 / 6)


def test_condition_without_handled_by_needs_outcome_on_all_or_none(dataset: Dataset) -> None:
    preds = [pred(c, "B2", reported_verdict="FAIL", category="PRODUCT_DEFECT") for c in TEST_IDS]
    preds[0] = preds[0].model_copy(update={"outcome": "ACCEPTED"})
    with pytest.raises(ScoringError, match="'outcome' is set for some cases only"):
        _score(dataset, preds)


# ------------------------------------------------- rule rows may leave LLM-only fields empty
def test_llm_rows_must_still_agree_on_llm_only_fields(dataset: Dataset) -> None:
    preds = [
        p.model_copy(update={"pack_chars": None}) if p.case_id == "p2" else p for p in b3_repeat()
    ]
    with pytest.raises(ScoringError, match="'pack_chars' is set for some cases only"):
        _score(dataset, preds)
    preds = [
        p.model_copy(update={"suspected_files": None}) if p.case_id == "t1" else p
        for p in b3_repeat()
    ]
    with pytest.raises(ScoringError, match="'suspected_files' is set for some cases only"):
        _score(dataset, preds)


def test_pack_without_raw_size_is_refused(dataset: Dataset) -> None:
    preds = [
        p.model_copy(update={"raw_log_chars": None}) if p.case_id == "p2" else p
        for p in b3_repeat()
    ]
    with pytest.raises(ScoringError, match=r"pack_chars without raw_log_chars for \['p2'\]"):
        _score(dataset, preds)


def test_rule_only_condition_has_no_file_or_size_metrics(dataset: Dataset) -> None:
    preds = [
        pred(c, "B1", reported_verdict="FAIL", category="TO_INVESTIGATE", handled_by="RULE")
        for c in TEST_IDS
    ]
    rep = _cond(_score(dataset, preds), "B1").per_repeat[0]
    assert rep.hit_at_1 is None and rep.compression_ratio is None and rep.compression_n == 0
    assert rep.llm_attempts == 0 and rep.evidence_valid_rate is None
    # DEC-043 4 (REV-033 N-6): rule rows left TO_INVESTIGATE are not "handled by rules"; they
    # stay in the denominator and are listed. (Before DEC-043 this share was 1.0.)
    assert rep.rule_case_share == 0.0
    assert rep.rule_to_investigate_cases == sorted(TEST_IDS)


def test_rule_to_investigate_leaves_the_rule_share_numerator(dataset: Dataset) -> None:
    """REV-033 N-6 (DEC-043 4): a check-level case whose check is not NOT_RUN is a RULE row
    with TO_INVESTIGATE. It counts in n but not as rule-handled; the cluster reduction and every
    other metric stay as they were."""
    base = _cond(_score(dataset, b3_repeat()), "B3").per_repeat[0]
    preds = _with(b3_repeat(), "n1", category=Category.TO_INVESTIGATE)
    rep = _cond(_score(dataset, preds), "B3").per_repeat[0]
    assert base.rule_case_share == pytest.approx(2 / 6) and base.rule_to_investigate_cases == []
    assert rep.rule_case_share == pytest.approx(1 / 6)  # only e1 (ENVIRONMENT) decided by rules
    assert rep.rule_to_investigate_cases == ["n1"] and rep.n == base.n == 6
    assert (rep.llm_attempts, rep.evidence_valid_rate, rep.compression_n) == (
        base.llm_attempts,
        base.evidence_valid_rate,
        base.compression_n,
    )
    assert rep.llm_call_reduction == base.llm_call_reduction
    # AC-032: rescoring (any row order) gives the same bytes
    again = render_result(_score(dataset, list(reversed(preds))))
    assert render_result(_score(dataset, preds)) == again


def test_rule_handled_file_case_counts_as_a_miss(dataset: Dataset) -> None:
    """A PRODUCT case decided by rules names no file: it stays in the hit@k pool as a miss."""
    preds = [
        pred("p2", category="ENVIRONMENT", handled_by="RULE", reported_verdict="BLOCKED")
        if p.case_id == "p2"
        else p
        for p in b3_repeat()
    ]
    rep = _cond(_score(dataset, preds), "B3").per_repeat[0]
    assert rep.hit_eligible == 4 and rep.hit_at_1 == 0.25  # only t1 left


# ------------------------------------------------ LLM call reduction: clusters, once per run
def _with_clusters(preds, counts):
    """Re-validate so the record's cluster rules apply (model_copy skips validation)."""
    return [
        Prediction.model_validate(
            p.model_dump()
            | {"clusters_total": counts[p.case_id][0], "clusters_by_rule": counts[p.case_id][1]}
        )
        for p in preds
    ]


def test_llm_call_reduction_counts_clusters_once_per_run(tmp_path: Path) -> None:
    rows = label_rows()
    for row in rows:
        if row["case_id"] in ("p2", "p3"):
            row["run_ref"] = "synthetic/shared-run"  # two labelled failures in one run
    labels, splits = write_dataset(tmp_path, rows)
    freeze(labels, splits)
    ds = load_dataset(labels, splits)
    counts = {"p2": (3, 1), "p3": (3, 1), "t1": (1, 0), "e1": (1, 1), "n1": (2, 2), "r1": (1, 0)}
    rep = _cond(_score(ds, _with_clusters(b3_repeat(), counts)), "B3").per_repeat[0]
    # runs: shared 1/3, t1 0/1, e1 1/1, n1 2/2, r1 0/1 -> 4 rule clusters / 8 clusters
    assert rep.llm_call_reduction == 0.5
    assert rep.rule_case_share == pytest.approx(2 / 6)  # the per-case share stays separate


def test_cases_of_one_run_must_report_the_same_cluster_counts(tmp_path: Path) -> None:
    rows = label_rows()
    for row in rows:
        if row["case_id"] in ("p2", "p3"):
            row["run_ref"] = "synthetic/shared-run"
    labels, splits = write_dataset(tmp_path, rows)
    freeze(labels, splits)
    ds = load_dataset(labels, splits)
    counts = {c: (1, 0) for c in TEST_IDS} | {"p3": (2, 0)}
    with pytest.raises(ScoringError, match="different cluster counts"):
        _score(ds, _with_clusters(b3_repeat(), counts))


def test_cluster_fields_are_validated_on_the_record() -> None:
    with pytest.raises(ValidationError):
        pred("p2", clusters_total=2)
    with pytest.raises(ValidationError):
        pred("p2", clusters_total=1, clusters_by_rule=2)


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
    # B-CI is green on n1, p2 and t1, so the false-PASS case list has 3 entries to keep in order
    green = {"n1", "p2", "t1"}
    ci = [pred(c, "B-CI", reported_verdict="PASS" if c in green else "FAIL") for c in TEST_IDS]
    preds = ci + b3_repeat(1) + b3_repeat(2, p3_category="PRODUCT_DEFECT")
    expected = render_result(_score(dataset, preds))
    for seed in range(5):
        shuffled = list(preds)
        random.Random(seed).shuffle(shuffled)
        assert render_result(_score(dataset, shuffled)) == expected
    assert _cond(_score(dataset, preds), "B-CI").per_repeat[0].false_pass_cases == [
        "n1",
        "p2",
        "t1",
    ]


# ------------------------------------------ False PASS needs an expected-PASS case to mean anything
def test_pass_reported_for_an_expected_pass_case_is_not_a_false_pass(tmp_path: Path) -> None:
    rows = label_rows()
    for row in rows:
        if row["case_id"] == "t1":
            row["expected_verdict"] = "PASS"  # e.g. a negative control that should stay green
    labels, splits = write_dataset(tmp_path, rows)
    freeze(labels, splits)
    ds = load_dataset(labels, splits)
    ci = [
        pred(c, "B-CI", reported_verdict="PASS" if c in ("t1", "n1") else "FAIL") for c in TEST_IDS
    ]
    result = _score(ds, ci)
    rep = _cond(result, "B-CI").per_repeat[0]
    assert rep.false_pass == 1 and rep.false_pass_cases == ["n1"]  # t1 is a true PASS
    assert {r.case_id for r in result.cases if r.false_pass} == {"n1"}
    assert next(r for r in result.cases if r.case_id == "t1").false_pass is False
    assert rep.groups["authored_by=OWNER"].false_pass == 0  # t1 (OWNER) is not counted
    assert rep.groups["authored_by=INDEPENDENT"].false_pass == 1  # n1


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
