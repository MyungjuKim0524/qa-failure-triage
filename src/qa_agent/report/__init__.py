"""Markdown report (T-111, AC-026): pure rendering of a run's verdict, facts and LLM candidates.

``qa_agent.report.cli`` (``qa-agent analyze``, T-112) is the adapter that runs the pipeline and
writes the report; it is not imported here, so importing the report loads no adapter.
"""

from qa_agent.report.markdown import (
    COMPARISON_SECTION_TITLE,
    REPORT_FORMAT,
    SECTION_TITLES,
    ClusterAnalysisLike,
    SourceLinks,
    render_comparison,
    render_report,
    source_url,
)

__all__ = [
    "COMPARISON_SECTION_TITLE",
    "REPORT_FORMAT",
    "SECTION_TITLES",
    "ClusterAnalysisLike",
    "SourceLinks",
    "render_comparison",
    "render_report",
    "source_url",
]
