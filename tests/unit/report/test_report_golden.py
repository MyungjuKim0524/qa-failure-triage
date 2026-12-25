"""Golden reports (synthetic runs). The golden files were reviewed by hand against AC-026
when they were created; a change in the report format must update them deliberately."""

from __future__ import annotations

from pathlib import Path

import pytest
import report_builders as b

from qa_agent.report import SECTION_TITLES, render_report

GOLDEN = Path(__file__).parent / "golden"
RUN_ID = 1000001


def _scenarios(tmp_path: Path):
    return {
        "failed_with_candidate": b.run_failed_with_candidate(tmp_path),
        "llm_not_accepted": b.run_llm_not_accepted(tmp_path),
        "unstable_not_run": b.run_unstable_not_run(),
    }


@pytest.mark.parametrize("name", ["failed_with_candidate", "llm_not_accepted", "unstable_not_run"])
def test_report_matches_golden(name: str, tmp_path: Path) -> None:
    judged, classification, packs, analyses = _scenarios(tmp_path)[name]
    report = render_report(judged, classification, run_id=RUN_ID, packs=packs, analyses=analyses)
    expected = (GOLDEN / f"{name}.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert report == expected


@pytest.mark.parametrize("name", ["failed_with_candidate", "llm_not_accepted", "unstable_not_run"])
def test_golden_has_the_ac026_sections_in_order(name: str) -> None:
    text = (GOLDEN / f"{name}.md").read_text(encoding="utf-8")
    headings = [line[3:] for line in text.splitlines() if line.startswith("## ")]
    assert headings == list(SECTION_TITLES)
