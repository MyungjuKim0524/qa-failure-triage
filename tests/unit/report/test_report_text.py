"""Safe display of untrusted strings (``report.text``): code span fence, hidden characters."""

from __future__ import annotations

import random
import re

import pytest
from md_oracle import HOSTILE, PLACEHOLDER, hidden_chars, split_spans

from qa_agent.report.text import BLANK, EMPTY, code, visible


@pytest.mark.parametrize("text", HOSTILE)
def test_hostile_text_is_one_inert_span(text: str) -> None:
    out = code(text)
    outside, found = split_spans(out)
    assert outside == PLACEHOLDER  # nothing but one code span
    assert len(found) == 1
    assert "\n" not in out and "\r" not in out
    assert hidden_chars(out) == []
    assert found[0] == visible(text)


def test_lone_surrogate_is_shown_not_passed() -> None:
    # pydantic models cannot hold one, but the display code must not fail on one either
    assert visible("a\ud800b") == "a{U+D800}b"
    assert hidden_chars(code("a\ud800b")) == []


def test_fence_is_longer_than_any_backtick_run_inside() -> None:
    out = code("a ``` b `` c ````` d")
    assert out.startswith("`" * 6) and out.endswith("`" * 6)


@pytest.mark.parametrize("text", ["`start", "end`", " lead", "trail ", "` both `", " x "])
def test_edges_survive_the_commonmark_trim(text: str) -> None:
    assert split_spans(code(text))[1] == [visible(text)]


def test_line_breaks_become_one_space() -> None:
    assert visible("a\nb\r\nc\rd\te") == "a b c d e"


def test_invisible_and_line_separators_are_shown_not_passed() -> None:
    shown = visible("a\u2028b\u2029c\u202ed\u200be\ufeff\x00\x7f\x85\u00a0")
    assert shown == "a{U+2028}b{U+2029}c{U+202E}d{U+200B}e{U+FEFF}{U+0000}{U+007F}{U+0085}{U+00A0}"


def test_ordinary_text_is_unchanged() -> None:
    text = "tests/test_a.py::TestX::test_한글 (매개변수=1) é ü ß 日本語"
    assert visible(text) == text


def test_empty_and_blank_are_stated() -> None:
    assert code("") == EMPTY
    assert code("   ") == BLANK
    assert code("\n\t") == BLANK


def test_cut_is_stated_outside_the_span() -> None:
    out = code("x" * 700, limit=600)
    assert out.endswith(" (+100자 생략)")
    assert split_spans(out)[1] == ["x" * 600]


def test_non_string_is_shown_through_the_same_path() -> None:
    assert split_spans(code(12345))[1] == ["12345"]
    assert code(None) == "`None`"


def test_fuzz_never_leaves_the_span() -> None:
    rng = random.Random(20261226)
    alphabet = list("`*_[]()<>#-+!|~&;:/\\ \n\r\t\"'") + [
        "\u2028",
        "\u2029",
        "\u202e",
        "\u200b",
        "\x00",
        "\x85",
        "\u3000",
        "http://x",
        "```",
        "&amp;",
        "한",
        "a",
    ]
    for _ in range(3000):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40)))
        out = code(text)
        assert "\n" not in out
        assert hidden_chars(out) == []
        if out in (EMPTY, BLANK):
            continue
        outside, found = split_spans(out)
        assert outside == PLACEHOLDER and len(found) == 1, repr(text)


# ---------------------------------------------- REVISE 1 (REV-019 N-4): cut on shown length
_TOKEN = re.compile(r"\{U\+[0-9A-F]{4,6}\}")


def test_cut_counts_shown_characters_after_hidden_ones_are_expanded() -> None:
    out = code("\u200b" * 700)
    (inner,) = split_spans(out)[1]
    assert len(inner) <= 600
    assert inner == "{U+200B}" * 75  # whole tokens only: 75 * 8 = 600
    assert out.endswith(" (+625자 생략)")  # 700 characters in, 75 shown


def test_a_hidden_character_token_is_never_split_by_the_cut() -> None:
    text = "ab" + "\U000e0100" * 100  # {U+E0100} is 9 characters
    inner = split_spans(code(text, limit=20))[1][0]
    assert inner == "ab{U+E0100}{U+E0100}"  # 2 + 9 + 9 = 20; a third token would not fit
    assert _TOKEN.sub("", inner.replace("ab", "")) == ""


@pytest.mark.parametrize(
    "char", ["\u200b", "\u2028", "\u0085", "\u202e", "\ud800", "\U000e0100", "\u3000", "a"]
)
def test_span_is_bounded_and_is_exactly_the_longest_prefix_that_fits(char: str) -> None:
    text = char * 3000
    out = code(text)
    outside, found = split_spans(out)
    assert len(found) == 1 and len(found[0]) <= 600
    assert outside.startswith(PLACEHOLDER)
    used = 3000 - int(re.search(r"\(\+([0-9]+)자 생략\)$", out).group(1))  # type: ignore[union-attr]
    assert found[0] == visible(text[:used])
    assert len(visible(text[: used + 1])) > 600  # one more input character would not fit


def test_crlf_is_one_break_and_counts_once() -> None:
    assert visible("a\r\nb") == "a b"
    out = code("x" * 598 + "\r\n" + "y" * 10, limit=600)
    assert split_spans(out)[1] == ["x" * 598 + " y"]
    assert out.endswith(" (+9자 생략)")  # "\r\n" used 2 input characters, "y" used 1
