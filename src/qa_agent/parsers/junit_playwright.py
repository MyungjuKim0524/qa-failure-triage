"""Playwright JUnit adapter (T-102, AC-005/006). Input is parsed by SafeXml only."""

from __future__ import annotations

from pathlib import Path

from qa_agent.domain.models import Tool
from qa_agent.parsers.junit_common import JUnitResult, parse_junit_bytes, parse_junit_file
from qa_agent.parsers.safe_xml import XmlLimits

TOOL = Tool.PLAYWRIGHT

# test_key = ``<classname>::<name>`` where classname is the spec file and name keeps the
# ``describe › test`` title as written (Korean titles are preserved as UTF-8).


def parse_bytes(data: bytes, *, limits: XmlLimits | None = None) -> JUnitResult:
    return parse_junit_bytes(TOOL, data, limits=limits)


def parse_file(path: Path, *, limits: XmlLimits | None = None) -> JUnitResult:
    return parse_junit_file(TOOL, path, limits=limits)
