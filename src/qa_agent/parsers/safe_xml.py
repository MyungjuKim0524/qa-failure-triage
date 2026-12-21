"""SafeXml: the only way this project parses external XML (T-103, AC-007).

CI artifacts are untrusted input. Parsing goes through ``defusedxml`` and nothing else;
the standard-library XML parsers (``xml.dom``, ``xml.sax``, ``xml.etree`` parsing
functions, ``lxml``) must not be imported anywhere in ``qa_agent.parsers`` (enforced by a test).

Rejected, never raised, for hostile or broken content:

* DTDs of any kind (blocks XXE, external DTDs, parameter entities, entity bombs)
* entity declarations and external references (defense in depth behind the DTD ban)
* input over ``XmlLimits.max_bytes`` (checked before any parsing, and before reading a file)
* nesting deeper than ``XmlLimits.max_depth`` (checked while parsing, so the build aborts early)
* anything that is not a single well-formed document

A rejection maps to ``parse_status=REJECTED`` and, for the owning check,
``NOT_RUN`` with reason ``evidence_unreadable`` (see :func:`evidence_unreadable_check`).
The result never echoes input content, URIs or paths (they are attacker-controlled).
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING

from defusedxml import DTDForbidden, EntitiesForbidden, ExternalReferenceForbidden
from defusedxml.ElementTree import ParseError, iterparse

from qa_agent.domain.models import CheckResult, CheckStatus

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

EVIDENCE_UNREADABLE = "evidence_unreadable"

# Proposed defaults, not yet in the PRD. The largest real JUnit file in the evidence archive is
# about 240 KB with a depth of 4, so these leave a wide margin while still bounding memory.
DEFAULT_MAX_BYTES = 5 * 1024 * 1024
DEFAULT_MAX_DEPTH = 64


class ParseStatus(StrEnum):
    """`parse_status` of one XML artifact."""

    OK = "OK"
    REJECTED = "REJECTED"


class RejectReason(StrEnum):
    """Why an artifact was rejected (diagnostic only; checks always use `evidence_unreadable`)."""

    TOO_LARGE = "TOO_LARGE"
    TOO_DEEP = "TOO_DEEP"
    DTD_FORBIDDEN = "DTD_FORBIDDEN"
    ENTITY_FORBIDDEN = "ENTITY_FORBIDDEN"
    EXTERNAL_REFERENCE = "EXTERNAL_REFERENCE"
    MALFORMED = "MALFORMED"
    IO_ERROR = "IO_ERROR"


@dataclass(frozen=True)
class XmlLimits:
    max_bytes: int = DEFAULT_MAX_BYTES
    max_depth: int = DEFAULT_MAX_DEPTH

    def __post_init__(self) -> None:
        if self.max_bytes < 1:
            raise ValueError("max_bytes must be >= 1")
        if self.max_depth < 1:
            raise ValueError("max_depth must be >= 1")


@dataclass(frozen=True)
class SafeXmlResult:
    """Outcome of one parse. `root` is set only when `status` is OK."""

    status: ParseStatus
    root: Element | None = None
    reason: RejectReason | None = None

    @property
    def ok(self) -> bool:
        return self.status is ParseStatus.OK


def _rejected(reason: RejectReason) -> SafeXmlResult:
    return SafeXmlResult(status=ParseStatus.REJECTED, reason=reason)


def _parse(data: bytes, limits: XmlLimits, *, forbid_dtd: bool = True) -> SafeXmlResult:
    """Parse `data`. `forbid_dtd` exists so tests can exercise the second defense layer."""
    if len(data) > limits.max_bytes:
        return _rejected(RejectReason.TOO_LARGE)

    root: Element | None = None
    depth = 0
    try:
        events = iterparse(
            io.BytesIO(data),
            events=("start", "end"),
            forbid_dtd=forbid_dtd,
            forbid_entities=True,
            forbid_external=True,
        )
        for event, element in events:
            if event == "start":
                depth += 1
                if root is None:
                    root = element
                if depth > limits.max_depth:
                    return _rejected(RejectReason.TOO_DEEP)
            else:
                depth -= 1
    # DefusedXmlException subclasses ValueError, so the specific handlers must come first.
    except DTDForbidden:
        return _rejected(RejectReason.DTD_FORBIDDEN)
    except EntitiesForbidden:
        return _rejected(RejectReason.ENTITY_FORBIDDEN)
    except ExternalReferenceForbidden:
        return _rejected(RejectReason.EXTERNAL_REFERENCE)
    except (ParseError, ValueError, LookupError):
        return _rejected(RejectReason.MALFORMED)

    if root is None:  # defensive: the parser raises on empty input
        return _rejected(RejectReason.MALFORMED)
    return SafeXmlResult(status=ParseStatus.OK, root=root)


def parse_xml_bytes(data: bytes, *, limits: XmlLimits | None = None) -> SafeXmlResult:
    """Parse untrusted XML bytes. Hostile input yields a REJECTED result, not an exception."""
    if not isinstance(data, bytes):
        raise TypeError("parse_xml_bytes expects bytes")
    return _parse(data, limits or XmlLimits())


def parse_xml_file(path: Path, *, limits: XmlLimits | None = None) -> SafeXmlResult:
    """Parse an untrusted XML file.

    The size cap is applied from the file size before reading, and the read itself is bounded
    to ``max_bytes + 1`` so a file that grows after the check still cannot exhaust memory.
    A file that cannot be read is REJECTED (IO_ERROR); deciding whether a *missing* artifact is
    expired rather than unreadable is the collector's job.
    """
    limits = limits or XmlLimits()
    try:
        if path.stat().st_size > limits.max_bytes:
            return _rejected(RejectReason.TOO_LARGE)
        with path.open("rb") as handle:
            data = handle.read(limits.max_bytes + 1)
    except (OSError, ValueError):  # ValueError: embedded NUL in the path
        return _rejected(RejectReason.IO_ERROR)
    return _parse(data, limits)


def evidence_unreadable_check(
    check_id: str, *, required: bool, result: SafeXmlResult
) -> CheckResult:
    """The check whose evidence was rejected becomes NOT_RUN(evidence_unreadable) (AC-007)."""
    if result.ok:
        raise ValueError("cannot mark a check unreadable from an accepted parse result")
    return CheckResult(
        check_id=check_id,
        required=required,
        status=CheckStatus.NOT_RUN,
        reason=EVIDENCE_UNREADABLE,
    )
