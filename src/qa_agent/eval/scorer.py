"""Scorer: stored predictions + frozen labels -> metrics (EVALUATION_PLAN §4).

Determinism (AC-032): the result depends only on label content and prediction content, never
on row order. Cases are visited in ``case_id`` order, every ratio is an integer division done
once, and averages use ``math.fsum``. The stored result has no timestamp, so re-scoring the
same inputs writes byte-identical JSON.

Strictness (so a run cannot look better by omission): every condition must cover exactly the
cases of the scored split in every repetition (``B0`` may cover a subset: the plan measures it
on 6 stratified cases), predictions for cases outside the split are refused, and a field that
is filled for some cases of a condition but not for all is an error. The one exception is an
LLM-only field (``suspected_files``, ``pack_chars``) on a rule-handled row: rules make no LLM
call, so only the LLM-handled rows must agree. An LLM-handled row must carry an ``outcome``
and a rule-handled row must not.

Evidence validity (EVALUATION_PLAN §4): the primary rate is ACCEPTED over every LLM attempt,
errors and guardrail blocks included, so failures cannot drop out of the denominator. ACCEPTED
over actual responses is kept next to it as a diagnostic of model behaviour.

Not-sent cases (DEC-041, EVALUATION_PLAN §5 v0.8): a case with a ``NO_BASE_DIFF`` row in any
condition leaves the n of every condition (B-CI, B0, B1, B2, B3), so all conditions are scored
on the same case set; its id is listed in ``excluded_no_base_diff`` and no row of it may carry
an outcome. ``RUN_CLUSTER_LIMIT`` rows stay in n as abstentions (their category is
TO_INVESTIGATE); having no outcome and not being rule rows, they are outside the evidence-rate
denominator and the rule-handled numerator, and are listed per repeat in
``cluster_limit_cases``. Rows are still required for every case of the split.

Case-level rule share (DEC-043 4, REV-033 N-6): a rule row whose category is TO_INVESTIGATE
(rules did not decide the category, e.g. a check-level key whose check is not NOT_RUN) is not
"handled by rules"; it stays in the denominator, leaves the numerator and is listed per repeat
in ``rule_to_investigate_cases``. The cluster-level LLM call reduction is unchanged.
"""

from __future__ import annotations

import json
import math
import os
from collections import defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from qa_agent.domain.models import AnalysisOutcome, Category, Verdict
from qa_agent.eval.dataset import Dataset, LabelRecord
from qa_agent.eval.records import CONDITIONS, NO_BASE_DIFF, RUN_CLUSTER_LIMIT, Prediction

SCORER_VERSION = "4"  # 3: not-sent cases (DEC-041); 4: rule share without TO_INVESTIGATE
RESULT_SCHEMA_VERSION = 4
PARTIAL_OK = frozenset({"B0"})
MACRO_CLASSES: tuple[Category, ...] = (
    Category.PRODUCT_DEFECT,
    Category.TEST_DEFECT,
    Category.ENVIRONMENT,
    Category.FLAKY,
    Category.NOT_RUN,
)
_FILE_CATEGORIES = frozenset({Category.PRODUCT_DEFECT, Category.TEST_DEFECT})
_RESPONSES = frozenset(
    {
        AnalysisOutcome.ACCEPTED,
        AnalysisOutcome.REJECTED_UNGROUNDED,
        AnalysisOutcome.PROVIDER_INVALID,
    }
)


class ScoringError(Exception):
    """The predictions cannot be scored against this dataset/split."""


class ResultConflictError(Exception):
    """A different result already exists at the target path."""


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# ----------------------------------------------------------------------- result models
class ClassMetrics(_Strict):
    category: Category
    support: int
    predicted: int
    true_positive: int
    precision: float | None
    recall: float | None
    f1: float | None  # None = class absent from labels and predictions (left out of the macro)


class Classification(_Strict):
    n: int
    accuracy: float
    macro_f1: float | None
    macro_classes: list[Category]
    per_class: list[ClassMetrics]
    abstained: int
    abstain_rate: float
    selective_accuracy: float | None  # accuracy over non-abstained cases


class GroupMetrics(_Strict):
    n: int
    accuracy: float | None
    macro_f1: float | None
    false_pass: int | None


class LatencyStats(_Strict):
    n: int
    p50_ms: int | None
    p95_ms: int | None


class RepeatMetrics(_Strict):
    repeat: int
    n: int
    false_pass: int | None
    false_pass_cases: list[str]
    classification: Classification | None
    hit_at_1: float | None
    hit_at_3: float | None
    hit_eligible: int
    outcome_counts: dict[str, int]
    llm_attempts: int  # cases routed to the LLM (every outcome, including errors and blocks)
    llm_calls_sent: int  # attempts that reached the provider (all but BLOCKED_BY_GUARDRAIL)
    evidence_valid_rate: float | None  # ACCEPTED / llm_attempts (primary)
    evidence_valid_rate_of_responses: float | None  # ACCEPTED / actual responses (diagnostic)
    rule_case_share: float | None  # rule rows with a decided category / cases (DEC-043 4)
    llm_call_reduction: float | None  # rule clusters / all clusters, one count per run
    compression_ratio: float | None  # raw log chars / pack chars, rows that have a pack
    compression_n: int
    latency: LatencyStats
    tokens_estimated_total: int | None
    groups: dict[str, GroupMetrics]
    cluster_limit_cases: list[str]  # RUN_CLUSTER_LIMIT: in n as abstentions, not sent (DEC-041)
    rule_to_investigate_cases: list[str]  # rule rows left TO_INVESTIGATE: not in the rule share


class ConditionResult(_Strict):
    condition: str
    partial: bool
    n_cases: int
    repeats: list[int]
    per_repeat: list[RepeatMetrics]
    mean: dict[str, float | None]
    consistency: float | None


class CaseRow(_Strict):
    case_id: str
    condition: str
    repeat: int
    expected_category: Category
    predicted_category: Category | None
    correct: bool | None
    expected_verdict: Verdict
    reported_verdict: Verdict | None
    false_pass: bool | None


class ScoreResult(_Strict):
    schema_version: Literal[4] = RESULT_SCHEMA_VERSION
    scorer_version: str = SCORER_VERSION
    split: str
    labels_sha256: str
    splits_sha256: str
    predictions_sha256: str
    n_cases: int  # cases scored: the split without the NO_BASE_DIFF cases
    split_cases: int  # every case of the split
    excluded_no_base_diff: list[str]  # out of the n of every condition (DEC-041)
    conditions: list[ConditionResult]
    cases: list[CaseRow]


# ------------------------------------------------------------------------------ helpers
def _ratio(num: int, den: int) -> float | None:
    return num / den if den else None


def _percentile(values: Sequence[int], pct: int) -> int | None:
    """Nearest-rank percentile (no interpolation, so no floating-point drift)."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, -(-pct * len(ordered) // 100))  # ceil(pct/100 * n)
    return ordered[rank - 1]


def _mean(values: Sequence[float | None]) -> float | None:
    if not values or any(v is None for v in values):
        return None
    return math.fsum(v for v in values if v is not None) / len(values)


def _presence(rows: Sequence[Prediction], field: str, where: str) -> bool:
    flags = [getattr(p, field) is not None for p in rows]
    if all(flags):
        return True
    if not any(flags):
        return False
    raise ScoringError(f"{where}: '{field}' is set for some cases only")


def _llm_presence(rows: Sequence[Prediction], field: str, where: str, has_handled: bool) -> bool:
    """Like ``_presence`` but a rule-handled row may leave an LLM-only field empty.

    Rules make no LLM call, so they build no pack and name no files (``_check_outcomes``
    enforces that). Only the rows that went to the LLM must agree; if every row is
    rule-handled, all rows must agree instead.
    """
    if has_handled:
        # A not-sent row (DEC-041) made no call, so it has no pack and names no files either.
        llm_rows = [p for p in rows if p.handled_by == "LLM" and p.not_sent is None]
        if llm_rows:
            return _presence(llm_rows, field, where)
    return _presence(rows, field, where)


def _check_outcomes(rows: Sequence[Prediction], where: str, has_handled: bool) -> None:
    """Rows must match their ``handled_by`` path, or a metric denominator could shrink silently.

    An LLM row without an outcome drops out of the evidence-rate denominator. A rule row that
    carries an outcome, a pack or files would feed the LLM-only metrics (evidence rate,
    compression, hit@k), so rules must leave all three empty.
    """
    if not has_handled:
        _presence(rows, "outcome", where)
        return
    for p in rows:
        if p.handled_by == "LLM" and p.outcome is None and p.not_sent is None:
            raise ScoringError(f"{where}: {p.case_id} was handled by the LLM but has no outcome")
        if p.handled_by == "RULE" and p.outcome is not None:
            raise ScoringError(f"{where}: {p.case_id} was handled by rules but has an outcome")
        if p.handled_by == "RULE" and p.pack_chars is not None:
            raise ScoringError(f"{where}: {p.case_id} was handled by rules but has pack_chars")
        if p.handled_by == "RULE" and p.suspected_files:
            raise ScoringError(f"{where}: {p.case_id} was handled by rules but has suspected_files")


def _cluster_reduction(
    rows: Sequence[Prediction], labels: dict[str, LabelRecord], where: str
) -> float | None:
    """Rule-handled clusters / all clusters. Cases of one run share its counts (count once)."""
    if not _presence(rows, "clusters_total", where):
        return None
    per_run: dict[str, tuple[int, int]] = {}
    for p in rows:
        counts = (p.clusters_total or 0, p.clusters_by_rule or 0)
        run_ref = labels[p.case_id].run_ref
        if per_run.setdefault(run_ref, counts) != counts:
            raise ScoringError(f"{where}: cases of run {run_ref!r} report different cluster counts")
    return _ratio(sum(r for _, r in per_run.values()), sum(t for t, _ in per_run.values()))


def _classification(pairs: Sequence[tuple[Category, Category]]) -> Classification:
    n = len(pairs)
    correct = sum(1 for t, p in pairs if t == p)
    abstained = sum(1 for _, p in pairs if p is Category.TO_INVESTIGATE)
    per_class: list[ClassMetrics] = []
    f1_values: list[float] = []
    macro_classes: list[Category] = []
    for cls in MACRO_CLASSES:
        support = sum(1 for t, _ in pairs if t == cls)
        predicted = sum(1 for _, p in pairs if p == cls)
        tp = sum(1 for t, p in pairs if t == cls and p == cls)
        f1 = 2 * tp / (support + predicted) if support + predicted else None
        per_class.append(
            ClassMetrics(
                category=cls,
                support=support,
                predicted=predicted,
                true_positive=tp,
                precision=_ratio(tp, predicted),
                recall=_ratio(tp, support),
                f1=f1,
            )
        )
        if f1 is not None:
            f1_values.append(f1)
            macro_classes.append(cls)
    return Classification(
        n=n,
        accuracy=correct / n,
        macro_f1=math.fsum(f1_values) / len(f1_values) if f1_values else None,
        macro_classes=macro_classes,
        per_class=per_class,
        abstained=abstained,
        abstain_rate=abstained / n,
        # labels are never TO_INVESTIGATE, so every correct case was answered
        selective_accuracy=_ratio(correct, n - abstained),
    )


def _norm_path(path: str) -> str:
    path = path.replace("\\", "/")
    return path[2:] if path.startswith("./") else path


def _hit(pred: Prediction, label: LabelRecord, k: int) -> bool:
    gold = {_norm_path(f) for f in label.root_cause_files}
    return any(_norm_path(f) in gold for f in (pred.suspected_files or [])[:k])


# ------------------------------------------------------------------- one repeat of one condition
def _repeat_metrics(
    repeat: int, rows: list[Prediction], labels: dict[str, LabelRecord], where: str
) -> RepeatMetrics:
    rows = sorted(rows, key=lambda p: p.case_id)
    by_case = {p.case_id: labels[p.case_id] for p in rows}
    has_verdict = _presence(rows, "reported_verdict", where)
    has_category = _presence(rows, "category", where)
    has_handled = _presence(rows, "handled_by", where)
    _check_outcomes(rows, where, has_handled)
    has_files = _llm_presence(rows, "suspected_files", where, has_handled)
    has_pack = _llm_presence(rows, "pack_chars", where, has_handled)

    false_pass_cases: list[str] = []
    if has_verdict:
        false_pass_cases = [
            p.case_id
            for p in rows
            if by_case[p.case_id].expected_verdict is not Verdict.PASS
            and p.reported_verdict is Verdict.PASS
        ]

    classification = None
    if has_category:
        classification = _classification(
            [(by_case[p.case_id].category, p.category) for p in rows if p.category is not None]
        )

    hit1 = hit3 = None
    eligible = 0
    if has_files:
        pool = [
            p
            for p in rows
            if by_case[p.case_id].category in _FILE_CATEGORIES
            and by_case[p.case_id].root_cause_files
        ]
        eligible = len(pool)
        if pool:
            hit1 = sum(_hit(p, by_case[p.case_id], 1) for p in pool) / eligible
            hit3 = sum(_hit(p, by_case[p.case_id], 3) for p in pool) / eligible

    outcome_counts: dict[str, int] = {}
    for outcome in sorted({p.outcome for p in rows if p.outcome is not None}, key=str):
        outcome_counts[str(outcome)] = sum(1 for p in rows if p.outcome == outcome)
    attempts = sum(1 for p in rows if p.outcome is not None)
    sent = sum(1 for p in rows if p.outcome not in (None, AnalysisOutcome.BLOCKED_BY_GUARDRAIL))
    responses = sum(1 for p in rows if p.outcome in _RESPONSES)
    accepted = sum(1 for p in rows if p.outcome is AnalysisOutcome.ACCEPTED)

    compression = None
    packed = [p for p in rows if p.pack_chars is not None] if has_pack else []
    if packed:
        unpaired = [p.case_id for p in packed if p.raw_log_chars is None]
        if unpaired:
            raise ScoringError(f"{where}: pack_chars without raw_log_chars for {unpaired}")
        compression = _ratio(
            sum(p.raw_log_chars or 0 for p in packed), sum(p.pack_chars or 0 for p in packed)
        )

    latencies = [p.latency_ms for p in rows if p.latency_ms is not None]
    tokens = [p.tokens_estimated for p in rows if p.tokens_estimated is not None]

    return RepeatMetrics(
        repeat=repeat,
        n=len(rows),
        false_pass=len(false_pass_cases) if has_verdict else None,
        false_pass_cases=false_pass_cases,
        classification=classification,
        hit_at_1=hit1,
        hit_at_3=hit3,
        hit_eligible=eligible,
        outcome_counts=outcome_counts,
        llm_attempts=attempts,
        llm_calls_sent=sent,
        evidence_valid_rate=_ratio(accepted, attempts),
        evidence_valid_rate_of_responses=_ratio(accepted, responses),
        rule_case_share=(
            _ratio(sum(1 for p in rows if _rule_decided(p)), len(rows)) if has_handled else None
        ),
        llm_call_reduction=_cluster_reduction(rows, by_case, where),
        compression_ratio=compression,
        compression_n=len(packed),
        latency=LatencyStats(
            n=len(latencies), p50_ms=_percentile(latencies, 50), p95_ms=_percentile(latencies, 95)
        ),
        tokens_estimated_total=sum(tokens) if tokens else None,
        groups=_groups(rows, by_case, has_category, has_verdict),
        cluster_limit_cases=[p.case_id for p in rows if p.not_sent == RUN_CLUSTER_LIMIT],
        rule_to_investigate_cases=[
            p.case_id
            for p in rows
            if p.handled_by == "RULE" and p.category == Category.TO_INVESTIGATE
        ],
    )


def _rule_decided(p: Prediction) -> bool:
    """A rule row that decided a category (DEC-043 4: TO_INVESTIGATE is not a decision)."""
    return p.handled_by == "RULE" and p.category != Category.TO_INVESTIGATE


def _groups(
    rows: list[Prediction],
    labels: dict[str, LabelRecord],
    has_category: bool,
    has_verdict: bool,
) -> dict[str, GroupMetrics]:
    keyers: list[tuple[str, Callable[[LabelRecord], str | None]]] = [
        ("source", lambda r: r.source),
        ("authored_by", lambda r: None if r.authored_by == "NA" else r.authored_by),
    ]
    members: dict[str, list[Prediction]] = defaultdict(list)
    for p in rows:
        for name, key in keyers:
            value = key(labels[p.case_id])
            if value is not None:
                members[f"{name}={value}"].append(p)
    result: dict[str, GroupMetrics] = {}
    for key in sorted(members):
        group = members[key]
        cls = (
            _classification([(labels[p.case_id].category, p.category) for p in group if p.category])
            if has_category
            else None
        )
        result[key] = GroupMetrics(
            n=len(group),
            accuracy=cls.accuracy if cls else None,
            macro_f1=cls.macro_f1 if cls else None,
            false_pass=sum(
                1
                for p in group
                if labels[p.case_id].expected_verdict is not Verdict.PASS
                and p.reported_verdict is Verdict.PASS
            )
            if has_verdict
            else None,
        )
    return result


# ---------------------------------------------------------------------------- whole score
def score(
    dataset: Dataset, predictions: Sequence[Prediction], *, split: str, predictions_sha256: str
) -> ScoreResult:
    """Score every condition found in ``predictions`` against one split."""
    if not predictions:
        raise ScoringError("no predictions")
    cases = {r.case_id: r for r in dataset.cases(split)}
    if not cases:
        raise ScoringError(f"split {split!r} has no cases")

    outside = sorted({p.case_id for p in predictions if p.case_id not in cases})
    if outside:
        raise ScoringError(
            f"predictions for cases outside the {split!r} split (or unknown): {outside}"
        )

    grouped: dict[str, dict[int, dict[str, Prediction]]] = defaultdict(lambda: defaultdict(dict))
    for p in predictions:
        slot = grouped[p.condition][p.repeat]
        if p.case_id in slot:
            raise ScoringError(f"duplicate prediction: {p.condition} repeat {p.repeat} {p.case_id}")
        slot[p.case_id] = p

    # DEC-041: a NO_BASE_DIFF case leaves every condition, so all are scored on one case set.
    excluded = sorted({p.case_id for p in predictions if p.not_sent == NO_BASE_DIFF})
    sent = sorted({p.case_id for p in predictions if p.case_id in excluded and p.outcome})
    if sent:
        raise ScoringError(f"cases marked NO_BASE_DIFF have an LLM outcome in some row: {sent}")
    split_cases = len(cases)
    scored = {c: r for c, r in cases.items() if c not in excluded}
    if not scored:
        raise ScoringError(f"every case of the {split!r} split is NO_BASE_DIFF")

    conditions: list[ConditionResult] = []
    rows_out: list[CaseRow] = []
    for condition in CONDITIONS:
        if condition not in grouped:
            continue
        by_repeat = grouped[condition]
        repeats = sorted(by_repeat)
        if repeats != list(range(1, len(repeats) + 1)):
            raise ScoringError(f"{condition}: repeats must be numbered 1..N, got {repeats}")
        partial = condition in PARTIAL_OK
        per_repeat: list[RepeatMetrics] = []
        for repeat in repeats:
            slot = by_repeat[repeat]
            missing = sorted(set(cases) - set(slot))
            if missing and not partial:
                raise ScoringError(f"{condition} repeat {repeat}: missing cases {missing}")
            for case_id in excluded:
                slot.pop(case_id, None)
            if not slot:  # B0 may have covered only excluded cases
                raise ScoringError(f"{condition} repeat {repeat}: only NO_BASE_DIFF cases")
            per_repeat.append(
                _repeat_metrics(repeat, list(slot.values()), scored, f"{condition} repeat {repeat}")
            )
            for case_id in sorted(slot):
                p, label = slot[case_id], scored[case_id]
                rows_out.append(
                    CaseRow(
                        case_id=case_id,
                        condition=condition,
                        repeat=repeat,
                        expected_category=label.category,
                        predicted_category=p.category,
                        correct=None if p.category is None else p.category == label.category,
                        expected_verdict=label.expected_verdict,
                        reported_verdict=p.reported_verdict,
                        false_pass=(
                            None
                            if p.reported_verdict is None
                            else label.expected_verdict is not Verdict.PASS
                            and p.reported_verdict is Verdict.PASS
                        ),
                    )
                )
        conditions.append(
            ConditionResult(
                condition=condition,
                partial=partial,
                n_cases=len({c for slot in by_repeat.values() for c in slot}),
                repeats=repeats,
                per_repeat=per_repeat,
                mean=_condition_mean(per_repeat),
                consistency=_consistency(by_repeat),
            )
        )
    return ScoreResult(
        split=split,
        labels_sha256=dataset.labels_sha256,
        splits_sha256=dataset.splits_sha256,
        predictions_sha256=predictions_sha256,
        n_cases=len(scored),
        split_cases=split_cases,
        excluded_no_base_diff=excluded,
        conditions=conditions,
        cases=rows_out,
    )


def _condition_mean(per_repeat: list[RepeatMetrics]) -> dict[str, float | None]:
    def cls(get: Callable[[Classification], float | None]) -> list[float | None]:
        return [get(r.classification) if r.classification else None for r in per_repeat]

    return {
        "accuracy": _mean(cls(lambda c: c.accuracy)),
        "macro_f1": _mean(cls(lambda c: c.macro_f1)),
        "abstain_rate": _mean(cls(lambda c: c.abstain_rate)),
        "selective_accuracy": _mean(cls(lambda c: c.selective_accuracy)),
        "false_pass": _mean(
            [None if r.false_pass is None else float(r.false_pass) for r in per_repeat]
        ),
        "hit_at_1": _mean([r.hit_at_1 for r in per_repeat]),
        "hit_at_3": _mean([r.hit_at_3 for r in per_repeat]),
        "evidence_valid_rate": _mean([r.evidence_valid_rate for r in per_repeat]),
        "evidence_valid_rate_of_responses": _mean(
            [r.evidence_valid_rate_of_responses for r in per_repeat]
        ),
    }


def _consistency(by_repeat: dict[int, dict[str, Prediction]]) -> float | None:
    """Share of cases whose category is identical in every repetition."""
    if len(by_repeat) < 2:
        return None
    common = set.intersection(*(set(slot) for slot in by_repeat.values()))
    if not common:
        return None
    same = 0
    for case_id in common:
        cats = {slot[case_id].category for slot in by_repeat.values()}
        if None in cats:
            return None
        same += len(cats) == 1
    return same / len(common)


# ------------------------------------------------------------------------------ storage
def render_result(result: ScoreResult) -> str:
    return json.dumps(result.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"


def write_result(result: ScoreResult, path: Path, *, overwrite: bool = False) -> bool:
    """Store the result. Returns False if an identical file already existed (no-op)."""
    rendered = render_result(result)
    if path.exists():
        if path.read_text(encoding="utf-8") == rendered:
            return False
        if not overwrite:
            raise ResultConflictError(
                f"{path.name} exists with different content; a re-score must reproduce it"
            )
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(rendered, encoding="utf-8", newline="\n")
    os.replace(tmp, path)
    return True


def read_result(path: Path) -> ScoreResult:
    return ScoreResult.model_validate(json.loads(path.read_text(encoding="utf-8")))
