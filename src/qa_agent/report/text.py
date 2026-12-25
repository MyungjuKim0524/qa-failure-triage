"""Safe display of untrusted strings in Markdown (pure, stdlib only).

Every string that does not come from this code base (test names, ``source``, hypothesis,
``suspected_files``, reason codes, policy ids) goes through :func:`code`. The result is one
inline code span on one line, so nothing inside it is interpreted: no emphasis, link,
autolink, image, HTML, entity or fence (CommonMark code spans take their content
literally). The text is made safe before it is wrapped:

- line breaks (LF, CR, tab, VT, FF) become one space, so the value cannot start a line;
- U+2028 and U+2029, other control characters, bidirectional controls, zero-width and other
  invisible or default-ignorable characters, non-ASCII spaces, unassigned code points and
  lone surrogates are shown as ``{U+XXXX}`` instead of being passed through (DEC-026);
- the fence is one backtick longer than the longest backtick run inside the text, with
  padding when the text starts or ends with a backtick or a space.

The span is cut at 600 *shown* characters (a hidden character counts as its ``{U+XXXX}``
form), so one value cannot make a line more than about 600 characters long.

A span is never used inside a table cell, and untrusted text never appears in a heading or
at the start of a line, so the surrounding Markdown stays the report's own.
"""

from __future__ import annotations

import re
import unicodedata

# Characters that are Default_Ignorable_Code_Point but not in the categories listed below.
_INVISIBLE = frozenset(
    {0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x3164, 0xFFA0}
    | set(range(0x180B, 0x1810))
    | set(range(0xFE00, 0xFE10))
    | set(range(0xE0100, 0xE01F0))
)
_HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"})
_LINE_BREAKS = "\n\r\t\v\f"
_BACKTICKS = re.compile(r"`+")

DEFAULT_LIMIT = 600
EMPTY = "(빈 값)"
BLANK = "(공백만)"


def _piece(ch: str) -> str:
    """How one character is shown: itself, a space for a line break, or ``{U+XXXX}``."""
    if ch in _LINE_BREAKS:
        return " "
    o = ord(ch)
    if (
        o in _INVISIBLE
        or unicodedata.category(ch) in _HIDDEN_CATEGORIES
        or (ch != " " and unicodedata.category(ch) == "Zs")
    ):
        return f"{{U+{o:04X}}}"
    return ch


def _shown_prefix(text: str, limit: int | None) -> tuple[str, int]:
    """The one-line form of the longest prefix of ``text`` whose *shown* length (after
    ``{U+XXXX}`` expansion) is at most ``limit``, and how many input characters it used.
    A ``{U+XXXX}`` is never split. ``limit=None`` means no limit."""
    out: list[str] = []
    size = 0
    used = 0
    for i, ch in enumerate(text):
        if ch == "\r" and text[i + 1 : i + 2] == "\n":  # CRLF is one line break
            used += 1
            continue
        piece = _piece(ch)
        if limit is not None and size + len(piece) > limit:
            break
        out.append(piece)
        size += len(piece)
        used += 1
    return "".join(out), used


def visible(text: str) -> str:
    """One-line form of ``text`` with hidden characters shown as ``{U+XXXX}``."""
    return _shown_prefix(text, None)[0]


def code(value: object, *, limit: int = DEFAULT_LIMIT) -> str:
    """``value`` as one inline code span (see module doc). The span shows at most ``limit``
    characters, counted after hidden characters are expanded to ``{U+XXXX}``; the number of
    input characters left out is stated after the span."""
    text = value if isinstance(value, str) else str(value)
    shown, used = _shown_prefix(text, limit)
    cut = len(text) - used
    if not shown:
        return EMPTY
    if not shown.strip(" "):
        return BLANK
    runs = [len(m.group()) for m in _BACKTICKS.finditer(shown)]
    fence = "`" * (max(runs, default=0) + 1)
    pad = " " if shown.startswith(("`", " ")) or shown.endswith(("`", " ")) else ""
    span = f"{fence}{pad}{shown}{pad}{fence}"
    return f"{span} (+{cut}자 생략)" if cut else span
