"""PEM private key masking (FU-018, DEC-052, BL-034).

No real key and no complete PEM literal lives in this file: armor lines are joined from parts
and bodies are seeded random bytes, so secret scanners never see a key-shaped literal.
"""

from __future__ import annotations

import base64
import random
import time

import pytest

from qa_agent.guardrails.detectors import (
    BUILTIN_DETECTORS,
    PEM_MIN_BODY_LINES,
    DetectorKind,
    pem_spans,
)
from qa_agent.guardrails.sanitizer import Sanitizer

SANITIZER = Sanitizer(BUILTIN_DETECTORS)
MARK = "[MASKED:PRIVATE_KEY]"
DASH = "-" * 5


def armor(word: str, label: str) -> str:
    return f"{DASH}{word} {label}{DASH}"


def body(nbytes: int, width: int = 64, seed: int = 1) -> list[str]:
    data = base64.b64encode(random.Random(seed).randbytes(nbytes)).decode("ascii")
    return [data[i : i + width] for i in range(0, len(data), width)]


def key(label: str = "RSA PRIVATE KEY", nbytes: int = 1190, width: int = 64, seed: int = 1):
    lines = body(nbytes, width, seed)
    return [armor("BEGIN", label), *lines, armor("END", label)], lines


def masked(text: str) -> str:
    out, _ = SANITIZER.sanitize_text(text)
    return out


def assert_no_leak(text: str, secrets: list[str]) -> str:
    out = masked(text)
    for line in secrets:
        assert line not in out
    assert SANITIZER.detect(out) == []
    return out


LABELS = [
    "PRIVATE KEY",
    "RSA PRIVATE KEY",
    "EC PRIVATE KEY",
    "DSA PRIVATE KEY",
    "ENCRYPTED PRIVATE KEY",
    "OPENSSH PRIVATE KEY",
    "PGP PRIVATE KEY BLOCK",
]


# ---------------------------------------------------------------- rule 1: BEGIN .. END
@pytest.mark.parametrize("label", LABELS)
def test_every_private_key_label_is_masked_line_by_line(label: str) -> None:
    width = 70 if label.startswith("OPENSSH") else 64
    lines, secret = key(label, width=width)
    text = "\n".join(["$ cat deploy.pem", *lines, "exit 1"])
    out = assert_no_leak(text, secret)
    rows = out.split("\n")
    assert rows[0] == "$ cat deploy.pem" and rows[-1] == "exit 1"
    assert rows[1:-1] == [MARK] * len(lines)  # one marker per line, line count kept


def test_mask_count_is_one_per_masked_line() -> None:
    lines, _ = key()
    _, report = SANITIZER.sanitize_text("\n".join(lines))
    assert report.mask_counts == {DetectorKind.PRIVATE_KEY.value: len(lines)}


def test_crlf_lines_keep_their_carriage_returns() -> None:
    lines, secret = key()
    text = "\r\n".join(["before", *lines, "after"])
    out = assert_no_leak(text, secret)
    assert out == "\r\n".join(["before", *[MARK] * len(lines), "after"])


def test_a_one_line_escaped_json_key_is_masked_under_any_field_name() -> None:
    lines, secret = key()
    text = '{"cert_blob": "' + "\\n".join(lines) + '\\n", "project": "demo"}'
    out = assert_no_leak(text, secret)
    assert out == '{"cert_blob": "' + MARK + '\\n", "project": "demo"}'


def test_two_keys_and_text_between_them() -> None:
    a, sa = key(seed=1)
    b, sb = key("EC PRIVATE KEY", nbytes=121, seed=2)
    out = assert_no_leak("\n".join([*a, "between", *b]), sa + sb)
    assert out.split("\n")[len(a)] == "between"


# ------------------------------------------- rules 2 and 3: a window cut off one armor line
def test_begin_without_end_masks_to_the_end_of_the_text() -> None:
    lines, secret = key()
    text = "\n".join(["start", *lines[:10]])
    out = assert_no_leak(text, secret[:9])
    assert out.split("\n") == ["start", *[MARK] * 10]


def test_end_without_begin_masks_from_the_text_start() -> None:
    lines, secret = key()
    text = "\n".join([*lines[5:], "Error: failed"])
    out = assert_no_leak(text, secret[4:])
    assert out.split("\n") == [*[MARK] * len(lines[5:]), "Error: failed"]


def test_end_after_a_closed_block_masks_from_that_block_end() -> None:
    a, _ = key(seed=1)
    tail, secret = key(seed=2)
    text = "\n".join([*a, "middle", *tail[3:]])
    out = assert_no_leak(text, secret[2:])
    assert out.split("\n")[len(a)] == MARK  # "middle" is inside the orphan END block


# --------------------------------------------------------- rule 4: body only, no armor
def test_three_body_lines_without_armor_are_masked_with_the_short_last_line() -> None:
    lines = body(250)  # five 64-character lines and a 16-character last line
    text = "\n".join(["noise", *lines, "next step"])
    out = assert_no_leak(text, lines)
    assert out.split("\n") == ["noise", *[MARK] * len(lines), "next step"]


def test_fewer_body_lines_than_the_minimum_are_kept() -> None:
    lines = body(64 * 3 // 4 * (PEM_MIN_BODY_LINES - 1))  # exactly two full lines
    assert len(lines) == PEM_MIN_BODY_LINES - 1
    text = "\n".join(lines)
    assert masked(text) == text  # documented limit (DEC-052): a two-line fragment


def test_lowercase_hex_digests_and_short_hashes_are_kept() -> None:
    rng = random.Random(3)
    sha256 = [rng.randbytes(32).hex() for _ in range(6)]  # 64 hex characters each
    sha1 = [rng.randbytes(20).hex() for _ in range(6)]
    text = "\n".join(sha256 + sha1)
    assert masked(text) == text


def test_quoted_and_indented_body_lines_are_masked() -> None:
    lines = body(300)
    text = "\n".join(f'    "{line}",' for line in lines)
    assert_no_leak(text, lines)


def test_certificate_body_is_masked_but_its_armor_is_kept() -> None:
    """Over-masking accepted by DEC-052: rule 4 does not know what the base64 encodes."""
    lines = body(600, seed=9)
    text = "\n".join([armor("BEGIN", "CERTIFICATE"), *lines, armor("END", "CERTIFICATE")])
    out = masked(text).split("\n")
    assert out[0] == armor("BEGIN", "CERTIFICATE") and out[-1] == armor("END", "CERTIFICATE")
    assert out[1:-1] == [MARK] * len(lines)


# ------------------------------------------------------------- every window of a log
def test_no_window_of_a_log_leaks_a_body_line_except_short_armorless_fragments() -> None:
    lines, secret = key(nbytes=2350)  # a 4096-bit sized body, longer than a 30-line window
    log = ["step", "cat key.pem", *lines, "Error: boom", "done"]
    full = set(secret[:-1])  # full-width lines (the last one is short)
    for size in range(1, 31):
        for start in range(0, len(log) - size + 1):
            window = log[start : start + size]
            out = masked("\n".join(window))
            assert out.count("\n") == len(window) - 1
            has_armor = any(DASH + "BEGIN" in w or DASH + "END" in w for w in window)
            full_lines = sum(w in full for w in window)
            if has_armor or full_lines >= PEM_MIN_BODY_LINES:
                assert not any(s in out for s in secret), (size, start)


# --------------------------------------------------------- sanitizer contract and limits
def test_masking_is_idempotent_and_leaves_nothing_for_the_residual_check() -> None:
    lines, _ = key()
    once = masked("\n".join(["a", *lines[4:], "b"]))
    twice, report = SANITIZER.sanitize_text(once)
    assert twice == once and report.mask_count == 0
    assert pem_spans(once) == []


def test_armor_words_alone_are_not_a_key() -> None:
    text = "see the BEGIN PRIVATE KEY section in the docs; no dashes, no body"
    assert masked(text) == text


def test_two_blocks_on_one_line_are_both_masked() -> None:
    _, sa = key(nbytes=48, seed=1)
    _, sb = key(nbytes=48, seed=2)
    text = (
        armor("BEGIN", "PRIVATE KEY")
        + sa[0]
        + armor("END", "PRIVATE KEY")
        + " gap "
        + armor("BEGIN", "PRIVATE KEY")
        + sb[0]
        + armor("END", "PRIVATE KEY")
    )
    out = assert_no_leak(text, sa + sb)
    assert out == f"{MARK} gap {MARK}"


@pytest.mark.parametrize(
    "hostile",
    [
        (DASH + "BEGIN " + "A" * 50) * 2000,
        "A" * 200_000,
        ("A" * 64 + "\n") * 20_000,
        (DASH + "END " + "B " * 30 + "\n") * 2000,
        (armor("END", "PRIVATE KEY") + "\n") * 8_000,
        (armor("BEGIN", "PRIVATE KEY") + armor("END", "PRIVATE KEY") + "\n") * 4_000,
    ],
    ids=[
        "armor-prefixes",
        "one-long-line",
        "many-body-lines",
        "end-prefixes",
        "many-orphan-end-blocks",
        "many-paired-blocks",
    ],
)
def test_hostile_input_is_linear(hostile: str) -> None:
    started = time.perf_counter()
    pem_spans(hostile)
    assert time.perf_counter() - started < 2.0
