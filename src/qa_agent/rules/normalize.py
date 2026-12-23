"""Failure-message normalization and hashing (T-105, REQ-005, PRD data rule).

The same cause of failure must hash the same across attempts, runs and machines, so the parts
of a message that vary by run are replaced with fixed placeholders before hashing: ANSI
escapes, UUIDs, timestamps and dates, absolute and file-like paths, hex hashes and addresses,
and standalone numbers. Everything else is kept on purpose. Words, quoted values and
identifiers still tell causes apart, so two different failures are not merged just because
they look alike (a missing element "Alice" and a missing element "Bob" stay two clusters).

Known limit (kept visible, not hidden): numbers that carry meaning, such as a port or a status
code, are erased too. ``port 55432`` and ``port 55433`` normalize equal, and so do
``status 404`` and ``status 500``. The cluster key still contains the test key, so this only
merges messages of one test.

Pure and deterministic: no clock, no I/O, no LLM (DEC-001).
"""

from __future__ import annotations

import hashlib
import re

# Characters of normalized text that feed the hash. A traceback tail adds noise, not identity.
MAX_NORMALIZED_CHARS = 1000

_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_UUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_TIMESTAMP = re.compile(
    r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?"
)
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_TIME = re.compile(r"\b\d{1,2}:\d{2}:\d{2}(?:[.,]\d+)?\b")
_WINDOWS_PATH = re.compile(r"\b[A-Za-z]:\\[^\s'\"<>|]*")
# An absolute POSIX path needs a leading slash and at least one more segment, so a ratio such
# as ``1/2`` or a closing ``</div>`` is not taken for a path.
_POSIX_PATH = re.compile(r"(?<![\w/.:<>])/[\w.@+~-]+(?:/[\w.@+~-]*)+(?::\d+(?::\d+)?)?")
# A relative path must end in a file extension (``src/a/b.tsx:12:5``), again to spare ratios.
_RELATIVE_PATH = re.compile(r"(?<![\w/.<>])(?:[\w.@+~-]+/)+[\w.@+~-]+\.\w{1,6}(?::\d+(?::\d+)?)?")
_HEX_PREFIXED = re.compile(r"\b0[xX][0-9a-fA-F]+\b")
# A hash needs both a digit and a letter a-f, so plain numbers and words like "defaced" stay.
_HEX_ID = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,64}\b")
# Numbers glued to letters inside identifiers (``utf8``, ``int64``, ``test_case_10``) are part
# of the name. The look-behind also rejects a digit, so a match cannot start in the middle of
# such a number (``student12`` must not become ``student1<n>``).
_NUMBER = re.compile(r"(?<![A-Za-z_\d])\d+(?:\.\d+)*")
_SPACE = re.compile(r"\s+")


def normalize_message(text: str) -> str:
    """The message with run-specific parts replaced by placeholders and spaces collapsed."""
    text = _ANSI.sub("", text)
    text = _UUID.sub("<uuid>", text)
    text = _TIMESTAMP.sub("<ts>", text)
    text = _DATE.sub("<date>", text)
    text = _TIME.sub("<time>", text)
    text = _WINDOWS_PATH.sub("<path>", text)
    text = _POSIX_PATH.sub("<path>", text)
    text = _RELATIVE_PATH.sub("<path>", text)
    text = _HEX_PREFIXED.sub("<hex>", text)
    text = _HEX_ID.sub("<hash>", text)
    text = _NUMBER.sub("<n>", text)
    return _SPACE.sub(" ", text).strip()[:MAX_NORMALIZED_CHARS]


def failure_text(
    failure_type: str | None, failure_message: str | None, failure_body: str | None
) -> str:
    """The text a failure is identified by: type and message, else the head of the body."""
    text = "\n".join(p for p in (failure_type, failure_message) if p).strip()
    if not text and failure_body:
        text = "\n".join(failure_body.strip().splitlines()[:10])
    return text


def message_hash(text: str) -> str:
    """sha256 (hex) of the normalized message. Stable for the same cause of failure."""
    return hashlib.sha256(normalize_message(text).encode("utf-8")).hexdigest()
