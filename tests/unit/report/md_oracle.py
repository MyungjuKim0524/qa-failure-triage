"""A small CommonMark inline-code oracle for the report tests (independent of the code under
test): it finds code spans the way CommonMark defines them and returns what is left outside.

Used to show that untrusted text only ever sits inside code spans: the text outside the spans
of a hostile report equals the text outside the spans of a benign report of the same shape.
"""

from __future__ import annotations

import re
import unicodedata

PLACEHOLDER = "\u27e8span\u27e9"
_RUN = re.compile(r"`+")


def split_spans(line: str) -> tuple[str, list[str]]:
    """``line`` with each code span replaced by PLACEHOLDER, and the decoded span contents.

    CommonMark: a backtick run opens a span that ends at the next run of the same length; the
    content has one leading and one trailing space removed when both exist and it is not all
    spaces. An unmatched run is literal text.
    """
    out: list[str] = []
    spans: list[str] = []
    pos = 0
    while pos < len(line):
        m = _RUN.search(line, pos)
        if m is None:
            out.append(line[pos:])
            break
        out.append(line[pos : m.start()])
        n = len(m.group())
        close = None
        for c in _RUN.finditer(line, m.end()):
            if len(c.group()) == n:
                close = c
                break
        if close is None:
            out.append(m.group())
            pos = m.end()
            continue
        body = line[m.end() : close.start()]
        if len(body) >= 2 and body[0] == " " and body[-1] == " " and body.strip(" "):
            body = body[1:-1]
        out.append(PLACEHOLDER)
        spans.append(body)
        pos = close.end()
    return "".join(out), spans


def skeleton(markdown: str) -> list[str]:
    """Every line of the report with its code spans replaced by the placeholder."""
    return [split_spans(line)[0] for line in markdown.split("\n")]


def spans(markdown: str) -> list[str]:
    return [s for line in markdown.split("\n") for s in split_spans(line)[1]]


HIDDEN = frozenset({"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"})


def hidden_chars(markdown: str) -> list[str]:
    """Characters in the text that are invisible or line-like (the newline is the one
    allowed separator)."""
    return [
        f"U+{ord(ch):04X}"
        for ch in markdown
        if ch != "\n"
        and (unicodedata.category(ch) in HIDDEN or (unicodedata.category(ch) == "Zs" and ch != " "))
    ]


# Strings that try to break out of their place in a Markdown report (all shorter than the
# display limit, none empty or blank).
HOSTILE = [
    "**bold** _it_ ~~x~~ # heading\n- item\n> quote\n1. one",
    "[click](http://evil.example/x) ![img](http://evil.example/a.png) <http://evil.example>",
    "https://evil.example/path www.evil.example user@evil.example",
    "<script>alert(1)</script> <img src=x onerror=alert(1)> &lt;b&gt; &#60; &amp;",
    "```\nnot a fence\n```\n~~~\n~~~",
    "` `` ``` ```` ````` `",
    "line1\u2028# injected heading\u2029- injected item",
    "rtl \u202e gnp.exe \u2066 iso \u2069 \u200f mark",
    "zero\u200bwidth\u200d joiner\ufeff bom \u00ad soft \u2060 word",
    "nul\x00 bell\x07 esc\x1b[31m del\x7f nel\x85 c1\x9b",
    "nb\u00a0sp ideographic\u3000space thin\u2009 em\u2003",
    "tag\U000e0041\U000e007f vs\ufe0f vs2\U000e0100 fill\u3164\uffa0\u115f cgj\u034f",
    "private \ue000 and unassigned \u0378",
    "| a | b |\n|---|---|\n| 1 | 2 |",
    "\\` \\* \\[ backslash \\\\",
]
