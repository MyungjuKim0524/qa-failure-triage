"""Shared JUnit XML normalization for the pytest / vitest / playwright adapters (T-102).

Requirements: REQ-003, AC-005 (exact aggregates), AC-006 (UTF-8 names), AC-007 (hostile XML).

Design decisions:
- Every byte goes through ``safe_xml`` first; this module never touches an XML parser itself.
- A file whose declared totals disagree with the testcases it contains is REJECTED (MALFORMED)
  rather than trusted: a truncated or edited file must not yield plausible-looking counts.
  The owning check then becomes NOT_RUN(evidence_unreadable) via ``junit_unreadable_check``.
- ``message_hash`` is left unset on purpose (T-105 normalizes numbers/paths/times, then hashes),
  and ``message_excerpt_sanitized`` is left unset because only the guardrail Sanitizer may
  produce it. The raw failure details travel next to the result in ``ParsedCase`` for
  in-process use by the Classifier; they are not part of any persisted or transmitted model.
- Status precedence for one testcase: error > failure > skipped > passed. Unknown child
  elements (system-out, system-err, ...) do not change the status.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from qa_agent.domain.models import CheckResult, Counts, TestCaseResult, TestStatus, Tool
from qa_agent.parsers.safe_xml import (
    ParseStatus,
    RejectReason,
    SafeXmlResult,
    XmlLimits,
    evidence_unreadable_check,
    parse_xml_bytes,
    parse_xml_file,
)

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

KEY_SEPARATOR = "::"
_ROOT_TAGS = frozenset({"testsuites", "testsuite"})


@dataclass(frozen=True)
class ParsedCase:
    """One normalized case plus the raw failure details the Classifier needs (T-105)."""

    result: TestCaseResult
    failure_type: str | None = None
    failure_message: str | None = None
    failure_text: str | None = None


@dataclass(frozen=True)
class JUnitResult:
    """Outcome of one JUnit parse. ``cases`` and ``counts`` are set only when ``ok``."""

    tool: Tool
    status: ParseStatus
    cases: tuple[ParsedCase, ...] = ()
    counts: Counts | None = None
    reason: RejectReason | None = None

    @property
    def ok(self) -> bool:
        return self.status is ParseStatus.OK


def _rejected(tool: Tool, reason: RejectReason) -> JUnitResult:
    return JUnitResult(tool=tool, status=ParseStatus.REJECTED, reason=reason)


def _test_key(classname: str | None, name: str) -> str:
    return f"{classname}{KEY_SEPARATOR}{name}" if classname else name


def _duration_ms(raw: str | None) -> int | None:
    if raw is None:
        return None
    try:
        seconds = float(raw)
    except ValueError:
        return None
    if not math.isfinite(seconds) or seconds < 0:
        return None
    return int(seconds * 1000)


def _status_of(testcase: Element) -> tuple[TestStatus, Element | None]:
    """Status and the element that carries the failure details (None for pass/skip)."""
    tags: dict[str, Element] = {}
    for child in testcase:
        tags.setdefault(child.tag, child)
    for tag, status in (("error", TestStatus.ERROR), ("failure", TestStatus.FAILED)):
        if tag in tags:
            return status, tags[tag]
    if "skipped" in tags:
        return TestStatus.SKIPPED, None
    return TestStatus.PASSED, None


def _case(tool: Tool, testcase: Element) -> ParsedCase | None:
    name = testcase.get("name")
    if not name:
        return None
    status, detail = _status_of(testcase)
    result = TestCaseResult(
        test_key=_test_key(testcase.get("classname"), name),
        tool=tool,
        status=status,
        duration_ms=_duration_ms(testcase.get("time")),
    )
    if detail is None:
        return ParsedCase(result=result)
    return ParsedCase(
        result=result,
        failure_type=detail.get("type"),
        failure_message=detail.get("message"),
        failure_text=detail.text,
    )


def _declared(element: Element) -> int | None | bool:
    """Declared ``tests`` attribute: int, None when absent, False when unusable."""
    raw = element.get("tests")
    if raw is None:
        return None
    if not raw.isascii() or not raw.isdigit():
        return False
    return int(raw)


def _declared_totals_agree(root: Element, total: int) -> bool:
    """Declared ``tests`` values must be well-formed and agree with the cases actually present.

    Checked: the root total, and every leaf suite against its direct testcases. Parent suites
    are only checked for a well-formed number, because producers differ on whether a parent
    counts its children.
    """
    declared_root = _declared(root)
    if declared_root is False or (declared_root is not None and declared_root != total):
        return False
    for suite in root.iter("testsuite"):
        declared = _declared(suite)
        if declared is False:
            return False
        is_leaf = not any(child.tag == "testsuite" for child in suite)
        direct = sum(1 for child in suite if child.tag == "testcase")
        if is_leaf and declared is not None and declared != direct:
            return False
    return True


def normalize(tool: Tool, parsed: SafeXmlResult) -> JUnitResult:
    """Normalize an accepted SafeXml tree into cases and exact aggregates."""
    if not parsed.ok or parsed.root is None:
        return _rejected(tool, parsed.reason or RejectReason.MALFORMED)
    root = parsed.root
    if root.tag not in _ROOT_TAGS:
        return _rejected(tool, RejectReason.MALFORMED)
    cases: list[ParsedCase] = []
    for testcase in root.iter("testcase"):
        case = _case(tool, testcase)
        if case is None:
            return _rejected(tool, RejectReason.MALFORMED)
        cases.append(case)
    if not _declared_totals_agree(root, len(cases)):
        return _rejected(tool, RejectReason.MALFORMED)
    counts = Counts.from_statuses([c.result.status for c in cases])
    return JUnitResult(tool=tool, status=ParseStatus.OK, cases=tuple(cases), counts=counts)


def parse_junit_bytes(tool: Tool, data: bytes, *, limits: XmlLimits | None = None) -> JUnitResult:
    return normalize(tool, parse_xml_bytes(data, limits=limits))


def parse_junit_file(tool: Tool, path: Path, *, limits: XmlLimits | None = None) -> JUnitResult:
    return normalize(tool, parse_xml_file(path, limits=limits))


def junit_unreadable_check(check_id: str, *, required: bool, result: JUnitResult) -> CheckResult:
    """A check whose JUnit evidence was rejected becomes NOT_RUN(evidence_unreadable)."""
    if result.ok:
        raise ValueError("cannot mark a check unreadable from an accepted parse result")
    return evidence_unreadable_check(
        check_id,
        required=required,
        result=SafeXmlResult(status=result.status, reason=result.reason),
    )
