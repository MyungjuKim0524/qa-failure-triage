"""PRIV-001 detectors for the input guardrail (pure, no I/O).

Each detector finds one kind of sensitive value and names the *sensitive span*
(the part that gets masked). A :class:`Finding` carries only the kind and the
span, never the matched value, so findings are safe to log or count.

Masked values become ``[MASKED:<KIND>]`` (the marker the triage prompt keeps
verbatim). A match whose sensitive span lies entirely inside an existing marker
is not a finding; that is how the residual check (AC-035) avoids re-flagging
already-masked text while still catching anything left over.

Boundaries use explicit ASCII classes instead of ``\\b`` or ``\\w``: Korean
text is "word" characters in Python's Unicode mode, so ``토큰ghp_...`` would
otherwise slip past a ``\\b`` boundary.
"""

from __future__ import annotations

import json
import re
from bisect import bisect_right
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import quote, quote_plus


class DetectorKind(StrEnum):
    """Detector kinds. Values are also the marker labels."""

    SECRET_ENV_VALUE = "SECRET_ENV_VALUE"
    JWT = "JWT"
    GITHUB_TOKEN = "GITHUB_TOKEN"
    API_TOKEN = "API_TOKEN"
    AUTH_HEADER = "AUTH_HEADER"
    BEARER = "BEARER"
    URL_CREDENTIALS = "URL_CREDENTIALS"
    EMAIL = "EMAIL"
    WINDOWS_USER_PATH = "WINDOWS_USER_PATH"
    RRN = "RRN"
    PHONE = "PHONE"
    SECRET_KV = "SECRET_KV"
    PRIVATE_KEY = "PRIVATE_KEY"


MARKER_RE = re.compile(r"\[MASKED:[A-Z_]+\]")

# Configured secret values shorter than this cannot be masked without destroying
# ordinary text, so loading them is refused (fail closed) instead of skipped.
SECRET_MIN_LENGTH = 8

# Email domains that are never real recipients (PRD PRIV-001): example.com/.net/.org
# (and their subdomains) and the reserved TLDs .invalid, .test, .localhost.
_RESERVED_EMAIL_DOMAIN = re.compile(r"(?:^|\.)(?:example\.(?:com|net|org)|invalid|test|localhost)$")


def marker(kind: DetectorKind | str) -> str:
    return f"[MASKED:{DetectorKind(kind).value}]"


def marker_spans(text: str) -> list[tuple[int, int]]:
    return [m.span() for m in MARKER_RE.finditer(text)]


_MAX_POS = 1 << 62


def _covered(start: int, end: int, spans: Sequence[tuple[int, int]]) -> bool:
    """True if [start, end) lies inside one marker. ``spans`` are sorted and disjoint,
    so only the last marker starting at or before ``start`` can contain it."""
    i = bisect_right(spans, (start, _MAX_POS)) - 1
    return i >= 0 and spans[i][0] <= start and end <= spans[i][1]


@dataclass(frozen=True, slots=True)
class Finding:
    """One detected sensitive span. Holds no value by design."""

    kind: DetectorKind
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Detector:
    kind: DetectorKind
    pattern: re.Pattern[str]
    # Sensitive group; with alternatives, the first group that took part in the match.
    group: int | tuple[int, ...] = 0
    accept: Callable[[re.Match[str]], bool] | None = None
    # A second pattern of the same rule, with the same groups (SECRET_KV FU-009, JWT
    # FU-010). Only its findings that no finding of ``pattern`` contains are added, so
    # within one pass it never masks less (later passes see different text, so this is
    # not kept across passes). A finding that contains or only overlaps findings of
    # ``pattern`` is kept with them: one marker after merging, but as many residual
    # findings as overlap (two or more).
    extra: re.Pattern[str] | None = None
    # Span finder for a rule one regex match cannot express (PEM blocks, FU-018). It returns
    # sorted, disjoint ``(start, end)`` spans and replaces ``pattern`` scanning.
    spans: Callable[[str], list[tuple[int, int]]] | None = None

    def _span(self, m: re.Match[str]) -> tuple[int, int]:
        if isinstance(self.group, int):
            return m.span(self.group)
        for g in self.group:
            if m.group(g) is not None:
                return m.span(g)
        return (0, 0)

    def _scan(
        self, pattern: re.Pattern[str], text: str, markers: Sequence[tuple[int, int]]
    ) -> list[Finding]:
        found: list[Finding] = []
        for m in pattern.finditer(text):
            if self.accept is not None and not self.accept(m):
                continue
            start, end = self._span(m)
            if start == end or _covered(start, end, markers):
                continue
            found.append(Finding(self.kind, start, end))
        return found

    def find(self, text: str) -> list[Finding]:
        markers = marker_spans(text)
        if self.spans is not None:
            return [
                Finding(self.kind, start, end)
                for start, end in self.spans(text)
                if start < end and not _covered(start, end, markers)
            ]
        found = self._scan(self.pattern, text, markers)
        if self.extra is None:
            return found
        own = [(f.start, f.end) for f in found]  # sorted and disjoint (one finditer)
        more = [
            f for f in self._scan(self.extra, text, markers) if not _covered(f.start, f.end, own)
        ]
        return sorted(found + more, key=lambda f: (f.start, f.end)) if more else found


# ------------------------------------------------------------------ patterns
_NOT_ALNUM = r"(?<![A-Za-z0-9])"
_NOT_TOKEN_CHAR = r"(?<![A-Za-z0-9_-])"

# Token start (FU-010, BL-011): a token prefix ("eyJ", "ghp_", "github_pat_", "sk-",
# "AKIA", ...) starts a token unless an ASCII letter or digit is right before it. '-' and
# '_' do not block it: "x-ghp_...", "run -ghp_...", "x_ghp_..." and "id_eyJ..." are
# tokens in practice (options, joined names, diff lines). The earlier start boundary
# blocked every token character (_NOT_TOKEN_CHAR), so those tokens were sent as they
# are (ambiguous -> mask more, DEC-021). A letter or digit right before the prefix still
# blocks it ("xghp_...", "9eyJ..."): the prefix is then part of a word or encoded string.
# Each detector keeps its body; what the new start needs per detector is noted below.
_TOKEN_START = _NOT_ALNUM

# A JWT body holds '.', which ends a token run, so a start that the old boundary did not
# allow can take text from a later match it allowed ("x-eyJa1.eyJb2.eyJc3.d4": a start
# at the first "eyJ" ends before "d4", which the match at "eyJb2" masked). So _JWT keeps
# the old boundary and _JWT_AFTER_DASH is its extra pattern (Detector.extra): within one
# pass every old finding stays and the new start only adds. The first segment holds '-'
# and '_' and needs a '.' after it, so a start at every "-eyJ" of a token run would rescan
# the run to its end (quadratic on "-eyJ" * n). The extra pattern starts only at a token
# run start and skips atomically to the run's first "eyJ" that no letter or digit
# precedes. A later "eyJ" in that run is never needed: its first segment ends at the
# same '.' and is shorter, so it matches only when the first one does, inside that
# match. Each run is scanned a constant number of times (linear).
_JWT_BODY = r"(eyJ[A-Za-z0-9_-]{2,}\.[A-Za-z0-9_-]{2,}\.[A-Za-z0-9_-]*)"
_JWT = re.compile(_NOT_TOKEN_CHAR + _JWT_BODY)
_JWT_AFTER_DASH = re.compile(
    _NOT_TOKEN_CHAR + r"(?>[A-Za-z0-9_-]*?" + _TOKEN_START + r"(?=eyJ))" + _JWT_BODY
)

# The GitHub and API token bodies hold only token characters ([A-Za-z0-9_-]), so a
# match never runs over a position that the old boundary allowed (such a position
# follows a character that is no token character); the old matches are all found and the
# new start only adds. A start either fails within the body's minimum length or
# matches to the end of its body run, which the scan then skips (linear).
_GITHUB_TOKEN = re.compile(
    _TOKEN_START + r"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})"
)

_API_TOKEN = re.compile(
    _TOKEN_START
    + r"(?:sk-[A-Za-z0-9_-]{20,}"  # OpenAI / Anthropic style
    + r"|(?:AKIA|ASIA)[0-9A-Z]{16}"  # AWS access key id
    + r"|AIza[0-9A-Za-z_-]{35}"  # Google API key
    + r"|xox[abposr]-[A-Za-z0-9-]{10,}"  # Slack
    + r"|glpat-[A-Za-z0-9_-]{20,})"  # GitLab
)

# Any key whose name contains "authorization" (Authorization, Proxy-Authorization,
# HTTP_AUTHORIZATION, X-Authorization, headers[Authorization], headers["Authorization"],
# {'Authorization': ...}): the whole value up to the end of the line, whatever the
# scheme (Bearer, Basic, token, Digest with quoted parameters). Ambiguity rule: mask
# more, so the value is never cut at a quote or comma. Like _SECRET_KV, the key is one
# whole token that starts at a token boundary and is matched possessively (linear time);
# a lookahead confined to that token requires the keyword in it.
# A quoted key may also be followed by ',' (header pairs written as tuples or lists:
# [(b'authorization', b'token X')], ("Authorization", "token X")); then the value may
# start on the next line (pretty-printed pairs).
_AUTH_KEY_CHARS = r"[A-Za-z0-9_.\[\"'-]"
_AUTH_KEY = (
    rf"(?<!{_AUTH_KEY_CHARS})(?={_AUTH_KEY_CHARS}*?(?i:authorization)){_AUTH_KEY_CHARS}++"
    r"[\]\"'\\]*+"
)
_AUTH_SEPARATOR = r"(?:[ \t]*+[:=][ \t]*+|(?<=[\"'])[ \t]*+,\s*+)"
_AUTH_HEADER = re.compile(_AUTH_KEY + _AUTH_SEPARATOR + r"([^\r\n]++)")

# "Bearer <token>" / "Basic <b64>" anywhere, including URL-encoded "Bearer%20<token>".
_BEARER = re.compile(_NOT_ALNUM + r"(?i:bearer|basic)(?:\s+|%20|\+)([A-Za-z0-9._~+/%-]{8,}=*)")

# scheme://user:password@host  (user may be empty, e.g. redis://:pw@host).
# The password is greedy up to the last '@' before the path so '@' inside it is covered.
# The scheme starts only at a scheme-token boundary and is possessive; otherwise
# every letter after a '.' is a new start that rescans to the end (quadratic).
# "://" may also appear JSON-escaped (":\/\/"), possibly more than once.
_URL_CREDENTIALS = re.compile(
    r"(?<![A-Za-z0-9+.-])[A-Za-z][A-Za-z0-9+.-]*+:(?:\\*+/){2}([^\s:/@\[\]\\]*:[^\s/]+)@"
)

_EMAIL = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+(?:@|%40)"
    r"((?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63})"
)

# C:\Users\<name>, C:/Users/<name>, JSON-escaped C:\\Users\\<name>, c$\Users (UNC),
# /mnt/c/Users/<name> (WSL), /c/Users/<name> (Git Bash). The name may contain spaces:
# it runs to the next path separator, quote, other delimiter, line end or text end
# (at most 64 characters). When no delimiter is found within that range the end of the
# name is unknown, so the first three words are masked (ambiguous -> mask more; names
# have at most three parts in practice).
# Neither form of the name runs into a following user path root (" D:\Users\",
# " d$\Users\", ".D:/users/"): a letter, ':' or '$', a separator, "Users" in any case and
# a separator, at the same boundary, with the same letter class and with the same
# separators ('\' one or more times, or '/') as this detector's drive start (no ASCII
# letter or digit before it; the letter is matched case-insensitively like the start,
# which also takes the non-ASCII letters that fold to a-z such as U+212A, FU-009). Taking the
# letter would hide the next user path from this detector ("C:\Users\<a> D:\Users\<b>",
# "C:\Users\<a>...D:\Users\<b>"; FU-006). That is the only purpose of the stop, so any
# other drive root ("<a> J$\Documents", "<a> J:/x", "<a> D:\tmp") stays part of the name
# (ambiguous -> mask more, DEC-021): stopping there left a one-letter last name word
# outside the marker (FU-006 REVISE, SF-1). Spaces before the root stay outside the
# name. The lazy form looks ahead for the root. In the three-word form no word starts at
# a root and no word holds a space (_NAME_WORD), so the words also stop before it.
# The Git Bash form starts after any character but a letter or digit, like the drive
# form: '-' (diff removed line "-/c/Users/..."), '.' ("./c/Users", "../c/Users") and '/'
# (Docker "-v //c/Users/...", "file:///c/Users/...") begin a user path in practice.
# '_' is included so the boundary matches the drive form (FU-005; ambiguous -> mask
# more, DEC-021). A letter or digit before it means a deeper path segment
# ("/srv/app/c/Users", "a/c/users") and is left alone.
_NAME_STOP = r"[\\/\r\n\t\"'<>|:*?\[\];,=]"
_USER_ROOT = r"(?<![A-Za-z0-9])(?i:[a-z])[:$](?:\\+|/)(?i:users)(?:\\+|/)"
_USER_ROOT_AHEAD = r"[ ]*+" + _USER_ROOT
_NAME_WORD = r"(?:(?!" + _USER_ROOT + r")[^\\/\s\"'<>|:*?\[\];,=])++"
_WINDOWS_USER_PATH = re.compile(
    r"(?i:(?<![A-Za-z0-9])[a-z][:$]|/mnt/[a-z]|(?<![A-Za-z0-9])/[a-z])"
    r"(?:\\+|/)(?i:users)(?:\\+|/)"
    rf"([^\\/\r\n\t\"'<>|:*?\[\];,=]{{1,64}}?(?={_NAME_STOP}|$|{_USER_ROOT_AHEAD})"
    rf"|{_NAME_WORD}(?:[ ]++{_NAME_WORD}){{0,2}})"
)

# Korean resident registration number format: YYMMDD-GNNNNNN (hyphen optional).
_RRN = re.compile(
    r"(?<![0-9])[0-9]{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12][0-9]|3[01])"
    r"[ ]?[-]?[ ]?[1-8][0-9]{6}(?![0-9])"
)

# A national number does not start right after an ASCII letter or digit, '+', or a
# '.' that follows a digit (decimal fraction), so hex hashes such as
# "deadbeef0212345678ab" are left alone. Exceptions: the letters are a phone-like
# prefix ("tel010-...", "FAX0200000000"), or a '.' follows a letter ("Tel.010-...",
# "No.0200000000"; ambiguous abbreviation -> mask). Non-ASCII text before the number
# ("번호0200000000") is fine.
_PHONE_START = (
    r"(?:(?<![A-Za-z0-9+])(?<![0-9]\.)|(?<=[Tt][Ee][Ll])|(?<=[Pp][Hh][Oo][Nn][Ee])"
    r"|(?<=[Mm][Oo][Bb][Ii][Ll][Ee])|(?<=[Cc][Ee][Ll][Ll])|(?<=[Ff][Aa][Xx])|(?<=[Hh][Pp]))"
)
_PHONE = re.compile(
    _PHONE_START + r"01[016789][-. ]?[0-9]{3,4}[-. ]?[0-9]{4}(?![0-9])"  # KR mobile
    r"|" + _PHONE_START + r"0(?:2|[3-6][1-5]|70|50[0-9]?)[-. )]?[0-9]{3,4}[-. ]?[0-9]{4}(?![0-9])"
    r"|\+[0-9]{1,3}[-. ]?\(?[0-9]{1,4}\)?(?:[-. ]?[0-9]{2,4}){2,3}(?![0-9])"  # international
    r"|\([0-9]{2,4}\)[ ]?[0-9]{3,4}[-. ][0-9]{4}(?![0-9])"  # (area) local
)

# key=value / key: value / "key": "value" where the key names a secret. Only the
# value is masked. Escaped quotes (\") are handled so the check also works on JSON.
# The key is one whole token (starts only at a token boundary, matched possessively)
# and a lookahead confined to that token requires a secret keyword in it. The earlier
# form "[..]*(keyword)[..]*" backtracked cubically on inputs such as
# "x_token_x_token_..." (measured: 20 s at 3,000 chars). A lookahead, unlike a
# post-match filter, consumes nothing when the key is not secret, so "user=password=x"
# still finds "password=x".
# A quoted value is masked up to its matching closing quote (escapes respected), so
# spaces, ',' and ';' inside quotes do not end it; an unterminated quote runs to the
# end of the line. An unquoted value ends at whitespace, quote, '&', ',' or ';'.
# "pass" counts only as a whole word part (DB_PASS, --pass), not inside "passed".
_SECRET_KEY_WORDS = (
    r"password|passwd|passphrase|(?<![A-Za-z])pass(?![A-Za-z])|pwd|secret|token"
    r"|api[_-]?key|apikey|access[_-]?key|private[_-]?key|credential|authorization"
)
_SECRET_KEY = (
    r"(?<![A-Za-z0-9_.-])(?=[A-Za-z0-9_.-]*?(?i:" + _SECRET_KEY_WORDS + r"))"
    r"[A-Za-z0-9_.-]++"
)
_SECRET_SEPARATOR = r"(?:\\?[\"'])?\]?\s*+[:=]"
_SECRET_QUOTED_VALUE = (
    r"\"((?:\\.|[^\"\\\r\n])*+)\"?"  # "double quoted"
    r"|'((?:\\.|[^'\\\r\n])*+)'?"  # 'single quoted'
    # \"JSON-escaped quotes\": tokens are an escaped original escape (\\ + X),
    # a JSON escape other than \", or a plain character.
    r"|\\\"((?:\\\\(?:\\.|[^\\])|\\[^\"\\]|[^\\\"\r\n])*+)(?:\\\")?"
    r"|\\'((?:\\[^']|[^\\'\r\n])*+)(?:\\')?"  # \'shell-escaped quotes\'
)
_BARE_VALUE_CHAR = r"(?:[^\s\"'&,;\\]|\\(?![\"']))"


def _secret_kv(bare_value: str, key: str = _SECRET_KEY) -> str:
    """key, separator, then a quoted value or ``bare_value`` (groups 1-4 quoted, 5 bare)."""
    return key + _SECRET_SEPARATOR + r"\s*+(?:" + _SECRET_QUOTED_VALUE + r"|(" + bare_value + r"))"


_SECRET_KV = re.compile(_secret_kv(_BARE_VALUE_CHAR + r"++"))

# A bare value has no end marker, so it also takes a secret key written right after it
# without a space ("password=<A>.token: ", "API_KEY=<A>)token=", "pass=<A>|token=").
# The value of that key, after its quote or space, was then left in the text (FU-009).
# _SECRET_KV_NEXT_KEY is the same key=value rule, except that its bare value stops
# before a following secret key: a key that starts at a key boundary and holds a secret
# keyword (_SECRET_KEY, the key rule above), then the separator (_SECRET_SEPARATOR).
# It may stop at the value start: in "password=<A>.token: ..." the key "<A>.token" is
# one token from the value start on, so the next match takes it and masks the value
# after "token:". It runs as the SECRET_KV detector's ``extra`` pattern: its findings are
# added to those of _SECRET_KV and the spans are merged (Sanitizer, FU-006), so the whole
# bare value that _SECRET_KV finds stays masked, key-like parts included
# ("token=a.secret=b", "secret=AbC+dEpwd9=="). The stop adds the next value and never
# masks less in that pass (ambiguous -> mask more, DEC-021). Later passes see different
# text, so values found only through a marker read as a key are not guaranteed
# (DEC-031). Stopping _SECRET_KV itself would leave such parts, or the first value,
# outside the marker. The separator after the stop key keeps the next value whole when
# that value holds a keyword itself ("password=<A>.token: <B>.token"). The stop is tried
# only at a key boundary and the key is possessive, so each key run is scanned a
# constant number of times (linear). A marker label ("[MASKED:SECRET_KV] :x") is not a
# key for this pattern: it is our own text, not the next key, and reading it inside a
# bare value only made the one-pass output re-scan reject answers whose values were all
# masked. Only the marker shape counts as a label ("[MASKED:" + A-Z and "_" + "]"), so
# "[MASKED:" written before a key ("<A>[MASKED:token: ...") does not skip the stop.
_NEXT_SECRET_KEY = r"(?!(?<=\[MASKED:)[A-Z_]++\])" + _SECRET_KEY
_SECRET_KV_NEXT_KEY = re.compile(
    _secret_kv(
        r"(?:(?!" + _NEXT_SECRET_KEY + _SECRET_SEPARATOR + r")" + _BARE_VALUE_CHAR + r")*+",
        key=_NEXT_SECRET_KEY,
    )
)


# How far back the URL userinfo check looks for the scheme. A longer userinfo is not
# recognised, so the email is kept and masked with its domain (more, not less).
_USERINFO_LOOKBACK = 512


def _ends_url_userinfo(text: str, at: int) -> bool:
    """True if the '@' at ``at`` ends the userinfo of a URL_CREDENTIALS match.

    ``endpos`` makes the greedy password stop at this '@'; lookbehinds still see the
    text before ``pos``, so a match here is a match of the full-text detector."""
    window = _URL_CREDENTIALS.finditer(text, max(0, at - _USERINFO_LOOKBACK), at + 1)
    return any(m.end() == at + 1 for m in window)


def _email_accepted(m: re.Match[str]) -> bool:
    """Not a reserved domain, and not the password of ``scheme://user:pass@host``.

    In ``postgresql://u:pw@db.example`` the "email" ``pw@db.example`` is URL userinfo:
    URL_CREDENTIALS masks ``u:pw`` and the host stays readable. Every detector scans
    the original text (FU-006), so this is decided here rather than by detector order.
    """
    if _RESERVED_EMAIL_DOMAIN.search(m.group(1).lower()) is not None:
        return False
    return not _ends_url_userinfo(m.string, m.start(1) - 1)


def secret_value_variants(value: str) -> set[str]:
    """Forms a secret value takes in logs and JSON: raw, URL-encoded (quote with and
    without '/' kept, quote_plus), JSON-escaped (with and without '\\/')."""
    variants = {
        value,
        quote(value),
        quote(value, safe=""),
        quote_plus(value),
        quote_plus(value, safe="/"),
    }
    for ensure_ascii in (False, True):
        escaped = json.dumps(value, ensure_ascii=ensure_ascii)[1:-1]
        variants |= {escaped, escaped.replace("/", "\\/")}
    return variants


_PERCENT = re.compile(r"%[0-9A-Fa-f]{2}")


def _variant_pattern(variant: str) -> str:
    """Literal pattern in which percent-escapes match either hex case (%2f == %2F)."""
    parts: list[str] = []
    last = 0
    for m in _PERCENT.finditer(variant):
        parts.append(re.escape(variant[last : m.start()]))
        parts.append("%" + "".join(f"[{c.upper()}{c.lower()}]" for c in m.group()[1:]))
        last = m.end()
    parts.append(re.escape(variant[last:]))
    return "".join(parts)


def secret_env_detector(values: Iterable[str]) -> Detector | None:
    """Exact-value detector for configured secret environment variables."""
    forms: set[str] = set()
    for value in values:
        if len(value) < SECRET_MIN_LENGTH:
            raise ValueError(
                f"configured secret value is shorter than {SECRET_MIN_LENGTH} characters"
            )
        forms |= secret_value_variants(value)
    if not forms:
        return None
    alternation = "|".join(_variant_pattern(v) for v in sorted(forms, key=len, reverse=True))
    return Detector(DetectorKind.SECRET_ENV_VALUE, re.compile(alternation))


# ------------------------------------------------------------------ PEM private keys
# FU-018, DEC-052. PackBuilder cuts a log window before masking, so a key can arrive without
# its armor lines: body + END, or body only. Blocks, in order within one string:
#   1. BEGIN .. the first END after it      2. BEGIN without END .. end of text
#   3. END without an open BEGIN: end of the previous block (or text start) .. END
#   4. outside blocks, 3+ consecutive base64 body lines (60-76 characters, not pure lowercase
#      hex) and the short base64 line right after them (a cut or final body line)
# Every line of a block is masked on its own, so line counts and ``#L`` ranges survive.
_PEM_ARMOR = re.compile(r"-----(BEGIN|END) [A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)?-----")
_PEM_QUOTE = r"[ \t\"']*+"
_PEM_TRAIL = r"[ \t\"',]*+"
_PEM_BODY_LINE = re.compile(
    _PEM_QUOTE + r"(?![0-9a-f]++" + _PEM_TRAIL + r"$)[A-Za-z0-9+/]{60,76}={0,2}" + _PEM_TRAIL
)
_PEM_TAIL_LINE = re.compile(_PEM_QUOTE + r"[A-Za-z0-9+/]{1,76}={0,2}" + _PEM_TRAIL)
PEM_MIN_BODY_LINES = 3


def _pem_lines(text: str) -> list[tuple[int, int]]:
    """``(start, end)`` of every line, without its newline and a trailing carriage return."""
    out: list[tuple[int, int]] = []
    start = 0
    for line in text.split("\n"):
        end = start + len(line)
        out.append((start, end - 1 if line.endswith("\r") else end))
        start = end + 1
    return out


def _pem_blocks(text: str) -> list[tuple[int, int]]:
    """Rules 1-3: armor-delimited blocks, sorted and disjoint."""
    blocks: list[tuple[int, int]] = []
    open_at: int | None = None
    for m in _PEM_ARMOR.finditer(text):
        if m.group(1) == "BEGIN":
            if open_at is None:
                open_at = m.start()
        elif open_at is not None:
            blocks.append((open_at, m.end()))
            open_at = None
        else:
            blocks.append((blocks[-1][1] if blocks else 0, m.end()))
    if open_at is not None:
        blocks.append((open_at, len(text)))
    return blocks


def pem_spans(text: str) -> list[tuple[int, int]]:
    """Spans to mask for PEM private keys in ``text``: sorted and disjoint, per line."""
    blocks = _pem_blocks(text)
    if not blocks and text.count("\n") < PEM_MIN_BODY_LINES - 1:
        return []
    spans: list[tuple[int, int]] = []
    free: list[tuple[int, int] | None] = []
    bi = 0
    n_blocks = len(blocks)
    for start, end in _pem_lines(text):
        while bi < n_blocks and blocks[bi][1] <= start:
            bi += 1
        inside: list[tuple[int, int]] = []
        j = bi
        while j < n_blocks and blocks[j][0] <= end:
            a, b = blocks[j]
            inside.append((max(start, a), min(end, b)))
            j += 1
        spans += [(a, b) for a, b in inside if a < b]
        free.append(None if inside else (start, end))
    run: list[tuple[int, int]] = []
    for line in [*free, None]:
        if line is not None and _PEM_BODY_LINE.fullmatch(text, *line):
            run.append(line)
            continue
        if len(run) >= PEM_MIN_BODY_LINES:
            spans += run
            if line is not None and _PEM_TAIL_LINE.fullmatch(text, *line):
                spans.append(line)
        run = []
    return sorted(s for s in spans if s[0] < s[1])


# Every detector scans the original text and overlapping spans are masked once
# (Sanitizer, FU-006). The order only names a merged span when two findings are equally
# long: exact secrets first, then specific token formats, then structural patterns,
# and the generic key=value rule last.
BUILTIN_DETECTORS: tuple[Detector, ...] = (
    Detector(DetectorKind.PRIVATE_KEY, _PEM_ARMOR, spans=pem_spans),
    Detector(DetectorKind.JWT, _JWT, group=1, extra=_JWT_AFTER_DASH),
    Detector(DetectorKind.GITHUB_TOKEN, _GITHUB_TOKEN),
    Detector(DetectorKind.API_TOKEN, _API_TOKEN),
    Detector(DetectorKind.AUTH_HEADER, _AUTH_HEADER, group=1),
    Detector(DetectorKind.BEARER, _BEARER, group=1),
    Detector(DetectorKind.URL_CREDENTIALS, _URL_CREDENTIALS, group=1),
    Detector(DetectorKind.EMAIL, _EMAIL, accept=_email_accepted),
    Detector(DetectorKind.WINDOWS_USER_PATH, _WINDOWS_USER_PATH, group=1),
    Detector(DetectorKind.RRN, _RRN),
    Detector(DetectorKind.PHONE, _PHONE),
    Detector(DetectorKind.SECRET_KV, _SECRET_KV, group=(1, 2, 3, 4, 5), extra=_SECRET_KV_NEXT_KEY),
)


def build_detectors(secret_values: Iterable[str] = ()) -> tuple[Detector, ...]:
    env = secret_env_detector(secret_values)
    return ((env,) if env else ()) + BUILTIN_DETECTORS


def detect(text: str, detectors: Sequence[Detector]) -> list[Finding]:
    """All findings of all detectors on ``text`` (used for the residual check)."""
    return [f for d in detectors for f in d.find(text)]


def count_by_kind(findings: Iterable[Finding]) -> Mapping[str, int]:
    counts: dict[str, int] = {}
    for f in findings:
        counts[f.kind.value] = counts.get(f.kind.value, 0) + 1
    return dict(sorted(counts.items()))
