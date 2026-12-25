"""Report content: section order (AC-026), candidate labels and links, LLM states, source
display rules (DEC-029)."""

from __future__ import annotations

import re
from pathlib import Path

import report_builders as b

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
from qa_agent.llm import ClusterAnalysis, ReplyKind
from qa_agent.llm.fake import failure, ok
from qa_agent.report import SECTION_TITLES, render_report

_HEADING = re.compile(r"^## (.+)$", re.MULTILINE)
_LINK = re.compile(r"\[(E[0-9]+)\]\(#([^)]*)\)")


def sections(report: str) -> dict[str, str]:
    """Section title -> body, in document order."""
    parts = re.split(r"^## (.+)$", report, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def test_sections_are_in_ac026_order(tmp_path: Path) -> None:
    judged, clusters, packs, analyses = b.run_failed_with_candidate(tmp_path)
    report = render_report(judged, clusters, packs=packs, analyses=analyses)
    assert _HEADING.findall(report) == list(SECTION_TITLES)
    assert list(SECTION_TITLES) == [
        "1. 판정",
        "2. 미실행·불안정",
        "3. 사실 (결정적)",
        "4. 원인 후보 (LLM)",
        "5. 판단 보류·미검증",
    ]


def test_empty_pass_run_still_has_every_section_in_order() -> None:
    judged = b.judged(
        Verdict.PASS,
        (b.check("backend-unit", CheckStatus.PASS, counts=Counts.from_statuses([])),),
        [],
    )
    report = render_report(judged, b.classification())
    assert _HEADING.findall(report) == list(SECTION_TITLES)
    body = sections(report)
    assert "**PASS**" in body["1. 판정"]
    assert "항목 없음" in body["2. 미실행·불안정"]
    assert "실패 클러스터 없음" in body["3. 사실 (결정적)"]
    assert "대상 클러스터가 없다" in body["4. 원인 후보 (LLM)"]
    assert "보류 항목 없음" in body["5. 판단 보류·미검증"]
    assert report.endswith("\n") and not report.endswith("\n\n")


def test_candidate_is_labelled_and_cites_linked_evidence(tmp_path: Path) -> None:
    judged, clusters, packs, analyses = b.run_failed_with_candidate(tmp_path)
    body = sections(render_report(judged, clusters, packs=packs, analyses=analyses))
    llm = body["4. 원인 후보 (LLM)"]
    for label in ("분류 후보", "가설 (후보)", "의심 파일 (후보)", "다음 확인 (후보)"):
        assert label in llm
    assert "후보, 확인되지 않음" in llm
    links = _LINK.findall(llm)
    assert [ref for ref, _ in links] == ["E1", "E3"]
    for _ref, target in links:
        assert f'<a id="{target}"></a>' in llm  # every link has its anchor


def test_links_only_for_refs_in_the_pack() -> None:
    pack = b.load_pack("pack-01-product-defect.json")  # E1..E4
    c1 = b.cluster(pack.cluster.test_key)
    out = TriageOutput(
        category=Category.PRODUCT_DEFECT,
        hypothesis="h",
        evidence_refs=["E1", "E9", "e2", "E1](http://evil.example)", "E\u0663"],
        confidence=Confidence.LOW,
        next_check="n",
        insufficient_evidence=False,
    )
    analysis = ClusterAnalysis(AnalysisOutcome.ACCEPTED, out, (b.record(AnalysisOutcome.ACCEPTED),))
    judged = b.judged(Verdict.FAIL, (), [])
    report = render_report(
        judged,
        b.classification(c1),
        packs={c1.cluster_key: pack},
        analyses={c1.cluster_key: analysis},
    )
    assert _LINK.findall(report) == [("E1", "c1-e1")]
    assert report.count("(pack에 없음, 링크 없음)") == 4
    assert "http://evil.example" in report  # shown only as text, inside a code span
    assert "](http" not in re.sub(r"`[^`]*`", "", report)


def test_candidate_without_pack_has_no_links(tmp_path: Path) -> None:
    judged, clusters, packs, analyses = b.run_failed_with_candidate(tmp_path)
    report = render_report(judged, clusters, packs={}, analyses=analyses)
    assert _LINK.findall(report) == []
    assert "링크를 만들 수 없다" in report
    assert "(pack에 없음, 링크 없음)" in report


def test_no_llm_result_is_stated_and_cluster_is_held() -> None:
    c1 = b.cluster("tests.test_a.TestA.test_x")
    judged = b.judged(Verdict.FAIL, (), [])
    body = sections(render_report(judged, b.classification(c1)))
    assert "LLM 결과 없음" in body["4. 원인 후보 (LLM)"]
    assert "가설 (후보)" not in body["4. 원인 후보 (LLM)"]
    assert "C1" in body["5. 판단 보류·미검증"] and "LLM 결과 없음" in body["5. 판단 보류·미검증"]


def test_rejected_failed_and_skipped_results_show_state_and_no_candidate(tmp_path: Path) -> None:
    judged, clusters, packs, analyses = b.run_llm_not_accepted(tmp_path)
    body = sections(render_report(judged, clusters, packs=packs, analyses=analyses))
    llm, held = body["4. 원인 후보 (LLM)"], body["5. 판단 보류·미검증"]
    assert "REJECTED_UNGROUNDED" in llm and "`REF_NOT_IN_PACK`" in llm
    assert "PROVIDER_ERROR" in llm and "`HTTP_400`" in llm
    assert "건너뜀 · 사유 `RUN_CLUSTER_LIMIT`" in llm
    assert "근거 부족" in llm
    for n in range(1, 6):
        assert f"- C{n} " in held  # all five stay undecided
    assert llm.count("가설 (후보)") == 1  # only the insufficient-evidence answer was accepted


def test_provider_invalid_after_retry_is_reported(tmp_path: Path) -> None:
    pack = b.load_pack("pack-01-product-defect.json")
    analysis = b.analyze(pack, [ok("안내문입니다."), ok("안내문입니다.")], tmp_path)
    assert analysis.outcome is AnalysisOutcome.PROVIDER_INVALID
    c1 = b.cluster(pack.cluster.test_key)
    report = render_report(
        b.judged(Verdict.FAIL, (), []),
        b.classification(c1),
        packs={c1.cluster_key: pack},
        analyses={c1.cluster_key: analysis},
    )
    assert "PROVIDER_INVALID" in report and "시도 2회" in report and "`NOT_TRIAGE_JSON`" in report
    assert "분류 후보" not in report


def test_provider_error_from_fake_provider(tmp_path: Path) -> None:
    pack = b.load_pack("pack-01-product-defect.json")
    analysis = b.analyze(pack, [failure(ReplyKind.FATAL, 401, reason="HTTP_401")], tmp_path)
    c1 = b.cluster(pack.cluster.test_key)
    report = render_report(
        b.judged(Verdict.FAIL, (), []),
        b.classification(c1),
        analyses={c1.cluster_key: analysis},
    )
    assert "PROVIDER_ERROR" in report and "`HTTP_401`" in report


def test_blocked_by_guardrail_is_stated() -> None:
    c1 = b.cluster("tests.test_a.TestA.test_x")
    blocked = ClusterAnalysis(
        AnalysisOutcome.BLOCKED_BY_GUARDRAIL,
        None,
        (b.record(AnalysisOutcome.BLOCKED_BY_GUARDRAIL, "SECRET_KV"),),
    )
    report = render_report(
        b.judged(Verdict.FAIL, (), []), b.classification(c1), analyses={c1.cluster_key: blocked}
    )
    assert "BLOCKED_BY_GUARDRAIL" in report and "전송 차단" in report and "`SECRET_KV`" in report


def test_accepted_outcome_without_output_is_not_shown_as_a_candidate() -> None:
    c1 = b.cluster("tests.test_a.TestA.test_x")
    odd = ClusterAnalysis(AnalysisOutcome.ACCEPTED, None, (b.record(AnalysisOutcome.ACCEPTED),))
    report = render_report(
        b.judged(Verdict.FAIL, (), []), b.classification(c1), analyses={c1.cluster_key: odd}
    )
    assert "가설 (후보)" not in report
    assert "C1" in sections(report)["5. 판단 보류·미검증"]


def test_results_for_rule_decided_clusters_are_not_shown(tmp_path: Path) -> None:
    judged, clusters, packs, analyses = b.run_failed_with_candidate(tmp_path)
    env_key = clusters.clusters[1].cluster_key
    stray = ClusterAnalysis(
        AnalysisOutcome.ACCEPTED, analyses[clusters.clusters[0].cluster_key].output, ()
    )
    report = render_report(judged, clusters, packs=packs, analyses={**analyses, env_key: stray})
    assert report.count("가설 (후보)") == 1
    assert "LLM 결과 1건은 LLM 대상이 아닌 클러스터의 것이라 표시하지 않았다" in report


def test_not_run_and_unstable_are_listed_with_reason_codes() -> None:
    judged, clusters, packs, analyses = b.run_unstable_not_run()
    body = sections(render_report(judged, clusters))
    second = body["2. 미실행·불안정"]
    assert "`e2e-smoke` (선택): **NOT_RUN**" in second
    assert "`lint` (선택): **N/A**" in second
    assert "flaky_candidate" in second and "attempt_history_unavailable" in second
    assert "**UNSTABLE**" in body["1. 판정"]
    assert "1회차 FAILED, 2회차 PASSED" in body["3. 사실 (결정적)"]


def test_required_not_run_blocks_and_failed_cases_are_not_repeated_in_section_2() -> None:
    checks = (
        b.check("backend-unit", CheckStatus.FAIL, reason="failed_cases"),
        b.check("e2e", CheckStatus.NOT_RUN, reason="job_missing"),
    )
    judged = b.judged(
        Verdict.BLOCKED, checks, ["check:backend-unit:failed_cases", "check:e2e:job_missing"]
    )
    second = sections(render_report(judged, b.classification()))["2. 미실행·불안정"]
    assert "`e2e` (필수): **NOT_RUN**" in second
    assert "failed_cases" not in second
    assert "job이 없다" in second


def test_source_display_rules() -> None:
    items = [
        ("junit:vitest.xml#MessageComposer > a long na...", "끝의 `...`은 잘림 표식"),
        ("junit:vitest.xml#...", "이름이 빠진 형태"),
        ("junit:...", "파일과 이름이 생략된 형태"),
        ("git:abc1234:src/a.py#L30-L60", "마지막 줄은 일부"),
        ("log:job/step#L1-L5", "마지막 줄은 일부"),
        ("junit:x.xml#case#L1-L2", ""),  # a test name that looks like a range: no note
        ("git:abc1234..def5678:src/a.py", ""),
    ]
    evidence = [
        EvidenceItem(ref=f"E{i}", kind=EvidenceKind.LOG_EXCERPT, source=src, text="t")
        for i, (src, _) in enumerate(items, start=1)
    ]
    base = b.load_pack("pack-04-insufficient.json")
    pack = EvidencePack(
        cluster=base.cluster,
        deterministic_facts=base.deterministic_facts,
        evidence=evidence,
        allowed_categories=base.allowed_categories,
    )
    c1 = b.cluster(pack.cluster.test_key)
    report = render_report(
        b.judged(Verdict.FAIL, (), []), b.classification(c1), packs={c1.cluster_key: pack}
    )
    lines = {line.split("**E")[1][0]: line for line in report.splitlines() if "<a id=" in line}
    for i, (src, note) in enumerate(items, start=1):
        line = lines[str(i)]
        assert f"`{src}`" in line
        if note:
            assert note in line
        else:
            assert line.rstrip().endswith("`")  # no note appended


def test_report_uses_the_masked_pack_key_when_a_pack_exists() -> None:
    pack = b.load_pack("pack-01-product-defect.json")
    c1 = b.cluster("raw-key-not-for-display")
    report = render_report(
        b.judged(Verdict.FAIL, (), []), b.classification(c1), packs={c1.cluster_key: pack}
    )
    assert pack.cluster.test_key in report
    assert "raw-key-not-for-display" not in report


def test_cut_lists_state_how_many_were_left_out() -> None:
    many = [b.cluster(f"tests.test_a.Test.test_{i}") for i in range(60)]
    report = render_report(b.judged(Verdict.FAIL, (), []), b.classification(*many))
    assert "(외 10건 생략)" in report
    assert "(외 10개 클러스터 생략)" in report


def test_render_is_deterministic(tmp_path: Path) -> None:
    args = b.run_llm_not_accepted(tmp_path)
    first = render_report(args[0], args[1], packs=args[2], analyses=args[3])
    second = render_report(args[0], args[1], packs=args[2], analyses=args[3])
    assert first == second


# ------------------------------------------------- REVISE 1 (REV-019): robustness nits
def _pack_with(refs: list[str], base_name: str = "pack-04-insufficient.json") -> EvidencePack:
    base = b.load_pack(base_name)
    return EvidencePack(
        cluster=base.cluster,
        deterministic_facts=base.deterministic_facts,
        evidence=[
            EvidenceItem(
                ref=r, kind=EvidenceKind.LOG_EXCERPT, source=f"log:j/s#L{i}-L{i}", text="t"
            )
            for i, r in enumerate(refs, start=1)
        ],
        allowed_categories=base.allowed_categories,
    )


def _accepted(refs: list[str]) -> ClusterAnalysis:
    out = TriageOutput(
        category=Category.PRODUCT_DEFECT,
        hypothesis="h",
        evidence_refs=refs,
        confidence=Confidence.LOW,
        next_check="n",
        insufficient_evidence=False,
    )
    return ClusterAnalysis(AnalysisOutcome.ACCEPTED, out, (b.record(AnalysisOutcome.ACCEPTED),))


def test_malformed_check_status_and_reasons_do_not_raise() -> None:
    """N-1: a broken status or a non-string reason is shown as safe code, not an exception."""
    from qa_agent.domain.models import CheckResult, RunVerdict
    from qa_agent.rules.judge import JudgeResult

    bad_check = CheckResult.model_construct(
        check_id="c", required=True, status="<img src=x>\n# h", counts=None, reason=None
    )
    verdict = RunVerdict.model_construct(
        verdict=Verdict.FAIL,
        reasons=[None, 5, ["x"], "check:c:failed_cases"],
        policy_version="p",
        rule_version="r",
    )
    judged = JudgeResult(checks=(bad_check,), flaky=(), verdict=verdict)
    report = render_report(judged, b.classification())
    assert "\n# h" not in report
    assert "<img" not in re.sub(r"`[^`]*`", "", report)
    assert "`<img src=x> # h`" in report  # shown as code, in the tally and in section 3
    assert "`None`" in report and "`5`" in report


def test_number_slots_are_plain_only_for_real_ints() -> None:
    """N-2: counts, occurrences, attempt numbers and the changed-file count are printed as
    they are only when ``type(v) is int``; anything else is a code span."""
    import dataclasses

    from qa_agent.domain.models import AttemptFact, CheckResult, TestStatus

    pack = b.load_pack("pack-01-product-defect.json")
    cluster = b.cluster(pack.cluster.test_key)
    hostile = "9\n# occ"
    bad_cluster = dataclasses.replace(cluster, occurrences=hostile)
    bad_counts = Counts.model_construct(total=hostile, passed=True, failed=1.5, errors=0, skipped=0)
    bad_facts = pack.deterministic_facts.model_copy(
        update={
            "attempts": [AttemptFact.model_construct(n=hostile, status=TestStatus.FAILED)],
            "changed_files_count": hostile,
        }
    )
    bad_pack = pack.model_copy(update={"deterministic_facts": bad_facts})
    flaky = b.flaky("t")
    bad_flaky = dataclasses.replace(
        flaky, attempts=(AttemptFact.model_construct(n=hostile, status=TestStatus.FAILED),)
    )
    judged = b.judged(
        Verdict.FAIL,
        (
            CheckResult.model_construct(
                check_id="c",
                required=True,
                status=CheckStatus.FAIL,
                counts=bad_counts,
                reason=None,
            ),
        ),
        [],
        flaky=(bad_flaky,),
    )
    report = render_report(
        judged, b.classification(bad_cluster), packs={bad_cluster.cluster_key: bad_pack}
    )
    assert "\n# occ" not in report
    assert report.count("`9 # occ`") == 5  # total, occurrences, attempt (pack), count, flaky
    assert "통과 `True`" in report and "실패 `1.5`" in report
    # a plain int is still printed plainly
    plain = render_report(
        b.judged(
            Verdict.FAIL,
            (
                b.check(
                    "c",
                    CheckStatus.FAIL,
                    counts=Counts(total=3, passed=1, failed=1, errors=1, skipped=0),
                ),
            ),
            [],
        ),
        b.classification(b.cluster("k", occurrences=7)),
    )
    assert "케이스 3: 통과 1 / 실패 1 / 오류 1 / 건너뜀 0" in plain and "발생 7회" in plain


def test_a_cited_ref_beyond_the_listed_fifty_still_has_its_anchor() -> None:
    """N-3: links are made only to refs that have an anchor in the evidence list."""
    pack = _pack_with([f"E{i}" for i in range(1, 61)])
    c1 = b.cluster(pack.cluster.test_key)
    report = render_report(
        b.judged(Verdict.FAIL, (), []),
        b.classification(c1),
        packs={c1.cluster_key: pack},
        analyses={c1.cluster_key: _accepted(["E60", "E1"])},
    )
    anchors = set(re.findall(r'<a id="(c[0-9]+-e[0-9]+)"></a>', report))
    targets = {t for _, t in _LINK.findall(report)}
    assert targets == {"c1-e60", "c1-e1"} and targets <= anchors
    assert len(anchors) == 51  # the first fifty plus the cited E60
    assert "(외 9건 생략)" in report
    assert "(pack에 없음, 링크 없음)" not in report


def test_link_targets_are_always_anchors_whatever_is_cited() -> None:
    import random

    rng = random.Random(111)
    refs = [f"E{i}" for i in range(1, 121)]
    pack = _pack_with(refs)
    c1 = b.cluster(pack.cluster.test_key)
    for _ in range(25):
        cited = rng.sample(refs + ["E999", "e5", "E1 "], k=rng.randint(1, 30))
        report = render_report(
            b.judged(Verdict.FAIL, (), []),
            b.classification(c1),
            packs={c1.cluster_key: pack},
            analyses={c1.cluster_key: _accepted(cited)},
        )
        anchors = set(re.findall(r'<a id="(c[0-9]+-e[0-9]+)"></a>', report))
        targets = {t for _, t in _LINK.findall(report)}
        assert targets <= anchors
        assert len(targets) == len({r for r in cited if r in refs})


def test_a_trailing_line_break_does_not_make_a_source_a_line_range() -> None:
    """N-6: ``$`` matched before a final newline; the range note needs a real range end."""
    pack = _pack_with(["E1", "E2"])
    items = [
        pack.evidence[0].model_copy(update={"source": "log:j/s#L1-L2\n"}),
        pack.evidence[1].model_copy(update={"source": "log:j/s#L1-L2"}),
    ]
    pack = pack.model_copy(update={"evidence": items})
    c1 = b.cluster(pack.cluster.test_key)
    report = render_report(
        b.judged(Verdict.FAIL, (), []), b.classification(c1), packs={c1.cluster_key: pack}
    )
    e1 = next(ln for ln in report.splitlines() if "**E1**" in ln)
    e2 = next(ln for ln in report.splitlines() if "**E2**" in ln)
    assert "일부일 수 있음" not in e1
    assert "일부일 수 있음" in e2


def test_not_run_list_is_cut_like_the_other_lists() -> None:
    """N-7: section 2 states how many NOT_RUN checks it left out, and never lists > 50."""
    checks = tuple(
        b.check(f"check-{i}", CheckStatus.NOT_RUN, required=False, reason="job_missing")
        for i in range(60)
    )
    judged = b.judged(Verdict.PASS, checks, [])
    second = sections(render_report(judged, b.classification()))["2. 미실행·불안정"]
    assert second.count("**NOT_RUN**") == 50
    assert "- (외 10건 생략)" in second
    many = tuple(
        b.check(f"c{i}", CheckStatus.NA, required=False, reason="job_skipped") for i in range(2000)
    )
    second = sections(render_report(b.judged(Verdict.PASS, many, []), b.classification()))[
        "2. 미실행·불안정"
    ]
    assert second.count("**N/A**") == 50 and "(외 1950건 생략)" in second
