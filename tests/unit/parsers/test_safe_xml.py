"""SafeXml tests (T-103, AC-007).

All payloads are synthetic. Hostile inputs must be rejected without touching the
network or the file system and without exhausting time or memory.
"""

from __future__ import annotations

import ast
import socket
import time
from pathlib import Path

import pytest

from qa_agent.domain.models import CheckResult, CheckStatus
from qa_agent.parsers import safe_xml
from qa_agent.parsers.safe_xml import (
    EVIDENCE_UNREADABLE,
    ParseStatus,
    RejectReason,
    XmlLimits,
    evidence_unreadable_check,
    parse_xml_bytes,
    parse_xml_file,
)

VALID_JUNIT = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<testsuites><testsuite name="s" tests="2" failures="1">'
    '<testcase classname="a.b" name="test_ok" time="0.01"/>'
    '<testcase classname="a.b" name="test_한글" time="0.02">'
    '<failure message="boom">trace</failure></testcase>'
    "</testsuite></testsuites>"
).encode()

XXE_FILE = (
    b'<?xml version="1.0"?>\n'
    b'<!DOCTYPE r [<!ENTITY xxe SYSTEM "file:///synthetic/secret.txt">]>\n'
    b"<r>&xxe;</r>"
)
XXE_HTTP = (
    b'<?xml version="1.0"?>\n'
    b'<!DOCTYPE r [<!ENTITY xxe SYSTEM "http://127.0.0.1:9/x">]>\n'
    b"<r>&xxe;</r>"
)
EXTERNAL_DTD = b'<?xml version="1.0"?>\n<!DOCTYPE r SYSTEM "http://127.0.0.1:9/x.dtd">\n<r/>'
PARAMETER_ENTITY = (
    b'<?xml version="1.0"?>\n'
    b'<!DOCTYPE r [<!ENTITY % p SYSTEM "http://127.0.0.1:9/p.dtd"> %p;]>\n'
    b"<r/>"
)
BILLION_LAUGHS = (
    b'<?xml version="1.0"?>\n'
    b"<!DOCTYPE lolz [\n"
    b'<!ENTITY lol "lol">\n'
    b'<!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">\n'
    b'<!ENTITY lol3 "&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;">\n'
    b'<!ENTITY lol4 "&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;">\n'
    b'<!ENTITY lol5 "&lol4;&lol4;&lol4;&lol4;&lol4;&lol4;&lol4;&lol4;&lol4;&lol4;">\n'
    b'<!ENTITY lol6 "&lol5;&lol5;&lol5;&lol5;&lol5;&lol5;&lol5;&lol5;&lol5;&lol5;">\n'
    b'<!ENTITY lol7 "&lol6;&lol6;&lol6;&lol6;&lol6;&lol6;&lol6;&lol6;&lol6;&lol6;">\n'
    b'<!ENTITY lol8 "&lol7;&lol7;&lol7;&lol7;&lol7;&lol7;&lol7;&lol7;&lol7;&lol7;">\n'
    b'<!ENTITY lol9 "&lol8;&lol8;&lol8;&lol8;&lol8;&lol8;&lol8;&lol8;&lol8;&lol8;">\n'
    b"]>\n"
    b"<lolz>&lol9;</lolz>"
)
QUADRATIC_BLOWUP = (
    b'<?xml version="1.0"?>\n'
    b'<!DOCTYPE r [<!ENTITY a "' + b"a" * 5000 + b'">]>\n'
    b"<r>" + b"&a;" * 5000 + b"</r>"
)


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Any socket use during a test is a failure (AC-007: no external access)."""

    def _blocked(*args: object, **kwargs: object) -> None:
        raise AssertionError("network access attempted during XML parsing")

    monkeypatch.setattr(socket.socket, "connect", _blocked)
    monkeypatch.setattr(socket, "create_connection", _blocked)
    monkeypatch.setattr(socket, "getaddrinfo", _blocked)


# ------------------------------------------------------------------ happy path
def test_valid_junit_parses_ok() -> None:
    result = parse_xml_bytes(VALID_JUNIT)
    assert result.status is ParseStatus.OK
    assert result.ok
    assert result.reason is None
    assert result.root is not None
    assert result.root.tag == "testsuites"
    names = [tc.get("name") for tc in result.root.iter("testcase")]
    assert names == ["test_ok", "test_한글"]  # UTF-8 preserved


def test_valid_file_parses_ok(tmp_path: Path) -> None:
    path = tmp_path / "junit.xml"
    path.write_bytes(VALID_JUNIT)
    result = parse_xml_file(path)
    assert result.ok
    assert result.root is not None and result.root.tag == "testsuites"


def test_depth_at_limit_is_accepted() -> None:
    limits = XmlLimits(max_depth=5)
    data = b"<a><b><c><d><e/></d></c></b></a>"  # depth 5
    assert parse_xml_bytes(data, limits=limits).ok


def test_size_at_limit_is_accepted() -> None:
    data = b"<a/>"
    assert parse_xml_bytes(data, limits=XmlLimits(max_bytes=len(data))).ok


# -------------------------------------------------- AC-007: four hostile kinds
@pytest.mark.parametrize(
    ("payload", "reason"),
    [
        pytest.param(XXE_FILE, RejectReason.DTD_FORBIDDEN, id="xxe-file"),
        pytest.param(XXE_HTTP, RejectReason.DTD_FORBIDDEN, id="xxe-http"),
        pytest.param(EXTERNAL_DTD, RejectReason.DTD_FORBIDDEN, id="external-dtd"),
        pytest.param(PARAMETER_ENTITY, RejectReason.DTD_FORBIDDEN, id="parameter-entity"),
    ],
)
def test_xxe_rejected_without_external_access(
    payload: bytes, reason: RejectReason, no_network: None, tmp_path: Path
) -> None:
    result = parse_xml_bytes(payload)
    assert result.status is ParseStatus.REJECTED
    assert result.root is None
    assert result.reason is reason


def test_xxe_file_content_never_leaks(no_network: None, tmp_path: Path) -> None:
    canary = tmp_path / "secret.txt"
    canary.write_text("CANARY-SYNTHETIC-0001", encoding="utf-8")
    payload = (
        b'<?xml version="1.0"?>\n<!DOCTYPE r [<!ENTITY xxe SYSTEM "'
        + canary.as_uri().encode()
        + b'">]>\n<r>&xxe;</r>'
    )
    result = parse_xml_bytes(payload)
    assert result.status is ParseStatus.REJECTED
    assert result.root is None
    assert "CANARY-SYNTHETIC-0001" not in repr(result)
    assert str(canary) not in repr(result)  # hostile paths/URIs are not echoed either


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param(BILLION_LAUGHS, id="billion-laughs"),
        pytest.param(QUADRATIC_BLOWUP, id="quadratic-blowup"),
    ],
)
def test_entity_bomb_rejected_quickly(payload: bytes) -> None:
    started = time.monotonic()
    result = parse_xml_bytes(payload)
    elapsed = time.monotonic() - started
    assert result.status is ParseStatus.REJECTED
    assert result.root is None
    assert result.reason is RejectReason.DTD_FORBIDDEN
    assert elapsed < 2.0  # no expansion happened


def test_entity_declaration_rejected_even_if_dtd_check_were_off() -> None:
    """Defense in depth: the entity/external handlers are mapped to their own reasons."""
    result = safe_xml._parse(  # noqa: SLF001 - exercising the internal layered guard
        BILLION_LAUGHS, XmlLimits(), forbid_dtd=False
    )
    assert result.reason is RejectReason.ENTITY_FORBIDDEN
    result = safe_xml._parse(  # noqa: SLF001
        XXE_HTTP, XmlLimits(), forbid_dtd=False
    )
    assert result.reason in (RejectReason.ENTITY_FORBIDDEN, RejectReason.EXTERNAL_REFERENCE)


def test_oversize_rejected_before_parsing() -> None:
    limits = XmlLimits(max_bytes=100)
    data = b"<a>" + b"x" * 200 + b"</a>"
    result = parse_xml_bytes(data, limits=limits)
    assert result.status is ParseStatus.REJECTED
    assert result.reason is RejectReason.TOO_LARGE
    assert result.root is None


def test_oversize_with_default_limit() -> None:
    data = b"<a>" + b"x" * XmlLimits().max_bytes + b"</a>"
    result = parse_xml_bytes(data)
    assert result.reason is RejectReason.TOO_LARGE


def test_oversize_file_rejected_without_reading_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "big.xml"
    path.write_bytes(b"<a>" + b"x" * 500 + b"</a>")

    def _no_open(*args: object, **kwargs: object) -> None:
        raise AssertionError("oversize file must be rejected from its size, not opened")

    # parse_xml_file reads through Path.open(); blocking it proves the file is never opened.
    monkeypatch.setattr(Path, "open", _no_open)
    result = parse_xml_file(path, limits=XmlLimits(max_bytes=100))
    assert result.reason is RejectReason.TOO_LARGE


def test_oversize_file_grown_after_stat_is_still_bounded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file whose size changes between stat and read cannot exceed the cap in memory."""
    path = tmp_path / "grow.xml"
    path.write_bytes(b"<a>" + b"x" * 500 + b"</a>")
    real_stat = Path.stat

    class _Small:
        st_size = 4

    monkeypatch.setattr(
        Path, "stat", lambda self, *a, **k: _Small() if self == path else real_stat(self, *a, **k)
    )
    result = parse_xml_file(path, limits=XmlLimits(max_bytes=100))
    assert result.reason is RejectReason.TOO_LARGE


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param(b"<a><b></a>", id="mismatched-tags"),
        pytest.param(b"<a>", id="unclosed"),
        pytest.param(b"", id="empty"),
        pytest.param(b"   \n", id="whitespace-only"),
        pytest.param(b"not xml at all", id="plain-text"),
        pytest.param(b"<a/><b/>", id="two-roots"),
        pytest.param(b"<a/>trailing", id="trailing-junk"),
        pytest.param(b"<a>&undefined;</a>", id="undefined-entity"),
        pytest.param(b"<a\x00/>", id="nul-byte"),
        pytest.param(b'<?xml version="1.0" encoding="no-such-enc"?><a/>', id="unknown-encoding"),
        pytest.param(b"<a>\xff\xfe</a>", id="invalid-utf8"),
        pytest.param(VALID_JUNIT[: len(VALID_JUNIT) // 2], id="truncated-junit"),
    ],
)
def test_malformed_rejected(payload: bytes) -> None:
    result = parse_xml_bytes(payload)
    assert result.status is ParseStatus.REJECTED
    assert result.root is None
    assert result.reason is RejectReason.MALFORMED


def test_deep_nesting_rejected_early() -> None:
    depth = 10_000  # well under the default byte cap, far over the depth cap
    data = b"<a>" * depth + b"</a>" * depth
    assert len(data) < XmlLimits().max_bytes
    started = time.monotonic()
    result = parse_xml_bytes(data)
    assert time.monotonic() - started < 2.0
    assert result.status is ParseStatus.REJECTED
    assert result.reason is RejectReason.TOO_DEEP
    assert result.root is None


def test_depth_one_over_limit_rejected() -> None:
    limits = XmlLimits(max_depth=3)
    assert parse_xml_bytes(b"<a><b><c/></b></a>", limits=limits).ok
    result = parse_xml_bytes(b"<a><b><c><d/></c></b></a>", limits=limits)
    assert result.reason is RejectReason.TOO_DEEP


def test_unreadable_file_is_rejected_not_raised(tmp_path: Path) -> None:
    result = parse_xml_file(tmp_path / "missing.xml")
    assert result.status is ParseStatus.REJECTED
    assert result.reason is RejectReason.IO_ERROR


def test_nul_in_path_is_rejected_not_raised(tmp_path: Path) -> None:
    """os.stat/open raise ValueError (not OSError) for an embedded NUL; it must not escape."""
    result = parse_xml_file(Path(str(tmp_path / "junit.xml") + "\x00.xml"))
    assert result.status is ParseStatus.REJECTED
    assert result.reason is RejectReason.IO_ERROR
    assert result.root is None


def test_directory_path_is_rejected_not_raised(tmp_path: Path) -> None:
    result = parse_xml_file(tmp_path)
    assert result.status is ParseStatus.REJECTED
    assert result.reason is RejectReason.IO_ERROR


def test_result_never_echoes_input_content() -> None:
    secret = "SYNTHETIC-TOKEN-ABCDEF"
    payload = f"<a><b>{secret}</a>".encode()
    result = parse_xml_bytes(payload)
    assert result.status is ParseStatus.REJECTED
    assert secret not in repr(result)


# ------------------------------------------------- NOT_RUN(evidence_unreadable)
def test_rejected_result_maps_to_not_run_evidence_unreadable() -> None:
    rejected = parse_xml_bytes(XXE_FILE)
    check = evidence_unreadable_check("unit-tests", required=True, result=rejected)
    assert isinstance(check, CheckResult)
    assert check.check_id == "unit-tests"
    assert check.required is True
    assert check.status is CheckStatus.NOT_RUN
    assert check.reason == EVIDENCE_UNREADABLE == "evidence_unreadable"
    assert check.counts is None


@pytest.mark.parametrize("required", [True, False])
def test_mapping_keeps_required_flag(required: bool) -> None:
    rejected = parse_xml_bytes(b"<a>")
    check = evidence_unreadable_check("lint", required=required, result=rejected)
    assert check.required is required
    assert check.status is CheckStatus.NOT_RUN


def test_mapping_refuses_an_accepted_result() -> None:
    ok = parse_xml_bytes(VALID_JUNIT)
    with pytest.raises(ValueError, match="accepted"):
        evidence_unreadable_check("unit-tests", required=True, result=ok)


# ---------------------------------------------------------------- limits config
@pytest.mark.parametrize("kwargs", [{"max_bytes": 0}, {"max_bytes": -1}, {"max_depth": 0}])
def test_invalid_limits_rejected(kwargs: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        XmlLimits(**kwargs)


def test_non_bytes_input_is_a_programming_error() -> None:
    with pytest.raises(TypeError):
        parse_xml_bytes("<a/>")  # type: ignore[arg-type]


# ----------------------------------------------- no standard-library XML parser
_FORBIDDEN_PREFIXES = ("xml.dom", "xml.sax", "xml.parsers", "xml.etree.cElementTree", "lxml")
_ALLOWED_ETREE_NAMES = {"Element"}  # type annotation only


def _imports(path: Path) -> list[tuple[str, set[str]]]:
    found: list[tuple[str, set[str]]] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.extend((a.name, set()) for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.append((node.module, {a.name for a in node.names}))
    return found


def test_parsers_package_does_not_import_stdlib_xml_parsers() -> None:
    parsers_dir = Path(safe_xml.__file__).parent
    offenders: list[str] = []
    sources = sorted(parsers_dir.rglob("*.py"))  # includes sub-packages
    assert sources, "no parser sources found"
    for path in sources:
        label = path.relative_to(parsers_dir).as_posix()
        for module, names in _imports(path):
            if module == "xml" or module.startswith(_FORBIDDEN_PREFIXES):
                offenders.append(f"{label}: {module}")
            elif module == "xml.etree.ElementTree" and not names <= _ALLOWED_ETREE_NAMES:
                offenders.append(f"{label}: {module} {sorted(names - _ALLOWED_ETREE_NAMES)}")
            elif module.startswith("xml.etree") and module != "xml.etree.ElementTree":
                offenders.append(f"{label}: {module}")
            elif module == "xml.etree.ElementTree" and not names:  # plain `import ...`
                offenders.append(f"{label}: import {module}")
    assert offenders == []


def test_import_scan_covers_subpackages(tmp_path: Path) -> None:
    """The scan helper sees imports in nested modules (guards the rglob widening)."""
    nested = tmp_path / "sub" / "deep"
    nested.mkdir(parents=True)
    (nested / "bad.py").write_text("import xml.dom.minidom\n", encoding="utf-8")
    found = [m for p in sorted(tmp_path.rglob("*.py")) for m, _ in _imports(p)]
    assert "xml.dom.minidom" in found
    assert "xml.dom.minidom".startswith(_FORBIDDEN_PREFIXES)


def test_safe_xml_uses_defusedxml() -> None:
    modules = [m for m, _ in _imports(Path(safe_xml.__file__))]
    assert any(m.startswith("defusedxml") for m in modules)
