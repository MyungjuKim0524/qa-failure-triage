"""Hostile strings in every untrusted slot of the report (DEC-026, S4, S7).

Method: build one report with the hostile string in each slot and a twin with a harmless
string in the same slots. If untrusted text only ever sits inside code spans, the twins are
equal once every code span is replaced by a placeholder (``md_oracle.skeleton``): the
hostile text cannot add a heading, list item, link, image, HTML tag, fence or line.
"""

from __future__ import annotations

import re

import pytest
import report_builders as b
from md_oracle import HOSTILE, hidden_chars, skeleton, spans, split_spans

from qa_agent.domain.models import (
    AnalysisOutcome,
    Category,
    CheckStatus,
    Confidence,
    Counts,
    EvidenceItem,
    EvidenceKind,
    EvidencePack,
    TriageOutput,
    Verdict,
)
from qa_agent.llm import ClusterAnalysis
from qa_agent.report import render_report
from qa_agent.report.text import visible
from qa_agent.rules.judge import JudgeResult

BENIGN = "plain-value"
_ANCHOR = re.compile(r'<a id="c[0-9]+-e[0-9]+"></a>')
_LINK = re.compile(r"\[E[0-9]+\]\(#(c[0-9]+-e[0-9]+)\)")


def build(value: str, *, unvalidated: bool = False) -> str:
    """A report whose untrusted slots all hold ``value``. ``unvalidated`` skips the LLM
    output model's length limits (a value longer than they allow cannot be built otherwise;
    the report must not rely on them)."""
    base = b.load_pack("pack-01-product-defect.json")
    pack = EvidencePack(
        cluster=base.cluster.model_copy(update={"test_key": value}),
        deterministic_facts=base.deterministic_facts,
        evidence=[
            EvidenceItem(ref="E1", kind=EvidenceKind.FAILURE_MESSAGE, source=value, text="t"),
            EvidenceItem(ref="E2", kind=EvidenceKind.LOG_EXCERPT, source=value, text="t"),
        ],
        allowed_categories=base.allowed_categories,
    )
    make_output = TriageOutput.model_construct if unvalidated else TriageOutput
    output = make_output(
        category=Category.PRODUCT_DEFECT,
        hypothesis=value,
        evidence_refs=["E1", value],
        suspected_files=[value, f"{value} 2"],
        confidence=Confidence.HIGH,
        next_check=value,
        insufficient_evidence=False,
    )
    c_llm = b.cluster(value, check_id=value)
    c_step = b.cluster(f"{value} step", check_id=value)
    c_rule = b.cluster(f"{value} rule", category=Category.ENVIRONMENT, rule=value)
    c_held = b.cluster(f"{value} held")
    c_blocked = b.cluster(f"{value} blocked")
    pack_held = EvidencePack(
        cluster=base.cluster.model_copy(update={"test_key": f"{value} held"}),
        deterministic_facts=base.deterministic_facts,
        evidence=[
            EvidenceItem(ref="E1", kind=EvidenceKind.LOG_EXCERPT, source=value, text="t"),
        ],
        allowed_categories=base.allowed_categories,
    )
    analyses = {
        c_llm.cluster_key: ClusterAnalysis(
            AnalysisOutcome.ACCEPTED, output, (b.record(AnalysisOutcome.ACCEPTED),)
        ),
        c_step.cluster_key: ClusterAnalysis(
            AnalysisOutcome.PROVIDER_INVALID,
            None,
            (b.record(AnalysisOutcome.PROVIDER_INVALID, value),),
        ),
        c_held.cluster_key: ClusterAnalysis(None, None, (), skipped_reason=value),
        c_blocked.cluster_key: ClusterAnalysis(
            AnalysisOutcome.BLOCKED_BY_GUARDRAIL,
            None,
            (b.record(AnalysisOutcome.BLOCKED_BY_GUARDRAIL, value),),
        ),
        # results for clusters the report does not analyse (a rule decided it, or no such
        # cluster): never shown, only counted
        c_rule.cluster_key: ClusterAnalysis(None, None, (), skipped_reason=value),
        value: ClusterAnalysis(None, None, (), skipped_reason=value),
        f"key-{value} unknown": ClusterAnalysis(None, None, (), skipped_reason=value),
    }
    checks = (
        b.check(value, CheckStatus.NOT_RUN, required=False, reason=value),
        b.check(f"{value} b", CheckStatus.FAIL, reason=value, counts=Counts.from_statuses([])),
        b.check(f"{value} na", CheckStatus.NA, required=False, reason=value),
    )
    judged = b.judged(
        Verdict.FAIL,
        checks,
        [value, f"check:{value}:{value}", f"run:{value}", f"job:{value}:{value}:{value}"],
        flaky=(b.flaky(value), b.flaky(value, check_id=value)),
    )
    judged = JudgeResult(
        checks=judged.checks,
        flaky=judged.flaky,
        verdict=judged.verdict.model_copy(update={"policy_version": value, "rule_version": value}),
    )
    return render_report(
        judged,
        b.classification(c_llm, c_step, c_rule, c_held, c_blocked),
        run_id=7,
        packs={c_llm.cluster_key: pack, c_held.cluster_key: pack_held},
        analyses=analyses,
    )


@pytest.mark.parametrize("value", HOSTILE)
def test_hostile_text_never_changes_the_markdown_structure(value: str) -> None:
    hostile, benign = build(value), build(BENIGN)
    assert skeleton(hostile) == skeleton(benign)


@pytest.mark.parametrize("value", HOSTILE)
def test_hostile_report_has_no_hidden_character_and_no_extra_line(value: str) -> None:
    hostile = build(value)
    assert hidden_chars(hostile) == []
    assert "\r" not in hostile
    # splitlines() also splits on U+2028/2029, NEL, VT, FF: it must agree with plain LF.
    assert hostile.splitlines() == hostile.rstrip("\n").split("\n")
    assert len(hostile.splitlines()) == len(build(BENIGN).splitlines())


@pytest.mark.parametrize("value", HOSTILE)
def test_hostile_text_is_shown_as_text_in_spans(value: str) -> None:
    shown = visible(value)
    found = spans(build(value))
    assert shown in found
    # the hypothesis, next check, file, source and key slots all carry it
    assert found.count(shown) >= 14


@pytest.mark.parametrize("value", HOSTILE)
def test_only_report_made_links_and_anchors_exist(value: str) -> None:
    hostile = build(value)
    outside = "\n".join(skeleton(hostile))
    assert "<" not in _ANCHOR.sub("", outside)
    assert "](" not in _LINK.sub("", outside)
    assert "![" not in outside
    assert "://" not in outside and "www." not in outside and "@" not in outside
    anchors = set(re.findall(r'<a id="(c[0-9]+-e[0-9]+)"></a>', hostile))
    targets = set(_LINK.findall(hostile))
    assert targets and targets <= anchors


def test_hostile_run_id_is_not_trusted_either() -> None:
    judged = b.judged(Verdict.PASS, (), [])
    report = render_report(judged, b.classification(), run_id="1\n# injected")  # type: ignore[arg-type]
    assert skeleton(report) == skeleton(render_report(judged, b.classification(), run_id=1))


def test_enum_slots_hold_only_enum_values_so_a_malformed_model_cannot_inject() -> None:
    out = TriageOutput.model_construct(
        category="PRODUCT_DEFECT\n# injected",
        hypothesis="h",
        evidence_refs=["E1"],
        suspected_files=[],
        confidence="HIGH`\n- x",
        next_check="n",
        insufficient_evidence=False,
    )
    c1 = b.cluster("k")
    analysis = ClusterAnalysis(AnalysisOutcome.ACCEPTED, out, (b.record(AnalysisOutcome.ACCEPTED),))
    report = render_report(
        b.judged(Verdict.FAIL, (), []), b.classification(c1), analyses={c1.cluster_key: analysis}
    )
    assert "\n# injected" not in report and "\n- x" not in report


def test_a_malformed_pack_ref_gets_no_anchor_and_is_not_shown_as_bold_text() -> None:
    """The pack model checks ``^E[0-9]+$``; the report checks it again (``fullmatch``), so a
    ref that only *starts* like one never becomes an anchor or a bold ref. A mutant that
    uses ``match`` fails here."""
    hostile_ref = 'E1"><script>alert(1)</script>'
    base = b.load_pack("pack-04-insufficient.json")
    item = EvidenceItem.model_construct(
        ref=hostile_ref, kind=EvidenceKind.LOG_EXCERPT, source="s", text="t"
    )
    good = EvidenceItem(ref="E2", kind=EvidenceKind.LOG_EXCERPT, source="s2", text="t")
    pack = EvidencePack(
        cluster=base.cluster,
        deterministic_facts=base.deterministic_facts,
        evidence=[item, good],
        allowed_categories=base.allowed_categories,
    )
    out = TriageOutput.model_construct(
        category=Category.PRODUCT_DEFECT,
        hypothesis="h",
        evidence_refs=[hostile_ref, "E2"],
        suspected_files=[],
        confidence=Confidence.LOW,
        next_check="n",
        insufficient_evidence=False,
    )
    c1 = b.cluster(pack.cluster.test_key)
    analysis = ClusterAnalysis(AnalysisOutcome.ACCEPTED, out, (b.record(AnalysisOutcome.ACCEPTED),))
    report = render_report(
        b.judged(Verdict.FAIL, (), []),
        b.classification(c1),
        packs={c1.cluster_key: pack},
        analyses={c1.cluster_key: analysis},
    )
    outside = "\n".join(skeleton(report))
    assert "<script" not in _ANCHOR.sub("", outside) and "<" not in _ANCHOR.sub("", outside)
    assert re.findall(r'<a id="(c[0-9]+-e[0-9]+)"></a>', report) == ["c1-e2"]
    assert "**E1" not in report and "(ref 형식 오류)" in report
    assert [t for t in _LINK.findall(report)] == ["c1-e2"]
    assert "(pack에 없음, 링크 없음)" in report  # the malformed ref is not linkable


@pytest.mark.parametrize("value", ["\u2028" * 3000, "\u200b" * 5000, "`" * 5000, "x\n" * 4000])
def test_long_values_keep_the_structure_and_a_bounded_line_length(value: str) -> None:
    """N-4: the cut is on shown characters, so a hidden-character run cannot make a line
    several times longer than the limit."""
    hostile, benign = build(value, unvalidated=True), build(BENIGN)
    cut_note = re.compile(r" \(\+[0-9]+자 생략\)")  # stated outside the span, by design
    assert [cut_note.sub("", ln) for ln in skeleton(hostile)] == skeleton(benign)
    assert cut_note.search(hostile)
    assert hidden_chars(hostile) == []
    assert hostile.splitlines() == hostile.rstrip("\n").split("\n")
    assert len(hostile.splitlines()) == len(benign.splitlines())
    # a span is at most 600 shown characters plus its fences, padding and cut note; a line
    # holds its spans plus the report's own fixed text (before the cut it was 9,691 for U+2028)
    fence = min(max(map(len, re.findall("`+", value)), default=0), 600) + 1
    per_span = 600 + 2 * fence + 2 + len(" (+99999자 생략)")
    for line in hostile.splitlines():
        count = len(split_spans(line)[1])
        assert len(line) <= count * per_span + 400, (count, len(line))
