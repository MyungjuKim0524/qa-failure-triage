"""Safe display of untrusted strings (``report.text``): code span fence, hidden characters."""

from __future__ import annotations

import random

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
