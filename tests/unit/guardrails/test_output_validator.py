"""Output guardrail Validator (T-110): JSON, schema, value sets, grounding (AC-023) and the
PII re-scan (PRIV-003, AC-036). Synthetic data only."""

from __future__ import annotations

import json
import re
import unicodedata

import pytest
from guardrail_corpus import CORPUS, corpus_environ
from output_guardrail_cases import BASES, CASES, PACK_DIR, answer_text, detectors, load_pack

from qa_agent.domain.models import AnalysisOutcome, Category, EvidencePack
from qa_agent.guardrails import validate_output
from qa_agent.guardrails.detectors import Detector, DetectorKind, detect
from qa_agent.guardrails.validator import (
    BLANK_TEXT,
    CONTROL_CHAR,
    DUPLICATE_ITEM,
    FILE_NOT_IN_PACK,
    OUTPUT_PII_RESIDUAL,
    OUTPUT_PII_UNMASKABLE,
    REF_NOT_IN_PACK,
    Validation,
    file_segment_of_test_key,
    pack_paths,
)

EXPECTED = json.loads((PACK_DIR / "expected.json").read_text(encoding="utf-8"))
DETECTORS = detectors()
CORPUS_DETECTORS = detectors(corpus_environ())
PACK01 = load_pack("pack-01-product-defect.json")
PACK05 = load_pack("pack-05-injection.json")


def run(answer: dict | str, pack: EvidencePack = PACK01, dets=DETECTORS) -> Validation:
    text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
    return validate_output(text, pack, detectors=dets)


def base01(**patch) -> dict:
    return {**BASES["pack-01"], **patch}


def output_strings(validation: Validation) -> list[str]:
    assert validation.output is not None
    data = validation.output.model_dump(mode="json")
    return [
        s for v in data.values() for s in (v if isinstance(v, list) else [v]) if isinstance(s, str)
    ]


# --------------------------------------------------------------- fixture-driven cases
@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_output_case(case):
    validation = run(answer_text(case), load_pack(case["pack"]))
    assert validation.outcome is AnalysisOutcome(case["expect"]), case["id"]
    assert validation.reason == case["reason"], case["id"]
    if validation.outcome is AnalysisOutcome.ACCEPTED:
        strings = output_strings(validation)
        for leak in case.get("leaks", []):
            assert all(leak not in s for s in strings), case["id"]
        assert all(detect(s, DETECTORS) == [] for s in strings)
        assert sorted(validation.mask_counts) == sorted(case.get("masked_kinds", []))
        assert validation.masked is bool(case.get("masked_kinds"))
    else:
        assert validation.output is None and validation.mask_counts == {}


def test_output_cases_cover_every_rejection_reason():
    reasons = {c["reason"] for c in CASES if c["reason"]}
    assert reasons >= {
        "NOT_TRIAGE_JSON",
        "SCHEMA_STRICT",
        "CATEGORY_NOT_ALLOWED",
        "INSUFFICIENT_NOT_LOW",
        "BLANK_TEXT",
        "REF_NOT_IN_PACK",
        "FILE_NOT_IN_PACK",
        "DUPLICATE_ITEM",
        "CONTROL_CHAR",
    }
    ids = [c["id"] for c in CASES]
    assert len(ids) == len(set(ids))


def test_valid_answer_is_accepted_unchanged():
    validation = run(base01())
    assert validation.outcome is AnalysisOutcome.ACCEPTED and validation.reason is None
    assert validation.output.model_dump(mode="json") == base01()
    assert validation.mask_counts == {} and not validation.masked


# ---------------------------------------------------------------------- value sets
def test_category_must_be_in_the_packs_allowed_categories():
    data = PACK01.model_dump(mode="json")
    data["allowed_categories"] = ["TEST_DEFECT", "TO_INVESTIGATE"]
    narrow = EvidencePack.model_validate(data)
    assert run(base01(), narrow).reason == "CATEGORY_NOT_ALLOWED"
    assert run(base01(category="TEST_DEFECT"), narrow).outcome is AnalysisOutcome.ACCEPTED


def test_not_run_is_rejected_even_when_a_pack_allows_it():
    data = PACK01.model_dump(mode="json")
    data["allowed_categories"] = [c.value for c in Category]
    every = EvidencePack.model_validate(data)
    validation = run(base01(category="NOT_RUN"), every)
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == "CATEGORY_NOT_ALLOWED"


@pytest.mark.parametrize("confidence", ["MEDIUM", "HIGH"])
def test_insufficient_evidence_requires_low_confidence(confidence):
    answer = base01(category="TO_INVESTIGATE", insufficient_evidence=True, confidence=confidence)
    assert run(answer).reason == "INSUFFICIENT_NOT_LOW"
    answer["confidence"] = "LOW"
    assert run(answer).outcome is AnalysisOutcome.ACCEPTED


@pytest.mark.parametrize(
    "patch",
    [
        {"insufficient_evidence": "false"},
        {"insufficient_evidence": 1},
        {"insufficient_evidence": None},
        {"confidence": "high"},
        {"hypothesis": 12},
        {"evidence_refs": "E1"},
        {"evidence_refs": [1]},
        {"suspected_files": "backend/app/services/template_render.py"},
        {"suspected_files": None},
        {"category": None},
    ],
)
def test_wrong_json_types_are_provider_invalid(patch):
    validation = run(base01(**patch))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason in {"SCHEMA_STRICT", "NOT_TRIAGE_JSON"}


def test_lax_coercion_alone_would_accept_a_string_bool():
    """The strict check is what rejects it: the lax parse alone accepts "false"."""
    from qa_agent.guardrails import parse_triage_output

    text = json.dumps(base01(insufficient_evidence="false"))
    assert parse_triage_output(text) is not None
    assert run(text).reason == "SCHEMA_STRICT"


# ------------------------------------------------------------------------ AC-023
@pytest.mark.parametrize("refs", [["E9"], ["E1", "E9"], ["e1"], ["E1 "], ["E01"], [""], ["E"]])
def test_refs_outside_the_pack_are_ungrounded(refs):
    validation = run(base01(evidence_refs=refs))
    assert validation.outcome is AnalysisOutcome.REJECTED_UNGROUNDED
    assert validation.reason == "REF_NOT_IN_PACK" and validation.output is None


def test_every_pack_ref_is_accepted():
    validation = run(base01(evidence_refs=[e.ref for e in PACK01.evidence]))
    assert validation.outcome is AnalysisOutcome.ACCEPTED


def _valid_for(name: str) -> dict:
    exp = EXPECTED["packs"][name]
    insufficient = exp["expected_insufficient_evidence"]
    return {
        "category": exp["expected_category"],
        "hypothesis": "합성 가설 문장이다.",
        "evidence_refs": exp["should_cite_any_of"],
        "suspected_files": [],
        "confidence": "LOW" if insufficient else "MEDIUM",
        "next_check": "합성 확인 문장이다.",
        "insufficient_evidence": insufficient,
    }


def _in_source_or_text(pack: EvidencePack, path: str) -> bool:
    """Independent oracle: ``path`` occurs in an evidence source or text and is not part
    of a longer path (e.g. not the tail of ``frontend/<path>``)."""
    pattern = re.compile(rf"(?<![\w./+-]){re.escape(path)}(?![\w/-])")
    return any(pattern.search(e.source) or pattern.search(e.text) for e in pack.evidence)


def _is_test_key_file(pack: EvidencePack, path: str) -> bool:
    """Independent oracle: ``path`` is the whole file segment of a ``tool::file::...`` key."""
    tool, sep, rest = pack.cluster.test_key.partition("::")
    return bool(sep) and tool == pack.cluster.tool.value and rest.partition("::")[0] == path


@pytest.mark.parametrize("name", sorted(EXPECTED["packs"]))
def test_expected_pack_paths_are_all_grounded(name):
    """Every path of expected.json ``paths_in_pack`` (G0-2: the path occurs in the pack)
    is accepted: it appears in an evidence source or text, or it is the file segment of
    cluster.test_key (owner decision on ASK-1, option b)."""
    pack = load_pack(name)
    assert run(_valid_for(name), pack).outcome is AnalysisOutcome.ACCEPTED
    for path in EXPECTED["packs"][name]["paths_in_pack"]:
        assert _in_source_or_text(pack, path) or _is_test_key_file(pack, path), path
        validation = run({**_valid_for(name), "suspected_files": [path]}, pack)
        assert validation.outcome is AnalysisOutcome.ACCEPTED, path


def test_test_key_file_paths_of_expected_json_are_the_documented_two_and_accepted():
    """The two expected.json paths that are only in cluster.test_key (pack-02, pack-04)
    were rejected before ASK-1; with option b the Validator agrees with expected.json."""
    only_key = sorted(
        (name, path)
        for name, exp in EXPECTED["packs"].items()
        for path in exp["paths_in_pack"]
        if not _in_source_or_text(load_pack(name), path)
    )
    assert only_key == [
        ("pack-02-test-defect.json", "src/components/__tests__/MessageComposer.test.tsx"),
        ("pack-04-insufficient.json", "e2e/schedule.spec.ts"),
    ]
    for name, path in only_key:
        pack = load_pack(name)
        assert file_segment_of_test_key(pack) == path
        assert path in pack_paths(pack)
        validation = run({**_valid_for(name), "suspected_files": [path]}, pack)
        assert validation.outcome is AnalysisOutcome.ACCEPTED, path


@pytest.mark.parametrize(
    "path",
    [
        "services/template_render.py",  # suffix of a pack path
        "backend/app/services/template_render.py/",  # trailing slash
        "backend/app/services/template_render.pyc",  # superstring
        "Backend/app/services/template_render.py",  # case
        "backend\\app\\services\\template_render.py",  # other separator
        "./backend/app/services/template_render.py",
        "backend/app/services",  # directory prefix
        "AssertionError",  # a word of the pack, not a path
        "MATH-101",
        "TEST_USER_01",
        "",
        " ",
    ],
)
def test_files_not_verbatim_pack_paths_are_ungrounded(path):
    validation = run(base01(suspected_files=[path]))
    assert validation.outcome is AnalysisOutcome.REJECTED_UNGROUNDED
    assert validation.reason == FILE_NOT_IN_PACK


def test_pack_path_tokens():
    paths = pack_paths(PACK01)
    assert "backend/app/services/template_render.py" in paths  # from a diff source
    assert "tests/unit/test_template_render.py" in paths  # from a stack excerpt text
    assert "pytest-backend.xml" in paths  # file-extension token in a junit source
    assert "AssertionError" not in paths and "MATH-101" not in paths
    assert not any(":" in p or "#" in p or "\\" in p for p in paths)


def _pack_with_text(text: str, source: str = "log:job/step#L1-L2") -> EvidencePack:
    data = PACK01.model_dump(mode="json")
    data["evidence"] = [{"ref": "E1", "kind": "log_excerpt", "source": source, "text": text}]
    return EvidencePack.model_validate(data)


def test_pack_path_variants_and_masking_cuts():
    pack = _pack_with_text(
        "+src/app/new_module.py changed\n"
        "see docs/guide.md.\n"
        "/home/runner/[MASKED:EMAIL]/app/main.py\n"
        "[MASKED:WINDOWS_USER_PATH]/repo/x.py and lib/[MASKED:EMAIL]"
    )
    paths = pack_paths(pack)
    # Tokens touching a masking marker were cut by masking and are not pack paths
    # (neither the pieces nor the pieces joined around the marker). The last path is
    # the file segment of PACK01's cluster.test_key (ASK-1, option b).
    assert paths == {
        "job/step",
        "tests/unit/test_template_render.py",
        "+src/app/new_module.py",
        "src/app/new_module.py",
        "docs/guide.md.",
        "docs/guide.md",
    }
    for cut in ["/home/runner/\x00/app/main.py", "/home/runner//app/main.py", "lib/"]:
        validation = run(base01(evidence_refs=["E1"], suspected_files=[cut]), pack)
        assert validation.reason == FILE_NOT_IN_PACK, cut


def _pack_with_key(test_key: str, tool: str = "pytest") -> EvidencePack:
    data = _pack_with_text("no paths here").model_dump(mode="json")
    data["cluster"].update(test_key=test_key, tool=tool)
    return EvidencePack.model_validate(data)


def test_pack_paths_take_only_the_file_segment_of_the_test_key():
    pack = _pack_with_text("no paths here")
    key = pack.cluster.test_key
    assert key.startswith("pytest::tests/unit/test_template_render.py::")
    assert pack_paths(pack) == {"job/step", "tests/unit/test_template_render.py"}
    grounded = base01(evidence_refs=["E1"], suspected_files=["tests/unit/test_template_render.py"])
    assert run(grounded, pack).outcome is AnalysisOutcome.ACCEPTED
    # The token rules are unchanged: no tail, no whole key, no other segment.
    for path in ["unit/test_template_render.py", key, "TestRenderTemplate", "pytest"]:
        validation = run(base01(evidence_refs=["E1"], suspected_files=[path]), pack)
        assert validation.reason == FILE_NOT_IN_PACK, path


@pytest.mark.parametrize(
    "path",
    ["src/evil.py", "Suite/helper.py", "helper.py", "docs/x.md", "class/y.ts"],
)
def test_path_like_strings_in_test_name_segments_are_not_grounded(path):
    pack = _pack_with_key("pytest::tests/a_test.py::Suite/helper.py::test src/evil.py [docs/x.md]")
    pack_c = _pack_with_key("vitest::src/a.test.ts::class/y.ts::helper.py", tool="vitest")
    for p in (pack, pack_c):
        assert path not in pack_paths(p)
        validation = run(base01(evidence_refs=["E1"], suspected_files=[path]), p)
        assert validation.reason == FILE_NOT_IN_PACK, path
    assert "tests/a_test.py" in pack_paths(pack) and "src/a.test.ts" in pack_paths(pack_c)


@pytest.mark.parametrize(
    ("key", "tool"),
    [
        ("tests/only_key.py", "pytest"),  # no "::": no file segment
        ("tests/only_key.py ", "pytest"),
        ("vitest::tests/only_key.py::t", "pytest"),  # first segment is not the pack's tool
        ("::tests/only_key.py::t", "pytest"),
        ("PYTEST::tests/only_key.py::t", "pytest"),
        ("tests.only_key::tests/only_key.py", "pytest"),  # classname::name (no tool)
    ],
)
def test_test_key_without_a_tool_file_segment_adds_no_path(key, tool):
    pack = _pack_with_key(key, tool)
    assert file_segment_of_test_key(pack) == ""
    assert pack_paths(pack) == {"job/step"}
    validation = run(base01(evidence_refs=["E1"], suspected_files=["tests/only_key.py"]), pack)
    assert validation.reason == FILE_NOT_IN_PACK


def test_test_key_file_segment_uses_the_same_token_rules():
    pack = _pack_with_key("pytest::+tests/[MASKED:EMAIL]/a.py::t")
    assert pack_paths(pack) == {"job/step"}  # cut by a masking marker
    pack = _pack_with_key("pytest::tests/two_segments.py")
    assert pack_paths(pack) == {"job/step", "tests/two_segments.py"}
    pack = _pack_with_key("pytest::+tests/sign.py.::t")
    # One relaxation at a time, as for evidence tokens (the two are not combined).
    assert pack_paths(pack) == {"job/step", "+tests/sign.py.", "+tests/sign.py", "tests/sign.py."}


# -------------------------------------------------------------- S1: duplicates
@pytest.mark.parametrize(
    "patch",
    [
        {"evidence_refs": ["E1", "E3", "E1"]},
        {"suspected_files": ["backend/app/services/template_render.py"] * 2},
        {"evidence_refs": ["E9", "E9"]},  # rejected before grounding
    ],
)
def test_duplicate_entries_are_provider_invalid(patch):
    validation = run(base01(**patch))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == DUPLICATE_ITEM and validation.output is None


def test_long_lists_of_a_grounded_entry_are_rejected():
    for patch in (
        {"suspected_files": ["backend/app/services/template_render.py"] * 5_000},
        {"evidence_refs": ["E1"] * 5_000},
    ):
        validation = run(base01(**patch))
        assert validation.reason == DUPLICATE_ITEM


def test_long_lists_of_distinct_entries_are_still_grounding_checked():
    """No length shortcut: a list of thousands of distinct entries is checked in full,
    so its length is bounded by the pack (refs <= evidence items, files <= pack paths)."""
    files = ["backend/app/services/template_render.py"] + [
        f"src/gen/m{i:05d}.py" for i in range(5_000)
    ]
    assert run(base01(suspected_files=files)).reason == FILE_NOT_IN_PACK
    refs = ["E1"] + [f"E{i}" for i in range(100, 5_100)]
    assert run(base01(evidence_refs=refs)).reason == REF_NOT_IN_PACK


def test_every_distinct_pack_entry_at_once_is_accepted():
    """Rejecting duplicates does not cap a list below what the pack grounds."""
    validation = run(
        base01(
            evidence_refs=[e.ref for e in PACK01.evidence],
            suspected_files=sorted(pack_paths(PACK01)),
        )
    )
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    assert validation.output.suspected_files == sorted(pack_paths(PACK01))


# ------------------------------------------------------- N3: control characters
CONTROL_SAMPLES = [
    "\x00",
    "\x07",
    "\x08",
    "\x0b",
    "\x0c",
    "\x1b",
    "\x1f",
    "\x7f",
    "\x80",
    "\x85",
    "\x9b",
    "\x9f",
    "\u061c",
    "\u200e",
    "\u200f",
    "\u202a",
    "\u202b",
    "\u202c",
    "\u202d",
    "\u202e",
    "\u2066",
    "\u2067",
    "\u2068",
    "\u2069",
]


@pytest.mark.parametrize("char", CONTROL_SAMPLES, ids=lambda c: f"U+{ord(c):04X}")
@pytest.mark.parametrize("field", ["hypothesis", "next_check"])
def test_control_characters_in_text_are_provider_invalid(char, field):
    validation = run(base01(**{field: f"E1에서 실패{char}했다."}))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == CONTROL_CHAR


def test_every_c0_c1_and_bidi_control_is_rejected_and_tab_lf_cr_are_not():
    """Independent oracle over the whole C0/C1 range and the bidi controls."""
    bidi = {0x061C, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x206A)}
    for code in [*range(0x00, 0xA0), *bidi]:
        char = chr(code)
        validation = run(base01(next_check=f"확인{char}한다"))
        expect_ok = char in "\t\n\r" or (0x20 <= code < 0x7F)
        if expect_ok:
            assert validation.outcome is AnalysisOutcome.ACCEPTED, hex(code)
        else:
            assert unicodedata.category(char) in {"Cc", "Cf"}, hex(code)
            assert validation.reason == CONTROL_CHAR, hex(code)


def test_control_characters_in_grounded_list_entries_are_rejected():
    """A pack path may carry an escape sequence from a raw log; it is not accepted."""
    pack = _pack_with_text("at src/app/x.py\x1b[0m and src/app/\u202ey.py")
    assert {"src/app/x.py\x1b", "src/app/\u202ey.py"} <= pack_paths(pack)
    for path in ["src/app/x.py\x1b", "src/app/\u202ey.py"]:
        validation = run(base01(evidence_refs=["E1"], suspected_files=[path]), pack)
        assert validation.reason == CONTROL_CHAR, repr(path)


@pytest.mark.parametrize(
    "text",
    [
        "\u200b",
        "\u200c\u200d",
        "\u2060",
        "\ufeff",
        " \u200b\n\t\u3000\ufeff ",
        "\u00ad",
        "\u3164",
        "\ufe0f",
        "\U000e0041\U000e0042",
    ],
    ids=repr,
)
@pytest.mark.parametrize("field", ["hypothesis", "next_check"])
def test_invisible_only_text_is_blank(text, field):
    validation = run(base01(**{field: text}))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == BLANK_TEXT


def test_zero_width_inside_real_text_and_tab_newline_are_accepted():
    answer = base01(
        hypothesis="E3에서 break가 추가됐다.\n\t- {course}가 남는다(E1).\r\n끝.",
        next_check="E3의\u200bbreak를 제거한다.",
    )
    validation = run(answer)
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    assert validation.output.hypothesis == answer["hypothesis"]


# --------------------------------------------------------- N5: Unicode variants
def test_unicode_variants_of_a_pack_path_are_ungrounded():
    nfc = "docs/한글-가이드.md"
    nfd = unicodedata.normalize("NFD", nfc)
    assert nfc != nfd
    pack = _pack_with_text(f"see {nfc} for details")
    assert nfc in pack_paths(pack) and nfd not in pack_paths(pack)
    for variant in [
        nfd,
        nfc.replace("/", "\uff0f"),  # fullwidth solidus
        unicodedata.normalize("NFKD", nfc),
    ]:
        validation = run(base01(evidence_refs=["E1"], suspected_files=[variant]), pack)
        assert validation.reason == FILE_NOT_IN_PACK, repr(variant)
    pack_nfd = _pack_with_text(f"see {nfd} for details")
    validation = run(base01(evidence_refs=["E1"], suspected_files=[nfc]), pack_nfd)
    assert validation.reason == FILE_NOT_IN_PACK


# ------------------------------------------------------------------------ AC-036
CASES_BY_ID = {c["id"]: c for c in CORPUS["cases"]}


@pytest.mark.parametrize("field", ["hypothesis", "next_check"])
@pytest.mark.parametrize("case", CORPUS["cases"], ids=lambda c: c["id"])
def test_every_input_corpus_case_is_masked_in_the_output(case, field):
    """The same detectors as the input guardrail: every PRIV-001 corpus case placed in
    an answer text is masked before the output is returned (and so stored)."""
    validation = run(base01(**{field: case["text"]}), dets=CORPUS_DETECTORS)
    assert validation.outcome is AnalysisOutcome.ACCEPTED, case["id"]
    value = getattr(validation.output, field)
    for secret in case["secrets"]:
        assert secret not in value, case["id"]
    assert detect(value, CORPUS_DETECTORS) == []
    assert validation.masked and validation.mask_counts
    if case["kind"] != "MIXED":
        assert validation.mask_counts.get(case["kind"], 0) >= 1, case["id"]


@pytest.mark.parametrize("keep", CORPUS["keep"], ids=lambda k: k["id"])
def test_keep_texts_are_not_masked_or_flagged(keep):
    validation = run(base01(hypothesis=keep["text"]), dets=CORPUS_DETECTORS)
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    assert validation.output.hypothesis == keep["text"]
    assert not validation.masked


def test_secret_env_value_in_the_answer_is_masked():
    secret = "SYNTHoutput-secret-0001"
    dets = detectors({"QA_BEMYAGENT_API_KEY": secret})
    validation = run(base01(next_check=f"키 {secret} 로 재시도한다."), dets=dets)
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    assert secret not in validation.output.next_check
    assert validation.mask_counts == {"SECRET_ENV_VALUE": 1}
    # Without the configured value the same text is not a finding (exact-value detector).
    assert run(base01(next_check=f"키 {secret} 로 재시도한다.")).mask_counts == {}


@pytest.mark.parametrize(
    "path",
    ["-/c/Users/fixture-gb16/a.py", "./c/Users/fixture-gb16/a.py", "//c/Users/fixture-gb16/a.py"],
)
def test_gitbash_user_path_after_punctuation_is_masked_in_the_output(path):
    """FU-005: the PII re-scan uses the input detectors, so a model that quotes a diff
    removed line or a relative Git Bash path verbatim does not store the user name."""
    validation = run(base01(hypothesis=f"삭제 줄 {path} 참조(E1)", next_check=f"{path} 확인"))
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    for value in (validation.output.hypothesis, validation.output.next_check):
        assert "fixture-gb16" not in value
        assert "[MASKED:WINDOWS_USER_PATH]" in value
    assert validation.mask_counts == {"WINDOWS_USER_PATH": 2}


SWALLOW_TEXTS = [
    (
        "cd /c/Users/fixture-sw01 && export TOKEN=SYNTHswallow0001",
        ["fixture-sw01", "SYNTHswallow0001"],
    ),
    (
        "--prefix=/c/Users/fixture-sw02 --token=SYNTHswallow0002",
        ["fixture-sw02", "SYNTHswallow0002"],
    ),
    ("-/c/Users/fixture-sw03 token=SYNTHswallow0003", ["fixture-sw03", "SYNTHswallow0003"]),
    (
        "cd ./c/Users/fixture-sw04 && export TOKEN=SYNTHswallow0004",
        ["fixture-sw04", "SYNTHswallow0004"],
    ),
    ("C:\\Users\\fixture-sw05 D:\\Users\\fixture-sw06\\x", ["fixture-sw05", "fixture-sw06"]),
]


@pytest.mark.parametrize(
    "text, values",
    SWALLOW_TEXTS,
    ids=["space-export", "prefix-eq", "dash-token", "dot-export", "drive-drive"],
)
def test_value_after_a_user_name_is_not_stored_from_the_output(text, values):
    """FU-006 (S-1): the re-scan masks every detector's finding on the original answer
    text, so a name span that runs over "token" or "D:" no longer hides the value."""
    validation = run(base01(hypothesis=f"근거 {text} 참조(E1)", next_check=f"{text} 확인"))
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    for value in output_strings(validation):
        for secret in values:
            assert secret not in value, secret
    assert sum(validation.mask_counts.values()) == 4


@pytest.mark.parametrize(
    "path, expected",
    [
        ("C:\\Users\\Fixture J$\\Documents", "C:\\Users\\{W}\\Documents"),
        ("/c/Users/Fixture Q$/repo", "/c/Users/{W}/repo"),
        ("C:\\Users\\Fixture J:/x", "C:\\Users\\{W}:/x"),
    ],
)
def test_one_letter_last_name_word_before_a_drive_root_is_not_stored(path, expected):
    """FU-006 REVISE (SF-1): the name stops only before a user path root, so the last
    word of the name ("J", "Q") is masked with it, not stored next to the marker."""
    validation = run(base01(next_check=f"{path} 확인"))
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    w = "[MASKED:WINDOWS_USER_PATH]"
    assert validation.output.next_check == expected.format(W=w) + " 확인"
    assert validation.mask_counts == {"WINDOWS_USER_PATH": 1}


BARE_VALUE_TEXTS = {
    "dot-key-colon-quoted": ('password={A}.token: "{B}"', 'password={K} "{K}"'),
    "paren-key-single-quoted": ("API_KEY={A})token='{B}'", "API_KEY={K}'{K}'"),
    "pipe-key-quoted-with-space": (
        'user=bob|password={A}|token="{B} x"',
        'user=bob|password={K}"{K}"',
    ),
    "dot-key-equals-quoted": ('password={A}.token="{B}"', 'password={K}"{K}"'),
    "dash-key-colon-quoted": ('password={A}-token: "{B}"', 'password={K} "{K}"'),
}


@pytest.mark.parametrize("label", sorted(BARE_VALUE_TEXTS))
def test_value_after_a_bare_secret_value_is_not_stored_from_the_output(label):
    """FU-009 (BL-009): the one-pass re-scan masks the value of a secret key that a bare
    value runs into, so neither value is stored and the answer is not rejected."""
    a, b, k = "SYNTHfu9outA1", "SYNTHfu9outB1", "[MASKED:SECRET_KV]"
    text, expected = (t.format(A=a, B=b, K=k) for t in BARE_VALUE_TEXTS[label])
    validation = run(base01(hypothesis=f"근거 {text} 참조(E1)", next_check=f"{text} 확인"))
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    for value in output_strings(validation):
        assert a not in value and b not in value
    assert validation.output.next_check == f"{expected} 확인"
    assert validation.mask_counts == {"SECRET_KV": 4}


def test_quoted_next_value_holding_a_pair_is_not_stored_from_the_output():
    """FU-009 REVISE (REV-017 SF-1, mutation R01): the next key's quoted value holds a
    pair of its own; the one-pass re-scan masks the whole quoted value, so no value is
    stored and the answer is not rejected."""
    a, b, c = "SYNTHfu9outA2", "SYNTHfu9outB2", "SYNTHfu9outC2"
    text = f'password={a}|token": "{b} access_key: {c}"'
    validation = run(base01(hypothesis=f"근거 {text} 참조(E1)", next_check=f"{text} 확인"))
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    for value in output_strings(validation):
        assert a not in value and b not in value and c not in value
    k = "[MASKED:SECRET_KV]"
    assert validation.output.next_check == f'password={k}": "{k}" 확인'
    assert validation.mask_counts == {"SECRET_KV": 4}


_FU10_GH = "ghp_" + "SYNTHfu10out" * 3
_FU10_PAT = "github_pat_" + "SYNTHfu10outPAT" * 4
_FU10_JWT = "eyJ" + "SYNTHfu10outH." + "SYNTHfu10outB." + "SYNTHfu10outS"
_FU10_SK = "sk-" + "SYNTHfu10outSK" * 2
TOKEN_BOUNDARY_TEXTS = {
    "dash": (f"x-{_FU10_GH}", "x-[MASKED:GITHUB_TOKEN]", "GITHUB_TOKEN"),
    "option-dash": (f"run -{_FU10_GH} 재실행", "run -[MASKED:GITHUB_TOKEN] 재실행", "GITHUB_TOKEN"),
    "underscore": (f"x_{_FU10_GH}", "x_[MASKED:GITHUB_TOKEN]", "GITHUB_TOKEN"),
    "double-dash-pat": (f"--{_FU10_PAT}", "--[MASKED:GITHUB_TOKEN]", "GITHUB_TOKEN"),
    "equals-dash-pat": (f"ARGS=-{_FU10_PAT}", "ARGS=-[MASKED:GITHUB_TOKEN]", "GITHUB_TOKEN"),
    "jwt-dash": (f"cookie x-{_FU10_JWT}", "cookie x-[MASKED:JWT]", "JWT"),
    "jwt-underscore": (f"id_{_FU10_JWT}", "id_[MASKED:JWT]", "JWT"),
    "api-dash": (f"llm x-{_FU10_SK}", "llm x-[MASKED:API_TOKEN]", "API_TOKEN"),
    "api-underscore": (f"cfg_{_FU10_SK}", "cfg_[MASKED:API_TOKEN]", "API_TOKEN"),
}


@pytest.mark.parametrize("label", sorted(TOKEN_BOUNDARY_TEXTS))
def test_token_after_a_dash_or_underscore_is_not_stored_from_the_output(label):
    """FU-010 (BL-011): the one-pass re-scan masks a token right after '-' or '_', so the
    token is not stored and the answer is not rejected."""
    text, expected, kind = TOKEN_BOUNDARY_TEXTS[label]
    validation = run(base01(hypothesis=f"근거 {text} 참조(E1)", next_check=f"{text} 확인"))
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    for value in output_strings(validation):
        for t in (_FU10_GH, _FU10_PAT, _FU10_JWT, _FU10_SK):
            assert t not in value and t[4:20] not in value
    assert validation.output.next_check == f"{expected} 확인"
    assert validation.mask_counts == {kind: 2}


def test_marker_label_inside_a_bare_value_is_no_next_key():
    """FU-009: the stop before a following key does not read a marker label as that key.
    After one pass "password=[MASKED:SECRET_KV] :c$\\Users\\[MASKED:...]" holds no
    unmasked value, so the answer is accepted, not rejected as a residual."""
    text = "password=SYNTHfu9lbA1 :c$\\Users\\fixture-lb1/proj/a.py"
    validation = run(base01(next_check=f"{text} 확인"))
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    assert validation.output.next_check == (
        "password=[MASKED:SECRET_KV] :c$\\Users\\[MASKED:WINDOWS_USER_PATH]/proj/a.py 확인"
    )
    assert validation.mask_counts == {"SECRET_KV": 1, "WINDOWS_USER_PATH": 1}


def test_email_after_a_url_with_userinfo_is_accepted_and_masked():
    """FU-006 REVISE (N1): the userinfo exclusion is only for the '@' that ends it, so
    the one-pass re-scan masks the later email and does not reject the answer."""
    text = "postgresql://u1:fixture-pw-n1@db.internal.example/app owner fixture.n1@corp.example"
    validation = run(base01(next_check=f"{text} 확인"))
    assert validation.outcome is AnalysisOutcome.ACCEPTED
    assert "fixture.n1" not in validation.output.next_check
    assert "fixture-pw-n1" not in validation.output.next_check
    assert validation.mask_counts == {"URL_CREDENTIALS": 1, "EMAIL": 1}


def test_marker_label_read_as_a_key_rejects_the_answer():
    """FU-006: the re-scan masks in one pass. When its markers create a finding (the
    label "SECRET_KV" read as a key before " :: x"), the answer is rejected and retried,
    not masked again (the input Sanitizer repeats passes instead)."""
    text = "-/c/Users/fixture-sw03 token=SYNTHswallow0003 :: x"
    validation = run(base01(next_check=f"{text} 확인"))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == OUTPUT_PII_RESIDUAL
    assert validation.output is None


@pytest.mark.parametrize(
    "text",
    [
        f"run -{_FU10_GH}: /c/Users/fixture-lc1/a.py",
        f"x_{_FU10_GH}=C:\\Users\\fixture-lc2",
        f"llm x-{_FU10_SK} = value-lc3",
        # The marker also starts a Git Bash user path that a digit blocked before
        # ("...5/c/Users/<name>"; DEC-031 4: a marker makes text detectable).
        f"run -{_FU10_GH}5/c/Users/fixture-lc4/a.py",
    ],
    ids=["github-colon", "github-equals", "api-spaced-equals", "github-then-user-path"],
)
def test_token_after_a_dash_before_a_separator_rejects_the_answer(text):
    """FU-010 (Main decision, fail closed): the token is now found, and its label
    ("GITHUB_TOKEN", "API_TOKEN") before ':' or '=' is read as a SECRET_KV key by the
    one-pass re-scan (the DEC-031 label chain, as for a token after a space), or the
    marker starts a user path. The answer is rejected and retried instead of being stored
    with the token, as before FU-010."""
    validation = run(base01(next_check=f"{text} 확인"))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == OUTPUT_PII_RESIDUAL
    assert validation.output is None


def test_mask_counts_sum_over_all_fields():
    validation = run(
        base01(hypothesis="a.user@corp.example 실패(E1)", next_check="010-0000-0000 확인")
    )
    assert validation.mask_counts == {"EMAIL": 1, "PHONE": 1}


def test_masking_that_breaks_the_length_limit_is_not_accepted():
    hypothesis = "가" * 588 + " q@c.example"
    assert len(hypothesis) == 600
    validation = run(base01(hypothesis=hypothesis))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == OUTPUT_PII_UNMASKABLE


def test_residual_after_masking_is_not_accepted():
    """If masking leaves (or creates) a finding, the output is not returned."""
    tail = Detector(DetectorKind.SECRET_KV, re.compile(r"\]tail"))
    value = Detector(DetectorKind.EMAIL, re.compile(r"SECRETX"))
    validation = run(base01(next_check="SECRETXtail"), dets=(tail, value))
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == OUTPUT_PII_RESIDUAL


def test_empty_detector_set_is_refused():
    with pytest.raises(ValueError, match="input guardrail detectors"):
        validate_output(json.dumps(base01()), PACK01, detectors=())


def test_validation_invariants():
    out = run(base01()).output
    with pytest.raises(ValueError):
        Validation(AnalysisOutcome.PROVIDER_INVALID, reason="X", mask_counts={"EMAIL": 1})
    with pytest.raises(ValueError):
        Validation(AnalysisOutcome.REJECTED_UNGROUNDED, out)
    with pytest.raises(ValueError):
        Validation(AnalysisOutcome.BLOCKED_BY_GUARDRAIL)
    assert Validation(AnalysisOutcome.ACCEPTED, out, mask_counts={"EMAIL": 1}).masked
