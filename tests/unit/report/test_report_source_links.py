"""Commit-pinned source URLs for ``git:`` evidence (DEC-034, AC-027) and the other optional
``render_report`` inputs of T-112. Synthetic packs only.

Rules under test: the URL is built from trusted run metadata (``SourceLinks``: repository and
full head SHA) plus a path and line range taken from a ``source`` that matches the strict form
as a whole. Anything else, and every LLM string, yields no URL. Without the optional inputs the
report is byte-identical to the T-111 output.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import report_builders as b
from md_oracle import skeleton

from qa_agent.domain.models import EvidenceItem, EvidenceKind
from qa_agent.report import SourceLinks, render_report, source_url

HEAD = "8b7d4e0" + "a" * 33  # pack-01/02 sources use the short head 8b7d4e0
REPO = "example-owner/example-repo"
LINKS = SourceLinks(REPO, HEAD)
BLOB = f"https://github.com/{REPO}/blob/{HEAD}/"
RUN_ID = 1000001
GOLDEN = Path(__file__).parent / "golden"


# ------------------------------------------------------------------------ source_url
@pytest.mark.parametrize(
    ("source", "url"),
    [
        ("git:8b7d4e0:tests/unit/test_x.py#L15-L25", BLOB + "tests/unit/test_x.py#L15-L25"),
        ("git:8b7d4e0:tests/unit/test_x.py", BLOB + "tests/unit/test_x.py"),
        ("git:8b7d4e0:a#L1-L1", BLOB + "a#L1-L1"),
        ("git:3f9a1c2..8b7d4e0:frontend/src/A_b-c.tsx", BLOB + "frontend/src/A_b-c.tsx"),
        ("git:8b7d4e0:.github/workflows/ci.yml#L3-L9", BLOB + ".github/workflows/ci.yml#L3-L9"),
    ],
)
def test_strict_git_sources_get_a_url(source: str, url: str) -> None:
    assert source_url(source, LINKS) == url


ADVERSARIAL = [
    "git:8b7d4e0:a.py)",  # closes the link
    "git:8b7d4e0:a.py) [x](https://evil.example",
    "git:8b7d4e0:a b.py",  # space
    "git:8b7d4e0:a.py ",  # trailing space
    "git:8b7d4e0:a.py\n",  # trailing newline
    "git:8b7d4e0:a\tb.py",
    "git:8b7d4e0:../etc/passwd",  # parent segment
    "git:8b7d4e0:a/../b.py",
    "git:8b7d4e0:a/..",
    "git:8b7d4e0:a..b.py",  # ``..`` anywhere (cut marker shape)
    "git:8b7d4e0:a/b.py...",  # truncated source
    "git:8b7d4e0:a/b...",
    "git:8b7d4e0:a//b.py",  # empty segment
    "git:8b7d4e0:/a.py",
    "git:8b7d4e0:a/",
    "git:8b7d4e0:./a.py",
    "git:8b7d4e0:a/./b.py",
    "git:8b7d4e0:a%2e%2e/b.py",  # percent
    "git:8b7d4e0:a%20b.py",
    "git:8b7d4e0:ü.py",  # unicode
    "git:8b7d4e0:a\u2028b.py",
    "git:8b7d4e0:a\u202eyp.b",
    "git:8b7d4e0:ａ.py",  # fullwidth
    "git:8b7d4e0:[MASKED:EMAIL]/a.py",  # mask marker
    "git:8b7d4e0:a/[MASKED:WINDOWS_USER_PATH]",
    "git:8b7d4e0:a?x=1",
    "git:8b7d4e0:a#frag",
    "git:8b7d4e0:a.py#L5-L3",  # reversed range
    "git:8b7d4e0:a.py#L0-L3",  # line 0
    "git:8b7d4e0:a.py#L01-L3",  # leading zero
    "git:8b7d4e0:a.py#L1-L2#L3-L4",
    "git:8b7d4e0:a.py#L1",
    "git:8b7d4e0:a.py#L12345678-L12345679",  # absurd line number
    "git:8B7D4E0:a.py",  # upper-case hex
    "git:1234567:a.py",  # not the trusted head
    "git:8b7d4e:a.py",  # 6 hex
    "git:8b7d4e0a:a.py",  # 8 hex
    "git:8b7d4e0",
    "git:8b7d4e0:",
    "git::a.py",
    "git:3f9a1c2..1234567:a.py",  # diff head is not the trusted head
    "git:3f9a1c2..8b7d4e0:a.py#L1-L2",  # a diff has no range
    "git:3f9a1c2...8b7d4e0:a.py",
    " git:8b7d4e0:a.py",
    "GIT:8b7d4e0:a.py",
    "log:Backend/Run tests#L1-L2",
    "junit:vitest.xml#A > b",
    "junit:...",
    "https://evil.example/a.py",
    "javascript:alert(1)",
    "git:8b7d4e0:" + "a" * 301,  # longer than the path limit
    "",
]


@pytest.mark.parametrize("source", ADVERSARIAL)
def test_adversarial_sources_get_no_url(source: str) -> None:
    assert source_url(source, LINKS) is None


@pytest.mark.parametrize(
    "links",
    [
        None,
        SourceLinks("example-owner", HEAD),  # no repo part
        SourceLinks("a/b/c", HEAD),
        SourceLinks("example-owner/..", HEAD),
        SourceLinks("example-owner/.", HEAD),
        SourceLinks("-owner/repo", HEAD),
        SourceLinks("own er/repo", HEAD),
        SourceLinks("owner/re po", HEAD),
        SourceLinks("owner/repo)", HEAD),
        SourceLinks("ówner/repo", HEAD),
        SourceLinks(REPO, HEAD.upper()),
        SourceLinks(REPO, HEAD[:39]),
        SourceLinks(REPO, HEAD + "a"),
        SourceLinks(REPO, "8b7d4e0" + "g" * 33),
        SourceLinks(REPO, None),  # type: ignore[arg-type]
        SourceLinks(None, HEAD),  # type: ignore[arg-type]
    ],
)
def test_untrusted_or_malformed_metadata_gives_no_url(links: SourceLinks | None) -> None:
    assert source_url("git:8b7d4e0:tests/a.py#L1-L2", links) is None


def test_non_string_source_gives_no_url() -> None:
    assert source_url(123, LINKS) is None
    assert source_url(None, LINKS) is None


# ------------------------------------------------------------------- in the report
def _failed(tmp_path: Path):
    return b.run_failed_with_candidate(tmp_path)


def _render(scenario, **kw) -> str:
    judged, classification, packs, analyses = scenario
    return render_report(
        judged, classification, run_id=RUN_ID, packs=packs, analyses=analyses, **kw
    )


@pytest.mark.parametrize("name", ["failed_with_candidate", "llm_not_accepted", "unstable_not_run"])
def test_absent_optional_inputs_keep_the_golden_bytes(name: str, tmp_path: Path) -> None:
    scenario = {
        "failed_with_candidate": b.run_failed_with_candidate,
        "llm_not_accepted": b.run_llm_not_accepted,
    }.get(name, lambda _p: b.run_unstable_not_run())(tmp_path)
    expected = (GOLDEN / f"{name}.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert _render(scenario) == expected
    assert _render(scenario, source_links=None, pack_notes=None, classify_version=None) == expected
    assert _render(scenario, pack_notes={}) == expected


def test_links_appear_only_on_git_evidence_lines(tmp_path: Path) -> None:
    report = _render(_failed(tmp_path), source_links=LINKS)
    lines = [ln for ln in report.splitlines() if "https://" in ln]
    assert lines and all("`git:" in ln for ln in lines)
    assert all("**E" in ln for ln in lines)  # evidence list lines only
    urls = re.findall(r"\]\((https://[^)]*)\)", report)
    assert urls == [
        BLOB + "backend/app/services/template_render.py",
        BLOB + "tests/unit/test_template_render.py#L15-L25",
    ]


def test_link_targets_are_anchors_or_trusted_urls_only(tmp_path: Path) -> None:
    report = _render(_failed(tmp_path), source_links=LINKS)
    anchors = set(re.findall(r'<a id="([^"]+)"></a>', report))
    for target in re.findall(r"\]\(([^)]*)\)", report):
        assert target.startswith(BLOB) or target.lstrip("#") in anchors, target


def test_sections_1_to_3_do_not_depend_on_links(tmp_path: Path) -> None:
    scenario = _failed(tmp_path)
    plain, linked = _render(scenario), _render(scenario, source_links=LINKS)
    split = "## 4. 원인 후보 (LLM)"
    assert plain.split(split)[0] == linked.split(split)[0]


def test_hostile_pack_sources_and_answers_make_no_url(tmp_path: Path) -> None:
    judged, classification, packs, analyses = _failed(tmp_path)
    (key,) = packs
    pack = packs[key]
    hostile = [
        EvidenceItem.model_construct(ref=f"E{n}", kind=EvidenceKind.TEST_SOURCE, source=s, text="x")
        for n, s in enumerate(ADVERSARIAL[:40], start=1)
    ]
    evil = pack.model_copy(update={"evidence": hostile})
    report = render_report(
        judged,
        classification,
        packs={key: evil},
        analyses=analyses,  # the LLM answer cites refs; it never decides a URL
        source_links=LINKS,
    )
    shown = "\n".join(skeleton(report))  # the text outside code spans
    assert "https://" not in shown
    anchors = set(re.findall(r'<a id="([^"]+)"></a>', report))
    targets = re.findall(r"\]\(([^)]*)\)", shown)
    assert targets and all(t.startswith("#") and t[1:] in anchors for t in targets)


def test_url_text_is_fixed_and_outside_code_spans(tmp_path: Path) -> None:
    report = _render(_failed(tmp_path), source_links=LINKS)
    shown = "\n".join(skeleton(report))
    assert shown.count("[원본 (커밋 고정)](https://") == 2


# --------------------------------------------------------- pack notes, classify version
def test_pack_notes_are_shown_as_code_with_a_gloss(tmp_path: Path) -> None:
    judged, classification, packs, analyses = _failed(tmp_path)
    (key,) = packs
    notes = {key: ("no_base_commit", "test_file_unverified:TimeoutError", "x`y\u2028")}
    report = render_report(judged, classification, packs=packs, pack_notes=notes)
    (line,) = [ln for ln in report.splitlines() if "pack 메모" in ln]
    assert "`no_base_commit` (base 커밋이 없어" in line
    assert "변경 파일 0개는 변경 없음이 아니다" in line
    assert "`test_file_unverified:TimeoutError` (테스트 파일이 head에" in line
    assert "x`y{U+2028}" in line and "\u2028" not in line
    split = "## 4. 원인 후보 (LLM)"
    assert line in report.split(split)[0]  # section 3 (facts)


def test_pack_notes_list_is_cut_at_50(tmp_path: Path) -> None:
    judged, classification, packs, _ = _failed(tmp_path)
    (key,) = packs
    report = render_report(
        judged, classification, packs=packs, pack_notes={key: [f"n{i}" for i in range(60)]}
    )
    (line,) = [ln for ln in report.splitlines() if "pack 메모" in ln]
    assert "`n49`" in line and "`n50`" not in line and "(외 10건 생략)" in line


def test_notes_of_a_cluster_without_a_pack_are_not_shown(tmp_path: Path) -> None:
    judged, classification, packs, _ = _failed(tmp_path)
    other = classification.clusters[1].cluster_key
    assert other not in packs
    report = render_report(judged, classification, packs=packs, pack_notes={other: ["x"]})
    assert "pack 메모" not in report


def test_classify_version_is_shown_next_to_the_judge_version(tmp_path: Path) -> None:
    judged, classification, packs, _ = _failed(tmp_path)
    report = render_report(judged, classification, classify_version="classify-1")
    expected = (
        "- 규칙 버전 `judge-synthetic-1` · 분류 규칙 `classify-1` · 정책 버전 `policy-synthetic-1`"
    )
    assert expected in report
    hostile = render_report(judged, classification, classify_version="**x**\n## y")
    assert "분류 규칙 `**x** ## y`" in hostile
