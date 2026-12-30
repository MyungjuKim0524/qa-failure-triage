"""Markdown report of one analysed run (T-111, AC-026). Pure: no I/O, no clock, no network.

The report only reads its inputs. Sections 1 to 3 are built from the Judge and Classifier
results alone, so an LLM result cannot change them (DEC-001, AC-024); the tests render with
and without LLM results and compare those sections byte for byte.

Section order (AC-026)::

    1. 판정  2. 미실행·불안정  3. 사실 (결정적)  4. 원인 후보 (LLM)  5. 판단 보류·미검증

Rules
- Everything the LLM said is labelled "후보" (candidate) and cites its evidence refs. A ref is a
  link only when the cluster's Evidence Pack has that ref (AC-023); the link target is an
  in-document anchor built from the ref's digits and the cluster number, never from text.
- No LLM result, a rejected one or a failed one is stated as such with its outcome and the
  last reason code. The cluster then stays TO_INVESTIGATE (판단 보류).
- Untrusted strings (test keys, ``source``, hypothesis, files, reason codes) are shown only
  through :func:`qa_agent.report.text.code`, never in headings or as line starts (DEC-026).
- ``source`` is a display string. A trailing ``...`` is a cut marker, ``junit:<file>#...`` has
  no name, and the last line of a ``#L<a>-L<b>`` range may be partial (DEC-029). The name part
  is never parsed; the cluster's ``test_key`` is the key.
- Raw failure messages and logs are not shown. Facts come from the check results, the
  clusters and the (masked) Evidence Pack.
- Optional inputs (T-112), each absent by default so the output stays byte-identical:
  ``source_links`` adds a commit-pinned GitHub URL to a ``git:`` evidence item only (DEC-034),
  ``pack_notes`` shows the PackBuilder notes under the cluster's facts, ``classify_version``
  shows the Classifier rule version next to the Judge's.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from qa_agent.domain.comparison import (
    CaseChange,
    CaseChangeKind,
    CheckComparisonStatus,
    RunComparison,
)
from qa_agent.domain.models import (
    AnalysisOutcome,
    AttemptFact,
    Category,
    CheckResult,
    CheckStatus,
    EvidenceItem,
    EvidencePack,
    TriageOutput,
    Verdict,
)
from qa_agent.report.text import code
from qa_agent.rules import judge as judge_rules
from qa_agent.rules.classify import Classification, FailureCluster
from qa_agent.rules.judge import JudgeResult

REPORT_FORMAT = "report-1"

SECTION_TITLES = (
    "1. 판정",
    "2. 미실행·불안정",
    "3. 사실 (결정적)",
    "4. 원인 후보 (LLM)",
    "5. 판단 보류·미검증",
)
COMPARISON_SECTION_TITLE = "기준 run 비교"

_CHANGE_KIND_ORDER = (
    (CaseChangeKind.NEW_FAILURE, "신규 실패 (NEW_FAILURE)"),
    (CaseChangeKind.DISAPPEARED, "사라진 테스트 (DISAPPEARED)"),
    (CaseChangeKind.NEW_SKIP, "신규 건너뜀 (NEW_SKIP)"),
    (CaseChangeKind.PERSISTENT_FAILURE, "지속 실패 (PERSISTENT_FAILURE)"),
    (CaseChangeKind.RESOLVED, "해결됨 (RESOLVED)"),
    (CaseChangeKind.ADDED, "신규 추가 (ADDED)"),
)

_REF = re.compile(r"E([0-9]+)", re.ASCII)
_RANGE_END = re.compile(r"#L[0-9]+-L[0-9]+\Z", re.ASCII)
_MAX_ITEMS = 50  # a list longer than this is cut (the count is stated)

# DEC-034: what a ``git:`` source and the trusted run metadata must look like before a URL is
# made. Everything is a whole-string match on ASCII; any other shape gets no URL.
_OWNER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", re.ASCII)
_REPO_NAME = re.compile(r"[A-Za-z0-9._-]{1,100}", re.ASCII)
_HEAD_SHA = re.compile(r"[0-9a-f]{40}", re.ASCII)
_PATH = r"[A-Za-z0-9._/-]{1,300}"
_LINE = r"[1-9][0-9]{0,6}"
_GIT_SOURCE = re.compile(rf"git:([0-9a-f]{{7}}):({_PATH})(?:#L({_LINE})-L({_LINE}))?", re.ASCII)
_GIT_DIFF = re.compile(rf"git:[0-9a-f]{{7}}\.\.([0-9a-f]{{7}}):({_PATH})", re.ASCII)
SOURCE_LINK_TEXT = "원본 (커밋 고정)"

_NOTE_GLOSS = {
    "no_base_commit": "base 커밋이 없어 변경 파일을 조회하지 않았다. 변경 파일 0개는 변경 없음이"
    " 아니다",
    "no_diff_source": "변경 diff 조회 수단이 없어 변경 파일을 조회하지 않았다. 변경 파일 0개는"
    " 변경 없음이 아니다",
    "test_file_not_derived": "테스트 파일 경로를 유도하지 못했다",
    "test_file_unverified": "테스트 파일이 head에 있는지 확인하지 못해 test_key의 파일 구간을"
    " 비웠다",
    "test_file_not_at_head": "테스트 파일이 head 커밋에 없어 test_key의 파일 구간을 비웠다",
}

_REASON_GLOSS = {
    judge_rules.FAILED_CASES: "실패·오류 케이스가 있다",
    judge_rules.NO_TESTS_EXECUTED: "실행된 테스트가 0개",
    judge_rules.REQUIRED_MODULE_NOT_RUN: "필수 모듈의 테스트가 실행되지 않았다",
    judge_rules.JOB_MISSING: "job이 없다",
    judge_rules.JOB_CANCELLED: "job이 취소됐다",
    judge_rules.JOB_SKIPPED: "job이 건너뛰어졌다",
    judge_rules.JOB_NOT_COMPLETED: "job이 끝나지 않았다",
    judge_rules.EVIDENCE_EXPIRED: "증적(artifact)이 만료됐다",
    judge_rules.EVIDENCE_MISSING: "증적 파일이 없다",
    judge_rules.EVIDENCE_FROM_ATTEMPT: "이전 attempt의 증적을 썼다",
    judge_rules.FLAKY_CANDIDATE: "이전 attempt에서 실패하고 이후 통과(플레이키 후보)",
    judge_rules.ATTEMPT_HISTORY_UNAVAILABLE: "이전 attempt 증적을 비교할 수 없다",
    judge_rules.EARLIER_ATTEMPT_FAILURE: "이전 attempt에서 실패했고 이후 건너뜀·없음",
    judge_rules.JOB_FAILED_UNEXPLAINED: "job이 실패했으나 실패 케이스로 설명되지 않는다",
    judge_rules.RUN_CONCLUSION_UNEXPLAINED: "run이 실패했으나 설명되지 않는다",
    judge_rules.ARTIFACT_ABSENCE_CAUSE_UNKNOWN: "증적 부재 원인을 알 수 없다(만료 또는 미업로드)",
    "evidence_unreadable": "증적 XML을 읽을 수 없다",
}

_OUTCOME_LABEL = {
    AnalysisOutcome.ACCEPTED: "검증 통과",
    AnalysisOutcome.REJECTED_UNGROUNDED: "거부됨(근거가 pack에 없는 답)",
    AnalysisOutcome.PROVIDER_INVALID: "실패(형식·값 검사 미통과)",
    AnalysisOutcome.PROVIDER_ERROR: "실패(호출 오류)",
    AnalysisOutcome.BLOCKED_BY_GUARDRAIL: "전송 차단(입력 가드레일)",
}


# ------------------------------------------------------------------ input protocols
class AttemptLike(Protocol):
    """What the report reads from one provider attempt (``llm.AnalysisRecord``)."""

    @property
    def reason(self) -> str | None: ...


class ClusterAnalysisLike(Protocol):
    """What the report reads from an LLM result (``llm.ClusterAnalysis`` fits). Declared
    here so the pure report layer does not import the LLM adapter."""

    @property
    def outcome(self) -> AnalysisOutcome | None: ...

    @property
    def output(self) -> TriageOutput | None: ...

    @property
    def attempts(self) -> Sequence[AttemptLike]: ...

    @property
    def skipped_reason(self) -> str | None: ...


@dataclass(frozen=True)
class SourceLinks:
    """Trusted run metadata for commit-pinned source URLs (DEC-034): the repository
    ``owner/name`` and the full head SHA, both from the collected run index, never from the
    pack or an LLM answer. :func:`render_report` checks both again before using them."""

    repo: str
    head_sha: str


# --------------------------------------------------------------------------- helpers
def _enum(value: object) -> str:
    """An enum value shown plainly; anything else (a malformed model) as safe code."""
    return f"**{value.value}**" if isinstance(value, Enum) else code(value)


def _name(value: object) -> str:
    return str(value.value) if isinstance(value, Enum) else code(value)


def _num(value: object) -> str:
    """A count shown plainly only when it is a real ``int``; anything else (a malformed
    dataclass or model) goes through :func:`code` like every other untrusted slot."""
    return str(value) if type(value) is int else code(value)


def _counts(check: CheckResult) -> str:
    c = check.counts
    if c is None:
        return ""
    return (
        f" · 케이스 {_num(c.total)}: 통과 {_num(c.passed)} / 실패 {_num(c.failed)}"
        f" / 오류 {_num(c.errors)} / 건너뜀 {_num(c.skipped)}"
    )


def _attempts(attempts: Sequence[AttemptFact]) -> str:
    return ", ".join(f"{_num(a.n)}회차 {_name(a.status)}" for a in attempts)


def _reason_code(reason: object) -> str | None:
    """The code token of a Judge reason (``check:<id>:<code>…``, ``run:<code>…``,
    ``job:<name>:<code>…``). Only used to pick a gloss; the full reason is always shown.
    A reason that is not a string (a malformed model) has no code."""
    if not isinstance(reason, str):
        return None
    parts = reason.split(":")
    index = 1 if parts[0] == "run" else 2
    return parts[index] if len(parts) > index else None


def _gloss(reason: object) -> str:
    text = _REASON_GLOSS.get(_reason_code(reason) or "")
    return f" — {text}" if text else ""


def _source_notes(source: str) -> str:
    """Display hints for a pack ``source`` (DEC-029). The name part is not parsed."""
    notes: list[str] = []
    if source == "junit:...":
        notes.append("파일과 이름이 생략된 형태")
    elif source.startswith("junit:") and source.endswith("#..."):
        notes.append("이름이 빠진 형태(원문은 클러스터 test_key)")
    elif source.endswith("..."):
        notes.append("끝의 `...`은 잘림 표식")
    if source.startswith(("git:", "log:")) and _RANGE_END.search(source):
        notes.append("범위의 마지막 줄은 일부일 수 있음")
    return f" ({'; '.join(notes)})" if notes else ""


def _trusted(links: SourceLinks | None) -> tuple[str, str] | None:
    """(owner/name, head SHA) when both trusted values have the expected form, else None."""
    if links is None or not isinstance(links.repo, str) or not isinstance(links.head_sha, str):
        return None
    owner, sep, name = links.repo.partition("/")
    if (
        not sep
        or not _OWNER.fullmatch(owner)
        or not _REPO_NAME.fullmatch(name)
        or name in {".", ".."}
        or not _HEAD_SHA.fullmatch(links.head_sha)
    ):
        return None
    return f"{owner}/{name}", links.head_sha


def source_url(source: object, links: SourceLinks | None) -> str | None:
    """The commit-pinned GitHub URL of a ``git:`` evidence ``source`` (DEC-034), or None.

    The repository and the full SHA come from ``links`` (trusted run metadata); from the
    source only a path and a line range are taken, and only when the whole source matches
    ``git:<sha7>:<path>[#L<a>-L<b>]`` or ``git:<base7>..<head7>:<path>``, the 7 characters are
    the prefix of the trusted head SHA, and the path has no empty, ``.`` or ``..`` part and no
    ``..`` anywhere (cut marker). A diff source links the head file without a range."""
    trusted = _trusted(links)
    if trusted is None or not isinstance(source, str):
        return None
    repo, head = trusted
    line_range = ""
    match = _GIT_SOURCE.fullmatch(source)
    if match is not None:
        short, path, first, last = match.groups()
        if first is not None:
            if int(first) > int(last):
                return None
            line_range = f"#L{first}-L{last}"
    else:
        match = _GIT_DIFF.fullmatch(source)
        if match is None:
            return None
        short, path = match.groups()
    if not head.startswith(short) or ".." in path:
        return None
    if any(part in {"", "."} for part in path.split("/")):
        return None
    return f"https://github.com/{repo}/blob/{head}/{path}{line_range}"


def _note_line(notes: Sequence[object]) -> str:
    shown = []
    for note in list(notes)[:_MAX_ITEMS]:
        key = note.split(":")[0] if isinstance(note, str) else ""
        gloss = _NOTE_GLOSS.get(key)
        shown.append(code(note) + (f" ({gloss})" if gloss else ""))
    more = len(notes) - len(shown)
    tail = f", (외 {more}건 생략)" if more > 0 else ""
    return f"  - pack 메모: {', '.join(shown)}{tail}"


def _shown_evidence(pack: EvidencePack, cited: Sequence[str]) -> list[EvidenceItem]:
    """The pack items the report lists: the first ``_MAX_ITEMS`` plus any later item that
    the candidate cites, so a cited ref always has its anchor."""
    wanted = set(cited)
    return [
        item for index, item in enumerate(pack.evidence) if index < _MAX_ITEMS or item.ref in wanted
    ]


def _valid_refs(shown: Sequence[EvidenceItem]) -> dict[str, str]:
    """ref -> digits, for the listed items whose ref has the ``E<digits>`` form. Links are
    made only to these (they are also the only items that get an anchor), so a link target
    is always an anchor of this report."""
    pairs: list[tuple[str, str]] = []
    for item in shown:
        m = _REF.fullmatch(item.ref)
        if m:
            pairs.append((item.ref, m.group(1)))
    return dict(pairs)


def _anchor(n: int, digits: str) -> str:
    return f"c{n}-e{digits}"


def _cluster_name(cluster: FailureCluster, pack: EvidencePack | None) -> str:
    """The masked pack key when a pack exists, else the cluster's own key."""
    return code(pack.cluster.test_key if pack is not None else cluster.test_key)


# ----------------------------------------------------------------- sections 1 to 3
def _verdict_section(
    judged: JudgeResult, run_id: int | None, classify_version: str | None
) -> list[str]:
    verdict = judged.verdict
    tally = Counter(_name(check.status) for check in judged.checks)
    summary = " · ".join(f"{k} {v}" for k, v in tally.items()) or "검사 없음"
    lines = []
    if run_id is not None:
        lines.append(f"- run: {code(run_id)}")
    classify = f" · 분류 규칙 {code(classify_version)}" if classify_version is not None else ""
    lines += [
        f"- 판정: {_enum(verdict.verdict)}",
        f"- 검사 {len(judged.checks)}개: {summary}",
        f"- 규칙 버전 {code(verdict.rule_version)}{classify}"
        f" · 정책 버전 {code(verdict.policy_version)}",
        "- 판정과 검사 상태는 결정적 규칙이 정했다. LLM 분석은 이를 바꾸지 않는다.",
    ]
    return lines


def _not_run_section(judged: JudgeResult) -> list[str]:
    lines: list[str] = []
    skipped = [c for c in judged.checks if c.status in (CheckStatus.NOT_RUN, CheckStatus.NA)]
    if skipped:
        lines.append("**실행되지 않은 검사**")
        for check in skipped[:_MAX_ITEMS]:
            need = "필수" if check.required else "선택"
            lines.append(
                f"- {code(check.check_id)} ({need}): {_enum(check.status)}"
                f" · 사유 {code(check.reason)}{_gloss(f'check:{check.check_id}:{check.reason}')}"
            )
        if len(skipped) > _MAX_ITEMS:
            lines.append(f"- (외 {len(skipped) - _MAX_ITEMS}건 생략)")
    others = [r for r in judged.verdict.reasons if _reason_code(r) != judge_rules.FAILED_CASES]
    if others:
        if lines:
            lines.append("")
        lines.append("**판정 사유 (실패 케이스 제외)**")
        lines += [f"- {code(r)}{_gloss(r)}" for r in others[:_MAX_ITEMS]]
        if len(others) > _MAX_ITEMS:
            lines.append(f"- (외 {len(others) - _MAX_ITEMS}건 생략)")
    return lines or ["- 미실행·불안정 항목 없음"]


def _facts_section(
    judged: JudgeResult,
    classification: Classification,
    packs: Mapping[str, EvidencePack],
    pack_notes: Mapping[str, Sequence[object]],
) -> list[str]:
    lines = ["**검사 결과**"]
    if not judged.checks:
        lines.append("- 검사 없음")
    for check in judged.checks:
        need = "필수" if check.required else "선택"
        lines.append(f"- {code(check.check_id)} ({need}): {_enum(check.status)}{_counts(check)}")

    lines += ["", "**실패 클러스터 (규칙 분류)**"]
    if not classification.clusters:
        lines.append("- 실패 클러스터 없음")
    for n, cluster in enumerate(classification.clusters[:_MAX_ITEMS], start=1):
        pack = packs.get(cluster.cluster_key)
        lines.append(
            f"- C{n} {_cluster_name(cluster, pack)} · 도구 {_name(cluster.tool)}"
            f" · 발생 {_num(cluster.occurrences)}회 · 종류 {_name(cluster.kind)}"
        )
        if cluster.category is not None:
            lines.append(f"  - 규칙 분류: {_enum(cluster.category)} (규칙 {code(cluster.rule)})")
        else:
            lines.append("  - 규칙 분류: 없음 (LLM 분석 대상)")
        if pack is not None:
            facts = pack.deterministic_facts
            tries = _attempts(facts.attempts) or "없음"
            base = _name(facts.base_status) if facts.base_status is not None else "없음"
            lines.append(
                f"  - 사실: 검사 {_name(facts.check_status)} · 시도 {tries}"
                f" · base {base} · 변경 파일 {_num(facts.changed_files_count)}개"
            )
            notes = pack_notes.get(cluster.cluster_key)
            if notes:
                lines.append(_note_line(notes))
    if len(classification.clusters) > _MAX_ITEMS:
        lines.append(f"- (외 {len(classification.clusters) - _MAX_ITEMS}건 생략)")

    if judged.flaky:
        lines += ["", "**재시도 이력 (플레이키 후보, 규칙)**"]
        for flaky in judged.flaky[:_MAX_ITEMS]:
            tries = _attempts(flaky.attempts)
            lines.append(f"- {code(flaky.test_key)} · 검사 {code(flaky.check_id)} · {tries}")
    return lines


# ------------------------------------------------------------------------ section 4
def _status_line(analysis: ClusterAnalysisLike | None) -> str:
    if analysis is None:
        return "LLM 결과 없음 (미호출 또는 결과가 전달되지 않음)"
    if analysis.outcome is None:
        reason = analysis.skipped_reason
        return f"LLM 분석 건너뜀 · 사유 {code(reason)}"
    label = _OUTCOME_LABEL.get(analysis.outcome, "알 수 없는 결과")
    tries = len(analysis.attempts)
    last = analysis.attempts[-1].reason if analysis.attempts else None
    text = f"LLM 분석 {_enum(analysis.outcome)} — {label} · 시도 {tries}회"
    return f"{text} · 마지막 사유 {code(last)}" if last else text


def _accepted(analysis: ClusterAnalysisLike | None) -> TriageOutput | None:
    """The candidate to show: only an ACCEPTED outcome with an output."""
    if analysis is not None and analysis.outcome is AnalysisOutcome.ACCEPTED:
        return analysis.output
    return None


def _evidence_list(
    n: int,
    pack: EvidencePack,
    shown: Sequence[EvidenceItem],
    cited: set[str],
    links: SourceLinks | None,
) -> list[str]:
    refs = _valid_refs(shown)
    lines = ["  - 근거 목록 (pack)"]
    for item in shown:
        digits = refs.get(item.ref)
        if digits is None:
            head = f"{code(item.ref)} (ref 형식 오류)"
        else:
            head = f'<a id="{_anchor(n, digits)}"></a>**{item.ref}**'
        mark = " ← 후보가 인용" if item.ref in cited else ""
        url = source_url(item.source, links)
        origin = f" · [{SOURCE_LINK_TEXT}]({url})" if url is not None else ""
        lines.append(
            f"    - {head} · {_name(item.kind)} · {code(item.source)}"
            f"{_source_notes(item.source)}{origin}{mark}"
        )
    if len(pack.evidence) > len(shown):
        lines.append(f"    - (외 {len(pack.evidence) - len(shown)}건 생략)")
    return lines


def _candidate_lines(n: int, output: TriageOutput, shown: Sequence[EvidenceItem]) -> list[str]:
    refs = _valid_refs(shown)
    links: list[str] = []
    for ref in output.evidence_refs[:_MAX_ITEMS]:
        digits = refs.get(ref)
        if digits is not None:
            links.append(f"[{ref}](#{_anchor(n, digits)})")
        else:
            links.append(f"{code(ref)} (pack에 없음, 링크 없음)")
    files = [code(f) for f in output.suspected_files[:_MAX_ITEMS]]
    lines = [
        f"  - 분류 후보: {_enum(output.category)} (후보, 확인되지 않음)"
        f" · 신뢰도 {_enum(output.confidence)} (LLM 자체 평가)",
        f"  - 가설 (후보): {code(output.hypothesis)}",
        f"  - 의심 파일 (후보): {', '.join(files) if files else '없음'}",
        f"  - 근거 ref: {', '.join(links) if links else '없음'}",
        f"  - 다음 확인 (후보): {code(output.next_check)}",
    ]
    if output.insufficient_evidence:
        lines.append("  - 근거 부족: LLM이 근거가 부족하다고 표시했다")
    return lines


def _llm_section(
    classification: Classification,
    packs: Mapping[str, EvidencePack],
    analyses: Mapping[str, ClusterAnalysisLike],
    links: SourceLinks | None,
) -> list[str]:
    lines = [
        "아래 내용은 LLM이 제안한 **후보**이며 확인된 사실이 아니다. 형식과 근거 ref 실존만"
        " 검사했고, 근거가 가설을 뒷받침하는지는 사람이 확인한다.",
    ]
    targets = [(n, c) for n, c in enumerate(classification.clusters, start=1) if c.needs_llm]
    if not targets:
        lines += ["", "- LLM 분석 대상 클러스터가 없다 (실패가 없거나 모두 규칙으로 분류됐다)."]
    for n, cluster in targets[:_MAX_ITEMS]:
        pack = packs.get(cluster.cluster_key)
        analysis = analyses.get(cluster.cluster_key)
        output = _accepted(analysis)
        lines += [
            "",
            f"### C{n}",
            f"- 대상: {_cluster_name(cluster, pack)}",
            f"- 상태: {_status_line(analysis)}",
        ]
        cited = list(output.evidence_refs[:_MAX_ITEMS]) if output is not None else []
        shown = _shown_evidence(pack, cited) if pack is not None else []
        if output is not None:
            lines += _candidate_lines(n, output, shown)
        if pack is not None:
            lines += _evidence_list(n, pack, shown, set(cited), links)
        elif output is not None:
            lines.append("  - 근거 목록: 이 클러스터의 pack이 전달되지 않아 링크를 만들 수 없다")
    if len(targets) > _MAX_ITEMS:
        lines += ["", f"- (외 {len(targets) - _MAX_ITEMS}개 클러스터 생략)"]
    return lines


# ------------------------------------------------------------------------ section 5
def _hold_reason(analysis: ClusterAnalysisLike | None) -> str | None:
    """Why a cluster stays TO_INVESTIGATE, or None when a candidate was accepted."""
    output = _accepted(analysis)
    if output is None:
        return _status_line(analysis)
    if output.insufficient_evidence:
        return "LLM이 근거 부족으로 표시했다"
    if output.category is Category.TO_INVESTIGATE:
        return "LLM 후보의 분류가 TO_INVESTIGATE"
    return None


def _hold_section(
    classification: Classification,
    packs: Mapping[str, EvidencePack],
    analyses: Mapping[str, ClusterAnalysisLike],
) -> list[str]:
    lines = ["**판단 보류 (TO_INVESTIGATE)**"]
    held = 0
    for n, cluster in enumerate(classification.clusters, start=1):
        if not cluster.needs_llm or held >= _MAX_ITEMS:
            continue
        reason = _hold_reason(analyses.get(cluster.cluster_key))
        if reason is not None:
            held += 1
            pack = packs.get(cluster.cluster_key)
            lines.append(f"- C{n} {_cluster_name(cluster, pack)} — {reason}")
    if not held:
        lines.append("- 보류 항목 없음")
    targets = {c.cluster_key for c in classification.clusters if c.needs_llm}
    ignored = [k for k in analyses if k not in targets]
    if ignored:
        lines.append(
            f"- LLM 결과 {len(ignored)}건은 LLM 대상이 아닌 클러스터의 것이라 표시하지 않았다"
        )
    lines += [
        "",
        "**미검증**",
        "- LLM 후보의 가설과 의심 파일은 실행으로 확인하지 않았다.",
        "- 규칙 분류와 판정은 결정적 규칙의 결과이며, 원인 확인은 별개다.",
        "- `source`의 끝 `...`은 잘림 표식이고 `junit:<파일>#...`은 이름이 빠진 형태다."
        " 줄 범위(`#L<a>-L<b>`)의 마지막 줄은 일부일 수 있다.",
        "- `log:` 근거의 줄 번호는 그 step 출력 기준(명령 echo 블록 제외)이며,"
        " 보관된 log 파일(`log-attempt<N>.txt`)의 줄 번호가 아니다.",
    ]
    return lines


def _comparison_lines(comparison: RunComparison) -> list[str]:
    """Render the base-run comparison block (AC-016..018, DEC-051). Read-only."""
    lines: list[str] = []
    disappeared = comparison.counts.get(CaseChangeKind.DISAPPEARED, 0)
    if disappeared > 0:
        lines.append(
            f"> 경고: 기준 run 대비 사라진 테스트(DISAPPEARED) {_num(disappeared)}건이 검출됐다."
        )
    if (
        comparison.gate.gate_verdict is Verdict.BLOCKED
        and comparison.gate.judge_verdict is not Verdict.BLOCKED
    ):
        lines.append(
            "> 경고: 필수 검사 회귀(REGRESSION)로 인해 `gate_verdict`가 **BLOCKED**로 전환됐다"
            " (단일 run Judge 판정은 변경되지 않는다)."
        )
    if comparison.gate.warning:
        lines.append(f"> 경고: {code(comparison.gate.warning)}")
    if lines:
        lines.append("")

    base = comparison.base
    target = comparison.target
    lines += [
        f"- 비교 판정(`comparison_verdict`): **{_name(comparison.comparison_verdict)}**"
        f" · 게이트 판정(`gate_verdict`): **{_name(comparison.gate.gate_verdict)}**"
        f" (Judge 판정: **{_name(comparison.gate.judge_verdict)}**)",
        f"- 비교 규칙: {code(comparison.rule_version)} · 정책: {code(target.policy_version)}",
        f"- 기준 run(base): `{_num(base.run_id)}`"
        f" · repo {code(base.repo or '없음')}"
        f" · head SHA {code(base.head_sha or '없음')}"
        f" · 생성 시각 {code(base.created_at or '없음')}"
        f" · Judge {_name(base.verdict)}"
        f" · input_digest {code(base.input_digest or '없음')}",
        f"- 대상 run(target): `{_num(target.run_id)}`"
        f" · head SHA {code(target.head_sha or '없음')}"
        f" · 생성 시각 {code(target.created_at or '없음')}"
        f" · input_digest {code(target.input_digest or '없음')}",
    ]
    if comparison.reasons:
        lines.append("- 비교 사유:")
        for reason in list(comparison.reasons)[:_MAX_ITEMS]:
            lines.append(f"  - {code(reason)}")
        more_reasons = len(comparison.reasons) - _MAX_ITEMS
        if more_reasons > 0:
            lines.append(f"  - (외 {_num(more_reasons)}건 생략)")

    summary_parts = [
        f"{kind.value} {_num(comparison.counts.get(kind, 0))}" for kind, _ in _CHANGE_KIND_ORDER
    ]
    lines.append(
        f"- 변경 요약: {' · '.join(summary_parts)} · unchanged {_num(comparison.unchanged)}"
    )

    if comparison.checks:
        lines.append("- 검사별 비교:")
        for chk in comparison.checks:
            req = "필수" if chk.required else "선택"
            if chk.status is CheckComparisonStatus.COMPARED:
                chk_counts = " · ".join(
                    f"{k.value} {_num(chk.counts.get(k, 0))}"
                    for k, _ in _CHANGE_KIND_ORDER
                    if chk.counts.get(k, 0) > 0
                )
                detail = chk_counts or "변화 없음"
                lines.append(
                    f"  - {code(chk.check_id)} ({req}):"
                    f" {_name(chk.base_status)} → {_name(chk.target_status)}"
                    f" · 케이스 {_num(chk.base_case_count)} → {_num(chk.target_case_count)}"
                    f" · {detail}"
                )
            else:
                lines.append(
                    f"  - {code(chk.check_id)} ({req}):"
                    f" {_name(chk.base_status)} → {_name(chk.target_status)}"
                    f" · {code(chk.note or chk.status.value)}"
                )

    for kind, label in _CHANGE_KIND_ORDER:
        items: list[CaseChange] = [
            change for chk in comparison.checks for change in chk.changes if change.kind is kind
        ]
        if not items:
            continue
        lines.append(f"- **{label} ({_num(len(items))}건)**")
        for item in items[:_MAX_ITEMS]:
            absent = " (`base_absent`)" if item.base_absent else ""
            lines.append(f"  - {code(item.check_id)} · {code(item.test_key)}{absent}")
        more_items = len(items) - _MAX_ITEMS
        if more_items > 0:
            lines.append(f"  - (외 {_num(more_items)}건 생략 — 전체 목록은 `comparison.json` 참조)")
    return lines


# --------------------------------------------------------------------------- public
def render_comparison(comparison: RunComparison) -> str:
    """Standalone Markdown document for ``qa-agent compare`` (always ends with a newline)."""
    lines = [
        "# QA Run 비교 리포트",
        "",
        f"## {COMPARISON_SECTION_TITLE}",
        "",
        *_comparison_lines(comparison),
    ]
    return "\n".join(lines) + "\n"


def render_report(
    judged: JudgeResult,
    classification: Classification,
    *,
    run_id: int | None = None,
    packs: Mapping[str, EvidencePack] | None = None,
    analyses: Mapping[str, ClusterAnalysisLike] | None = None,
    source_links: SourceLinks | None = None,
    pack_notes: Mapping[str, Sequence[str]] | None = None,
    classify_version: str | None = None,
    comparison: RunComparison | None = None,
) -> str:
    """The Markdown report of one run (always ends with a newline).

    ``judged`` and ``classification`` are the Judge and Classifier results. ``packs`` and
    ``analyses`` are keyed by ``FailureCluster.cluster_key``: the Evidence Pack that was
    built for the cluster and the ``ClusterAnalysis`` of its LLM call. Missing entries are
    shown as "no result". Results for clusters the rules already decided are not shown
    (AC-015). Nothing is modified.

    Optional (T-112, T-303; when absent the output is the same, byte for byte): ``source_links``
    is the trusted repository and head SHA of the run, used only for ``git:`` evidence URLs
    (DEC-034); ``pack_notes`` (by ``cluster_key``) are the PackBuilder notes shown with the
    cluster's facts; ``classify_version`` is the Classifier rule version; ``comparison`` adds
    the base-run comparison block directly before section 1 (AC-017, DEC-051).
    """
    packs = packs or {}
    analyses = analyses or {}
    sections = (
        _verdict_section(judged, run_id, classify_version),
        _not_run_section(judged),
        _facts_section(judged, classification, packs, pack_notes or {}),
        _llm_section(classification, packs, analyses, source_links),
        _hold_section(classification, packs, analyses),
    )
    lines = ["# QA 실패 분석 리포트", "", f"리포트 형식: {code(REPORT_FORMAT)}"]
    if comparison is not None:
        lines += ["", f"## {COMPARISON_SECTION_TITLE}", "", *_comparison_lines(comparison)]
    for title, body in zip(SECTION_TITLES, sections, strict=True):
        lines += ["", f"## {title}", "", *body]
    return "\n".join(lines) + "\n"
