"""pytest JUnit adapter (T-102, AC-005/006). Input is parsed by SafeXml only."""

from __future__ import annotations

from pathlib import Path

from qa_agent.domain.models import Tool
from qa_agent.parsers.junit_common import JUnitResult, parse_junit_bytes, parse_junit_file
from qa_agent.parsers.safe_xml import XmlLimits

TOOL = Tool.PYTEST

# test_key = ``<classname>::<name>``, e.g. ``tests.test_api::test_health_contract_and_headers``.


def parse_bytes(data: bytes, *, limits: XmlLimits | None = None) -> JUnitResult:
    return parse_junit_bytes(TOOL, data, limits=limits)


def parse_file(path: Path, *, limits: XmlLimits | None = None) -> JUnitResult:
    return parse_junit_file(TOOL, path, limits=limits)
