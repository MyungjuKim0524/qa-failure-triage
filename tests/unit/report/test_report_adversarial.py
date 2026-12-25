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
from md_oracle import HOSTILE, hidden_chars, skeleton, spans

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


def build(value: str) -> str:
    """A report whose untrusted slots all hold ``value``."""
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
    output = TriageOutput(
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
    }
    checks = (
        b.check(value, CheckStatus.NOT_RUN, required=False, reason=value),
        b.check(f"{value} b", CheckStatus.FAIL, reason=value, counts=Counts.from_statuses([])),
    )
    judged = b.judged(
        Verdict.FAIL,
        checks,
        [value, f"check:{value}:{value}", f"run:{value}", f"job:{value}:{value}:{value}"],
        flaky=(b.flaky(value),),
    )
    judged = JudgeResult(
        checks=judged.checks,
        flaky=judged.flaky,
        verdict=judged.verdict.model_copy(update={"policy_version": value, "rule_version": value}),
    )
    return render_report(
        judged,
        b.classification(c_llm, c_step, c_rule, c_held),
        run_id=7,
        packs={c_llm.cluster_key: pack},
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
    assert found.count(shown) >= 8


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
