"""T-102: JUnit adapters (pytest / vitest / playwright). AC-005, AC-006, AC-007 (via SafeXml).

Fixtures under tests/fixtures/junit are byte-identical copies of archived CI artifacts
(see the README there). Synthetic XML is used only for shapes the archive does not contain.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from qa_agent.domain.models import CheckStatus, Counts, TestStatus, Tool
from qa_agent.parsers import junit_playwright, junit_pytest, junit_vitest
from qa_agent.parsers.junit_common import JUnitResult, junit_unreadable_check
from qa_agent.parsers.safe_xml import EVIDENCE_UNREADABLE, ParseStatus, RejectReason, XmlLimits

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "junit"
RUN_OK = FIXTURES / "run-50702947696"
RUN_KOREAN = FIXTURES / "run-50130672035"
RUN_PG_FAIL = FIXTURES / "run-50083115790"

BytesParser = Callable[..., JUnitResult]
ADAPTERS = {
    Tool.PYTEST: junit_pytest,
    Tool.VITEST: junit_vitest,
    Tool.PLAYWRIGHT: junit_playwright,
}


def _xml(body: str) -> bytes:
    return f'<?xml version="1.0" encoding="utf-8"?>{body}'.encode()


def _suite(*cases: str, tests: int | None = None) -> bytes:
    attr = f' tests="{len(cases) if tests is None else tests}"'
    return _xml(f"<testsuites><testsuite name='s'{attr}>{''.join(cases)}</testsuite></testsuites>")


# --------------------------------------------------------------------------- AC-005
AC005 = [
    # (adapter, file, total, skipped)
    (junit_pytest, RUN_OK / "pytest-unit.xml", 228, 1),
    (junit_pytest, RUN_OK / "pytest-postgres.xml", 141, 0),
    (junit_vitest, RUN_OK / "vitest.xml", 123, 0),
    (junit_playwright, RUN_OK / "playwright.xml", 5, 0),
]


def _ac005_id(value: object) -> str | None:
    return value.stem if isinstance(value, Path) else None


@pytest.mark.parametrize(("adapter", "path", "total", "skipped"), AC005, ids=_ac005_id)
def test_ac005_counts_match_exactly(adapter, path: Path, total: int, skipped: int) -> None:
    result = adapter.parse_file(path)
    assert result.ok, result.reason
    assert result.counts == Counts(
        total=total, passed=total - skipped, failed=0, errors=0, skipped=skipped
    )
    assert len(result.cases) == total


@pytest.mark.parametrize(("adapter", "path"), [(a, p) for a, p, _, _ in AC005], ids=_ac005_id)
def test_bytes_and_file_entry_points_agree(adapter, path: Path) -> None:
    from_file = adapter.parse_file(path)
    from_bytes = adapter.parse_bytes(path.read_bytes())
    assert from_bytes.counts == from_file.counts
    assert [c.result for c in from_bytes.cases] == [c.result for c in from_file.cases]


def test_tool_is_set_by_the_adapter_not_the_file() -> None:
    for tool, adapter in ADAPTERS.items():
        path = {
            Tool.PYTEST: RUN_OK / "pytest-unit.xml",
            Tool.VITEST: RUN_OK / "vitest.xml",
            Tool.PLAYWRIGHT: RUN_OK / "playwright.xml",
        }[tool]
        result = adapter.parse_file(path)
        assert result.tool is tool
        assert {c.result.tool for c in result.cases} == {tool}


def test_skipped_case_is_the_one_the_runner_reported() -> None:
    result = junit_pytest.parse_file(RUN_OK / "pytest-unit.xml")
    skipped = [c for c in result.cases if c.result.status is TestStatus.SKIPPED]
    assert len(skipped) == 1
    assert "test_phase115a_seed_benchmark" in skipped[0].result.test_key


@pytest.mark.parametrize(("adapter", "path", "_t", "_s"), AC005, ids=_ac005_id)
def test_test_keys_are_unique_and_stable(adapter, path: Path, _t, _s) -> None:
    result = adapter.parse_file(path)
    keys = [c.result.test_key for c in result.cases]
    assert len(keys) == len(set(keys))
    assert all("::" in k for k in keys)
    assert [c.result.test_key for c in adapter.parse_file(path).cases] == keys


def test_test_key_format_is_classname_then_name() -> None:
    result = junit_pytest.parse_bytes(
        _suite('<testcase classname="tests.test_a" name="test_x" time="0.5"/>')
    )
    assert result.cases[0].result.test_key == "tests.test_a::test_x"


def test_test_key_without_classname_is_just_the_name() -> None:
    result = junit_pytest.parse_bytes(_suite('<testcase name="lonely"/>'))
    assert result.cases[0].result.test_key == "lonely"


def test_duplicate_keys_are_kept_not_dropped() -> None:
    case = '<testcase classname="c" name="n" time="1"/>'
    result = junit_playwright.parse_bytes(_suite(case, case))
    assert result.ok
    assert result.counts is not None and result.counts.total == 2


# --------------------------------------------------------------------------- AC-006
def test_ac006_korean_case_names_survive_unchanged() -> None:
    result = junit_playwright.parse_file(RUN_KOREAN / "playwright.xml")
    assert result.ok
    keys = [c.result.test_key for c in result.cases]
    assert any("핵심 교육 업무 E2E" in k and "출결·성적" in k for k in keys)
    assert any("핵심 로그인 및 권한 경계" in k for k in keys)


def test_ac006_failure_in_the_korean_file_is_normalized() -> None:
    result = junit_playwright.parse_file(RUN_KOREAN / "playwright.xml")
    assert result.counts is not None
    assert result.counts.failed == 1 and result.counts.total == 5
    failed = [c for c in result.cases if c.result.status is TestStatus.FAILED]
    assert len(failed) == 1
    assert failed[0].failure_message == "expect(locator).toBeVisible() failed"
    assert failed[0].failure_type == "expect.toBeVisible"
    assert "E2E 단원평가" in (failed[0].failure_text or "")


SRC_ROOT = Path(__file__).resolve().parents[3] / "src"

# The child must run on a cp949 console whatever the parent environment says: PYTHONIOENCODING is
# ignored by `-I` and may be utf-8 on Linux CI, so the encoding is set explicitly in the script.
_CP949_SCRIPT = r"""
import json, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="cp949")  # strict: the default error handler
sys.stderr.reconfigure(encoding="cp949")
import qa_agent
from qa_agent.parsers import junit_playwright
src_root = Path(sys.argv[3]).resolve()
module_path = Path(qa_agent.__file__).resolve()
assert src_root in module_path.parents, f"foreign qa_agent imported: {module_path}"
res = junit_playwright.parse_file(Path(sys.argv[1]))
keys = [c.result.test_key for c in res.cases]
Path(sys.argv[2]).write_text(json.dumps(keys, ensure_ascii=False), encoding="utf-8")
print(sys.stdout.encoding)
print(ascii(keys[0]))
# U+203A (the Playwright title separator) has no cp949 mapping: raw printing to a cp949 console
# raises. The parser keeps the original text; console output must use errors="replace" (or write
# UTF-8 files), which is what the report stage has to do (T-107).
separator = [k for k in keys if "\u203a" in k][0]
try:
    separator.encode("cp949")
except UnicodeEncodeError:
    print("separator-not-cp949")
sys.stdout.reconfigure(errors="replace")
print(separator)
"""


@pytest.mark.parametrize("parent_io_encoding", ["cp949", "utf-8"])
def test_ac006_cp949_console_does_not_break_parsing_or_utf8_output(
    tmp_path: Path, parent_io_encoding: str
) -> None:
    out = tmp_path / "keys.json"
    env = {
        **os.environ,
        "PYTHONIOENCODING": parent_io_encoding,
        "PYTHONUTF8": "0",
        "PYTHONPATH": str(SRC_ROOT),  # pin the import root: no stray qa_agent can win
    }
    proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
        [
            sys.executable,
            "-s",
            "-c",
            _CP949_SCRIPT,
            str(RUN_KOREAN / "playwright.xml"),
            str(out),
            str(SRC_ROOT),
        ],
        capture_output=True,
        env=env,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode("cp949", "replace")
    lines = proc.stdout.splitlines()
    assert lines[0] == b"cp949"  # really ran under cp949, on any OS
    assert b"separator-not-cp949" in lines  # documents why console output must use replace
    keys = json.loads(out.read_text(encoding="utf-8"))
    expected = [
        c.result.test_key for c in junit_playwright.parse_file(RUN_KOREAN / "playwright.xml").cases
    ]
    assert keys == expected
    assert any("핵심 교육 업무" in k for k in keys)


def test_parent_imports_qa_agent_from_this_checkout() -> None:
    import qa_agent

    assert SRC_ROOT in Path(qa_agent.__file__).resolve().parents


_ONE_CASE = (
    '<testsuites><testsuite tests="1"><testcase classname="c" name="{}"/></testsuite></testsuites>'
)


def test_declared_latin1_encoding_is_decoded_by_the_declaration() -> None:
    data = ('<?xml version="1.0" encoding="iso-8859-1"?>' + _ONE_CASE.format("é")).encode("latin-1")
    result = junit_pytest.parse_bytes(data)
    assert result.ok and result.cases[0].result.test_key == "c::é"


def test_unsupported_multibyte_encoding_is_rejected_not_misdecoded() -> None:
    """Runners write UTF-8 (AC-006). A cp949/euc-kr file must fail closed, never mojibake."""
    data = ('<?xml version="1.0" encoding="euc-kr"?>' + _ONE_CASE.format("한글")).encode("euc-kr")
    result = junit_pytest.parse_bytes(data)
    assert result.reason is RejectReason.MALFORMED
    assert result.cases == ()


# ------------------------------------------------------------------ status mapping
def _only(result: JUnitResult):
    assert result.ok, result.reason
    assert len(result.cases) == 1
    return result.cases[0]


@pytest.mark.parametrize(
    ("child", "status"),
    [
        ("", TestStatus.PASSED),
        ("<failure message='m' type='AssertionError'>body</failure>", TestStatus.FAILED),
        ("<error message='boom' type='RuntimeError'>trace</error>", TestStatus.ERROR),
        ("<skipped message='why'/>", TestStatus.SKIPPED),
        ("<system-out>hello</system-out>", TestStatus.PASSED),
        ("<system-err>warn</system-err>", TestStatus.PASSED),
        ("<unknown-child/>", TestStatus.PASSED),
    ],
)
def test_status_mapping(child: str, status: TestStatus) -> None:
    case = _only(
        junit_pytest.parse_bytes(_suite(f'<testcase classname="c" name="n">{child}</testcase>'))
    )
    assert case.result.status is status


def test_error_wins_over_failure_wins_over_skipped() -> None:
    both = (
        '<testcase classname="c" name="n"><skipped/><failure message="f"/>'
        '<error message="e"/></testcase>'
    )
    assert _only(junit_pytest.parse_bytes(_suite(both))).result.status is TestStatus.ERROR
    fail_skip = '<testcase classname="c" name="n"><skipped/><failure message="f"/></testcase>'
    assert _only(junit_pytest.parse_bytes(_suite(fail_skip))).result.status is TestStatus.FAILED


def test_failure_details_are_carried_raw_for_downstream_stages() -> None:
    case = _only(
        junit_vitest.parse_bytes(
            _suite(
                '<testcase classname="a.test.ts" name="x &gt; y">'
                '<failure message="expected 1 to be 2" type="AssertionError">'
                "\nAssertionError: expected 1 to be 2\n</failure></testcase>"
            )
        )
    )
    assert case.failure_type == "AssertionError"
    assert case.failure_message == "expected 1 to be 2"
    assert "AssertionError: expected 1 to be 2" in (case.failure_text or "")
    assert case.result.test_key == "a.test.ts::x > y"


def test_normalization_and_sanitization_are_not_done_here() -> None:
    """message_hash is T-105 (normalize then hash); the excerpt is the guardrail's output."""
    case = _only(
        junit_pytest.parse_bytes(
            _suite('<testcase classname="c" name="n"><failure message="m"/></testcase>')
        )
    )
    assert case.result.message_hash is None
    assert case.result.message_excerpt_sanitized is None


def test_passed_and_skipped_cases_carry_no_failure_details() -> None:
    result = junit_pytest.parse_bytes(
        _suite(
            '<testcase classname="c" name="a"/>',
            '<testcase classname="c" name="b"><skipped message="s"/></testcase>',
        )
    )
    assert all(
        c.failure_message is None and c.failure_type is None and c.failure_text is None
        for c in result.cases
    )


def test_failure_without_message_attribute_has_text_only() -> None:
    case = _only(
        junit_pytest.parse_bytes(
            _suite('<testcase classname="c" name="n"><failure>just text</failure></testcase>')
        )
    )
    assert case.result.status is TestStatus.FAILED
    assert case.failure_message is None and case.failure_text == "just text"


def test_real_pytest_failure_is_counted_and_keeps_its_message() -> None:
    result = junit_pytest.parse_file(RUN_PG_FAIL / "pytest-postgres.xml")
    assert result.counts == Counts(total=141, passed=140, failed=1, errors=0, skipped=0)
    failed = [c for c in result.cases if c.result.status is TestStatus.FAILED]
    assert failed[0].result.test_key == (
        "tests.test_phase71_stabilization_integration::"
        "test_status_changes_outside_the_api_leave_dated_pauses"
    )
    assert (failed[0].failure_message or "").startswith("AssertionError")


# ----------------------------------------------------------------------- duration
@pytest.mark.parametrize(
    ("time_attr", "expected"),
    [
        ('time="0.050"', 50),
        ('time="1.2345"', 1234),
        ('time="0"', 0),
        ("", None),
        ('time=""', None),
        ('time="abc"', None),
        ('time="-1"', None),
        ('time="nan"', None),
        ('time="inf"', None),
        ('time="1e400"', None),
    ],
)
def test_duration_ms(time_attr: str, expected: int | None) -> None:
    case = _only(
        junit_pytest.parse_bytes(_suite(f'<testcase classname="c" name="n" {time_attr}/>'))
    )
    assert case.result.duration_ms == expected


# ---------------------------------------------------------------------- structure
def test_empty_suite_is_ok_with_zero_cases() -> None:
    result = junit_pytest.parse_bytes(
        _xml('<testsuites><testsuite name="s" tests="0"/></testsuites>')
    )
    assert result.ok and result.cases == ()
    assert result.counts == Counts(total=0, passed=0, failed=0, errors=0, skipped=0)


def test_single_testsuite_root_is_accepted() -> None:
    result = junit_pytest.parse_bytes(
        _xml('<testsuite tests="1"><testcase classname="c" name="n"/></testsuite>')
    )
    assert result.ok and result.counts is not None and result.counts.total == 1


def test_nested_suites_are_not_double_counted() -> None:
    xml = _xml(
        '<testsuites tests="2"><testsuite name="outer" tests="1">'
        '<testcase classname="c" name="a"/>'
        '<testsuite name="inner" tests="1"><testcase classname="c" name="b"/></testsuite>'
        "</testsuite></testsuites>"
    )
    result = junit_pytest.parse_bytes(xml)
    assert result.ok and result.counts is not None and result.counts.total == 2


@pytest.mark.parametrize(
    "xml",
    [
        _xml("<html><body/></html>"),
        _xml("<testcase classname='c' name='n'/>"),
        _xml("<testsuites><testsuite><testcase classname='c'/></testsuite></testsuites>"),
        _xml("<testsuites><testsuite><testcase classname='c' name=''/></testsuite></testsuites>"),
    ],
    ids=["wrong-root", "bare-testcase-root", "missing-name", "empty-name"],
)
def test_wrong_shape_is_rejected_as_malformed(xml: bytes) -> None:
    result = junit_pytest.parse_bytes(xml)
    assert not result.ok
    assert result.status is ParseStatus.REJECTED and result.reason is RejectReason.MALFORMED
    assert result.cases == () and result.counts is None


def test_declared_suite_total_disagreeing_with_the_cases_is_rejected() -> None:
    """A suite that says 3 but lists 2 is truncated or edited: do not trust the counts."""
    result = junit_pytest.parse_bytes(
        _suite('<testcase classname="c" name="a"/>', '<testcase classname="c" name="b"/>', tests=3)
    )
    assert result.reason is RejectReason.MALFORMED


def test_declared_root_total_disagreeing_with_the_cases_is_rejected() -> None:
    xml = _xml(
        '<testsuites tests="9"><testsuite tests="1">'
        '<testcase classname="c" name="a"/></testsuite></testsuites>'
    )
    assert junit_pytest.parse_bytes(xml).reason is RejectReason.MALFORMED


@pytest.mark.parametrize("declared", ["abc", "", "-1", "1.5"])
def test_unparsable_declared_total_is_rejected(declared: str) -> None:
    xml = _xml(
        f'<testsuites><testsuite tests="{declared}">'
        '<testcase classname="c" name="a"/></testsuite></testsuites>'
    )
    assert junit_pytest.parse_bytes(xml).reason is RejectReason.MALFORMED


def test_missing_declared_total_is_tolerated() -> None:
    xml = _xml('<testsuites><testsuite><testcase classname="c" name="a"/></testsuite></testsuites>')
    assert junit_pytest.parse_bytes(xml).ok


# ------------------------------------------------------ SafeXml is the only entry (AC-007)
XXE = b"""<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]>
<testsuites><testsuite tests="1"><testcase classname="c" name="&x;"/></testsuite></testsuites>"""
BOMB = (
    b'<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa">'
    b'<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">'
    b'<!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]><testsuites><testsuite tests="1">'
    b'<testcase classname="c" name="&c;"/></testsuite></testsuites>'
)


@pytest.mark.parametrize("adapter", ADAPTERS.values(), ids=lambda m: m.__name__.rsplit(".", 1)[-1])
@pytest.mark.parametrize(
    ("payload", "reason"),
    [
        (XXE, RejectReason.DTD_FORBIDDEN),
        (BOMB, RejectReason.DTD_FORBIDDEN),
        (b"<testsuites><testsuite", RejectReason.MALFORMED),
        (b"", RejectReason.MALFORMED),
    ],
    ids=["xxe", "entity-bomb", "truncated", "empty"],
)
def test_hostile_or_broken_input_is_rejected_by_every_adapter(
    adapter, payload: bytes, reason: RejectReason
) -> None:
    result = adapter.parse_bytes(payload)
    assert result.status is ParseStatus.REJECTED
    assert result.reason is reason
    assert result.cases == () and result.counts is None


def test_oversize_input_is_rejected_before_parsing() -> None:
    data = _suite('<testcase classname="c" name="n"/>')
    result = junit_pytest.parse_bytes(data, limits=XmlLimits(max_bytes=len(data) - 1))
    assert result.reason is RejectReason.TOO_LARGE


def test_missing_file_is_io_error_not_an_exception(tmp_path: Path) -> None:
    result = junit_vitest.parse_file(tmp_path / "nope.xml")
    assert result.status is ParseStatus.REJECTED and result.reason is RejectReason.IO_ERROR


def test_rejection_does_not_echo_input_content() -> None:
    result = junit_pytest.parse_bytes(XXE)
    assert "passwd" not in repr(result)


# ------------------------------------------------------------ check mapping
def test_rejected_result_makes_its_check_not_run_evidence_unreadable() -> None:
    result = junit_pytest.parse_bytes(XXE)
    check = junit_unreadable_check("backend-unit", required=True, result=result)
    assert check.status is CheckStatus.NOT_RUN
    assert check.reason == EVIDENCE_UNREADABLE
    assert check.required is True and check.check_id == "backend-unit"


def test_accepted_result_cannot_be_mapped_to_unreadable() -> None:
    result = junit_pytest.parse_file(RUN_OK / "playwright.xml")
    with pytest.raises(ValueError, match="accepted"):
        junit_unreadable_check("e2e", required=True, result=result)


def test_result_objects_hold_no_xml_elements() -> None:
    """Callers must not be able to reach back into parser state (and the tree is freed)."""
    result = junit_pytest.parse_file(RUN_OK / "pytest-unit.xml")
    for case in result.cases:
        for value in (case.result, case.failure_type, case.failure_message, case.failure_text):
            assert not hasattr(value, "tag")
