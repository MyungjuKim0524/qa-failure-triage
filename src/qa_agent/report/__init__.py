"""Markdown report (T-111, AC-026): pure rendering of a run's verdict, facts and LLM candidates."""

from qa_agent.report.markdown import (
    REPORT_FORMAT,
    SECTION_TITLES,
    ClusterAnalysisLike,
    render_report,
)

__all__ = ["REPORT_FORMAT", "SECTION_TITLES", "ClusterAnalysisLike", "render_report"]
