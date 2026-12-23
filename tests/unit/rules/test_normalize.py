"""Message normalization and hashing (T-105, PRD data rule: numbers, paths, times, UUIDs)."""

import pytest

from qa_agent.rules.normalize import (
    MAX_NORMALIZED_CHARS,
    failure_text,
    message_hash,
    normalize_message,
)


# -------------------------------------------------- same cause, different run-specific parts
@pytest.mark.parametrize(
    ("a", "b"),
    [
        # numbers
        ("expected 3 to be 4", "expected 17 to be 250"),
        ("timeout of 5000ms exceeded", "timeout of 30000ms exceeded"),
        ("Expected 1.5 got 2.25", "Expected 3.75 got 0.5"),
        # ISO timestamps, dates, clock times
        ("failed at 2026-12-17T10:11:12.345Z", "failed at 2027-01-02T23:59:01+09:00"),
        ("on 2026-12-17 the job ended", "on 2026-12-20 the job ended"),
        ("started 10:11:12 stopped", "started 23:01:59.120 stopped"),
        # UUIDs
        (
            "no row for 123e4567-e89b-12d3-a456-426614174000",
            "no row for 9f1c2d3e-0000-4abc-8def-0123456789ab",
        ),
        # hashes and addresses
        ("commit 9db77696cb18 broke it", "commit 6bd1e28a0f93 broke it"),
        ("object at 0x7f3a2c1d4b50", "object at 0x7ffe00112233"),
        # absolute and relative paths with line and column
        ("error in /srv/ci/work/app/src/a.py:42", "error in /tmp/build-7/app/src/a.py:99"),
        (r"error in C:\build\proj\a.py", r"error in D:\work\other\a.py"),
        ("at src/features/page.tsx:12:5 boom", "at src/features/page.tsx:340:17 boom"),
        # ANSI colour codes
        ("\x1b[31mAssertionError\x1b[0m: bad", "AssertionError: bad"),
        # whitespace
        ("a   b\n\tc", "a b c"),
    ],
)
def test_run_specific_parts_do_not_change_the_hash(a: str, b: str) -> None:
    assert normalize_message(a) == normalize_message(b)
    assert message_hash(a) == message_hash(b)


def test_placeholders_are_stable_and_readable() -> None:
    text = "2026-12-17T10:11:12Z /srv/app/x.py:3 id 123e4567-e89b-12d3-a456-426614174000 n=42"
    assert normalize_message(text) == "<ts> <path> id <uuid> n=<n>"


# ------------------------------------------- different cause must stay different (no over-merge)
@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Unable to find element with text 'Alice'", "Unable to find element with text 'Bob'"),
        ("connection refused", "connection timed out"),
        ("expected 3 to be 4", "expected 3 not to be 4"),
        ("TypeError: x is undefined", "ReferenceError: x is undefined"),
        # digits inside identifiers are part of the name
        ("no such table student1", "no such table student2"),
        ("UnicodeError: utf8 codec", "UnicodeError: utf16 codec"),
        # a plain word is not a hash even when it is made of hex letters
        ("face defaced decade", "face effaced decade"),
        # numbers inside a longer number-bearing identifier are not cut in the middle
        ("no such table student12", "no such table student22"),
        ("column int64 overflow", "column int32 overflow"),
        ("unknown digest sha256", "unknown digest sha512"),
        ("failed in test_case_10", "failed in test_case_20"),
        # a hex-looking token needs 7 characters to be a hash; shorter ones are names
        ("step a1c failed", "step b2d failed"),
        ("step deadb1 failed", "step feedc2 failed"),
    ],
)
def test_different_causes_keep_different_hashes(a: str, b: str) -> None:
    assert message_hash(a) != message_hash(b)


@pytest.mark.parametrize(
    "identifier", ["int64", "student12", "sha256", "test_case_10", "utf8", "step3", "abc12xy34"]
)
def test_digits_inside_an_identifier_survive_whole(identifier: str) -> None:
    assert normalize_message(f"error in {identifier} here") == f"error in {identifier} here"
    assert normalize_message(f"error in {identifier} 42") == f"error in {identifier} <n>"


def test_hex_tokens_of_seven_or_more_characters_are_hashes() -> None:
    assert message_hash("commit deadbe1 failed") == message_hash("commit feedcd2 failed")
    assert normalize_message("commit deadbe1") == "commit <hash>"
    assert normalize_message("step a1c") == "step a1c"


def test_a_ratio_and_a_closing_tag_are_not_paths() -> None:
    assert normalize_message("ratio 1/2 was low") == "ratio <n>/<n> was low"
    assert normalize_message("<div>hello</div> missing") == "<div>hello</div> missing"
    assert normalize_message("a/b and c") == "a/b and c"  # no extension: not a file path


def test_url_host_and_path_are_not_taken_for_a_local_path() -> None:
    assert "<path>" not in normalize_message("GET http://host.invalid/api/items failed")


def test_hex_word_without_a_digit_is_kept() -> None:
    assert "defaced" in normalize_message("the file was defaced")


def test_known_limit_meaningful_numbers_are_erased() -> None:
    """Documented trade-off: a port or status code differing only by digits merges."""
    assert message_hash("port 55432 failed") == message_hash("port 55433 failed")
    assert message_hash("status 404") == message_hash("status 500")


# ---------------------------------------------------------------------------- properties
def test_hash_is_deterministic_hex() -> None:
    h = message_hash("boom 1")
    assert h == message_hash("boom 2")
    assert len(h) == 64
    assert set(h) <= set("0123456789abcdef")


def test_normalization_is_idempotent() -> None:
    text = "x 1 at /a/b/c.py:3 on 2026-01-02 id 123e4567-e89b-12d3-a456-426614174000"
    once = normalize_message(text)
    assert normalize_message(once) == once


def test_korean_text_is_preserved() -> None:
    assert normalize_message("출결 화면 3개 없음") == "출결 화면 <n>개 없음"


def test_empty_message_hashes_without_error() -> None:
    assert normalize_message("") == ""
    assert len(message_hash("")) == 64


def test_very_long_message_is_cut_before_hashing() -> None:
    long = "word " * 5000
    assert len(normalize_message(long)) <= MAX_NORMALIZED_CHARS
    # the tail past the cut does not change the hash
    assert message_hash(long + "tail A") == message_hash(long + "tail B")


# --------------------------------------------------------------------------- failure_text
def test_failure_text_prefers_type_and_message() -> None:
    assert failure_text("AssertionError", "bad value", "long\ntrace") == "AssertionError\nbad value"


def test_failure_text_falls_back_to_the_head_of_the_body() -> None:
    body = "\n".join(f"line {i}" for i in range(50))
    text = failure_text(None, None, body)
    assert text.splitlines() == [f"line {i}" for i in range(10)]


def test_failure_text_with_nothing_is_empty() -> None:
    assert failure_text(None, None, None) == ""


# ------------------------------------------------------------------- placeholders, one each
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("on 2026-12-17 x", "on <date> x"),
        ("at 10:11:12 x", "at <time> x"),
        ("at 2026-12-17T10:11:12Z x", "at <ts> x"),
        ("see tmpa1b2/src/a.tsx:3 x", "see <path> x"),
        ("see tmpc3d4/src/a.tsx:3 x", "see <path> x"),
        (r"see C:\build\a.py x", "see <path> x"),
        ("at 0x7f3a x", "at <hex> x"),
        ("sha 9db77696cb18 x", "sha <hash> x"),
        ("id 123e4567-e89b-12d3-a456-426614174000 x", "id <uuid> x"),
        ("v 17.6.2 x", "v <n> x"),
    ],
)
def test_each_kind_of_variable_part_has_its_own_placeholder(text: str, expected: str) -> None:
    assert normalize_message(text) == expected
