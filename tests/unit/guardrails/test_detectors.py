"""Detector and Sanitizer unit tests (PRIV-001)."""

import json
import re

import pytest
from guardrail_corpus import PACK_DIR, expand

from qa_agent.domain.models import EvidencePack
from qa_agent.guardrails.detectors import (
    BUILTIN_DETECTORS,
    SECRET_MIN_LENGTH,
    Detector,
    DetectorKind,
    Finding,
    build_detectors,
    marker,
)
from qa_agent.guardrails.sanitizer import MAX_PASSES, Sanitizer, SanitizerConfigError


@pytest.fixture(scope="module")
def sanitizer() -> Sanitizer:
    return Sanitizer.from_secret_values()


def test_every_priv001_kind_has_a_detector():
    kinds = {d.kind for d in build_detectors(["fixture-env-value-01"])}
    assert kinds == set(DetectorKind)


def test_finding_holds_no_value(sanitizer):
    secret = expand("{{FAKE:ghp_:36}}")
    findings = sanitizer.detect(f"x {secret} y")
    assert findings == [Finding(DetectorKind.GITHUB_TOKEN, 2, 2 + len(secret))]
    assert secret not in repr(findings)
    assert not hasattr(findings[0], "value")


@pytest.mark.parametrize(
    "text",
    [
        "a@example.com",
        "a@sub.example.org",
        "a@example.net",
        "a@x.invalid",
        "a@x.test",
        "a@x.localhost",
    ],
)
def test_reserved_email_domains_are_not_masked(sanitizer, text):
    assert sanitizer.detect(text) == []


@pytest.mark.parametrize(
    "text",
    [
        "a@example.com.attacker.example",  # reserved name used as a prefix
        "a@notexample.example",  # "example" only as a substring
        "a@example.co.example",  # example.<other suffix> is not exempt
        "a@corp.example",  # RFC 2606 .example TLD is not exempted by PRIV-001
    ],
)
def test_lookalike_reserved_domains_are_masked(sanitizer, text):
    assert [f.kind for f in sanitizer.detect(text)] == [DetectorKind.EMAIL]


def test_markers_are_not_redetected_but_partial_markers_are(sanitizer):
    assert sanitizer.detect("token=[MASKED:JWT]") == []
    # A marker followed by leftover value characters is still a finding.
    assert [f.kind for f in sanitizer.detect("token=[MASKED:JWT]leftover")] == [
        DetectorKind.SECRET_KV
    ]


def test_literal_marker_in_input_does_not_hide_a_secret(sanitizer):
    text = "[MASKED:EMAIL] qa.lead@corp.example"
    masked, report = sanitizer.sanitize_text(text)
    assert "qa.lead@corp.example" not in masked
    assert report.mask_counts == {"EMAIL": 1}


def test_only_the_sensitive_part_is_masked(sanitizer):
    masked, _ = sanitizer.sanitize_text(
        "postgresql://u1:fixture-pw-01@db.internal.example:5432/app and C:\\Users\\fx01\\a.txt"
    )
    assert masked == (
        f"postgresql://{marker('URL_CREDENTIALS')}@db.internal.example:5432/app and "
        f"C:\\Users\\{marker('WINDOWS_USER_PATH')}\\a.txt"
    )


def test_secret_env_value_wins_over_partial_pattern_masking():
    # The value contains an email-like part; exact env masking must run first so no
    # fragment of the value survives as text around another detector's marker.
    value = "fixture-key-ops@corp.example-tail"
    s = Sanitizer.from_secret_values([value])
    masked, report = s.sanitize_text(f"key={value}")
    assert value not in masked and "tail" not in masked
    assert report.mask_counts == {"SECRET_ENV_VALUE": 1}


def test_short_secret_values_are_refused():
    with pytest.raises(ValueError):
        build_detectors(["x" * (SECRET_MIN_LENGTH - 1)])


def test_detector_order_is_fixed():
    kinds = [d.kind for d in BUILTIN_DETECTORS]
    assert kinds[-1] is DetectorKind.SECRET_KV
    assert kinds.index(DetectorKind.BEARER) < kinds.index(DetectorKind.SECRET_KV)
    assert kinds.index(DetectorKind.AUTH_HEADER) < kinds.index(DetectorKind.BEARER)
    assert kinds.index(DetectorKind.URL_CREDENTIALS) < kinds.index(DetectorKind.EMAIL)


@pytest.mark.parametrize("path", sorted(PACK_DIR.glob("pack-*.json")), ids=lambda p: p.name)
def test_existing_synthetic_packs_need_no_masking(sanitizer, path):
    """Over-masking guard: the reviewed synthetic packs carry no PRIV-001 values."""
    pack = EvidencePack.model_validate_json(path.read_text(encoding="utf-8"))
    clean, report = sanitizer.sanitize_pack(pack)
    assert report.mask_count == 0
    assert clean == pack


def test_sanitize_pack_masks_every_string_field_and_keeps_contract(sanitizer, pack01):
    email = "qa.lead@corp.example"
    data = pack01.model_dump(mode="json")
    data["cluster"]["test_key"] += f"::{email}"
    data["evidence"][0]["text"] += " C:\\Users\\fixture-user09\\x.py"
    data["evidence"][1]["source"] += "?password=fixture-pass-09"
    dirty = EvidencePack.model_validate(data)

    clean, report = sanitizer.sanitize_pack(dirty)

    payload = clean.model_dump_json()
    for leaked in (email, "fixture-user09", "fixture-pass-09"):
        assert leaked not in payload
    assert sanitizer.detect(payload) == []
    assert report.mask_counts == {"EMAIL": 1, "SECRET_KV": 1, "WINDOWS_USER_PATH": 1}
    assert [e.ref for e in clean.evidence] == [e.ref for e in dirty.evidence]
    assert clean.deterministic_facts == dirty.deterministic_facts
    assert clean.allowed_categories == dirty.allowed_categories
    assert set(json.loads(payload)) == set(json.loads(dirty.model_dump_json()))


def test_non_secret_key_does_not_hide_a_following_secret_pair(sanitizer):
    masked, report = sanitizer.sanitize_text("user=password=fixture-pass-31 cfg:token:fixture-32")
    assert "fixture-pass-31" not in masked and "fixture-32" not in masked
    assert report.mask_counts == {"SECRET_KV": 2}


# FU-009 (BL-009): a bare value ran over the next secret key written without a space
# ("<A>.token: ", "<A>)token=", "<A>|token="), so the value after that key's quote or
# space was left in the text. Synthetic values only.
_FU9_A, _FU9_B = "SYNTHfu9pwA01", "SYNTHfu9tkB02"
FU009_FORMS = {
    "dot-key-colon-quoted": ('password={A}.token: "{B}"', 'password={K} "{K}"'),
    "paren-key-single-quoted": ("API_KEY={A})token='{B}'", "API_KEY={K}'{K}'"),
    "pipe-key-quoted-with-space": (
        'user=bob|password={A}|token="{B} x"',
        'user=bob|password={K}"{K}"',
    ),
    "dot-key-equals-quoted": ('password={A}.token="{B}"', 'password={K}"{K}"'),
    "dash-key-colon-quoted": ('password={A}-token: "{B}"', 'password={K} "{K}"'),
}
FU009_MORE_FORMS = {
    "dot-key-colon-bare": ("password={A}.token: {B}", "password={K} {K}"),
    "pipe-key-colon-bare": ("password={A}|token: {B}", "password={K} {K}"),
    "dot-key-space-equals": ('password={A}.token = "{B}"', 'password={K} = "{K}"'),
    "dot-key-quoted-key": ('password={A}.token": "{B}"', 'password={K}": "{K}"'),
    "underscore-key": ('password={A}_token: "{B}"', 'password={K} "{K}"'),
    "slash-key": ('password={A}/token: "{B}"', 'password={K} "{K}"'),
    "dashed-keyword-key": ('password={A}.api-key: "{B}"', 'password={K} "{K}"'),
    "json-escaped-quote": ('password={A}.token=\\"{B}\\"', 'password={K}\\"{K}\\"'),
    # The key that follows may be the whole first value (it holds a keyword itself).
    "value-holds-a-keyword": ('password=SYNTHtoken9: "{B}"', 'password={K} "{K}"'),
    # FU-009 REVISE (REV-017 SF-1): the shape of the next value. Each form leaks a value
    # when one condition of the stop is changed (mutation in brackets).
    # [F08] the stop needs the separator: the next value holds a keyword itself.
    "next-value-holds-a-keyword": ("password={A}.token: {B}.token", "password={K} {K}"),
    "next-value-ends-with-a-keyword": ("password={A}|secret: {B}-pwd", "password={K} {K}"),
    # [R08] the stop key holds a keyword: "{B}==" is no key before "=".
    "next-value-base64-padding": ("password={A}.token: {B}==", "password={K} {K}"),
    # [R10] the next bare value takes a backslash.
    "next-value-backslash": ("password={A}.token: {B}\\{C}", "password={K} {K}"),
    # [R08, R10] a Windows path as the next value ("C:" is no key, "\\" is a value char).
    "next-value-windows-path": ("password={A}|token: C:\\tmp\\{B}", "password={K} {K}"),
    # [R05] the stop separator allows "]" after the key.
    "next-key-closing-bracket": ('password={A}.token]: "{B}"', 'password={K} "{K}"'),
    "next-key-in-brackets": ("password={A}|headers[token]: {B}", "password={K} {K}"),
    # [N1f, REV-018 N-1] an upper-case key in brackets is a key: only "[MASKED:" right
    # before the run makes it a marker label.
    "next-key-upper-case-in-brackets": ("password={A}|headers[TOKEN]: {B}", "password={K} {K}"),
    "next-key-upper-case-in-brackets-quoted": (
        'password={A}.env[API_KEY]: "{B}"',
        'password={K} "{K}"',
    ),
    # [R12, REV-018 N-5] "pass" is a stop keyword only as a whole word part.
    "next-value-ends-with-a-pass-word": ("password={A}|token: {B}bypass: x", "password={K} {K} x"),
    # [R01] an extra finding that contains a finding of the main pattern (a pair inside
    # the quoted next value) is kept, not dropped for overlapping it.
    "next-value-holds-a-pair-quoted": (
        'password={A}|token": "{B} access_key: {C}"',
        'password={K}": "{K}"',
    ),
    "next-value-holds-a-pair-single-quoted": (
        "password={A}|token='{B} pwd={C}'",
        "password={K}'{K}'",
    ),
}
_FU9_C = "SYNTHfu9scC03"


def _fu009(text: str) -> str:
    return text.format(A=_FU9_A, B=_FU9_B, C=_FU9_C, K=marker("SECRET_KV"))


@pytest.mark.parametrize(
    "text, expected",
    [*FU009_FORMS.values(), *FU009_MORE_FORMS.values()],
    ids=[*FU009_FORMS, *FU009_MORE_FORMS],
)
@pytest.mark.parametrize("passes", [MAX_PASSES, 1], ids=["input", "one-pass"])
def test_bare_value_does_not_hide_the_value_of_a_following_secret_key(text, expected, passes):
    """FU-009: both values are masked, in one pass too (the output re-scan setting)."""
    masked, report = Sanitizer(BUILTIN_DETECTORS, max_passes=passes).sanitize_text(_fu009(text))
    assert masked == _fu009(expected)
    assert _FU9_A not in masked and _FU9_B not in masked and _FU9_C not in masked
    assert report.mask_counts == {"SECRET_KV": 2}


@pytest.mark.parametrize(
    "key",
    [
        "[MASKED:token",
        "[MASKED:TOKEN",
        # REV-018 N-1: what is almost the marker shape is no label either (mutations
        # N1c case-insensitive run, N1d digits in the run, N1e no "[" before "MASKED:").
        "[MASKED:Token]",
        "[MASKED:TOKEN1]",
        "MASKED:TOKEN]",
    ],
)
@pytest.mark.parametrize("passes", [MAX_PASSES, 1], ids=["input", "one-pass"])
def test_marker_prefix_that_is_no_marker_does_not_skip_the_stop(passes, key):
    """FU-009 REVISE (REV-017 N-1): only the marker shape is not a key. "[MASKED:" written
    before the next key ("<A>[MASKED:token: ...") is text, so that key's value is masked.
    An upper-case key there is no marker either: no "]" closes it. Nor is a run that is
    not only A-Z and "_", or one without the "[" of a marker."""
    text = _fu009("password={A}" + key + ': "{B}"')
    masked, report = Sanitizer(BUILTIN_DETECTORS, max_passes=passes).sanitize_text(text)
    assert masked == _fu009('password={K} "{K}"')
    assert _FU9_A not in masked and _FU9_B not in masked
    assert report.mask_counts == {"SECRET_KV": 2}


@pytest.mark.parametrize("passes", [MAX_PASSES, 1], ids=["input", "one-pass"])
def test_whole_marker_and_separator_before_a_quoted_pair_is_no_first_key(passes):
    """REV-018 N-5 (mutation R03): a marker written in the text before '=' is not the
    first key of the stop pattern either, so the pair inside the quoted value is found."""
    text = _fu009('x [MASKED:SECRET_KV]="a token: "{B}" pwd: "{C}"')
    masked, report = Sanitizer(BUILTIN_DETECTORS, max_passes=passes).sanitize_text(text)
    assert masked == _fu009('x {K}="{K}"{K}" pwd: "{K}"')
    assert _FU9_B not in masked and _FU9_C not in masked
    assert report.mask_counts == {"SECRET_KV": 3}


def test_bare_values_followed_by_keys_are_masked_along_a_whole_line(sanitizer):
    text = _fu009(
        'a=1|password={A}.token: "{B}" secret={A}x-pwd: "{B}y" token={A}z)secret=\'{B}q\''
    )
    masked, report = sanitizer.sanitize_text(text)
    assert masked == _fu009('a=1|password={K} "{K}" secret={K} "{K}" token={K}\'{K}\'')
    assert report.mask_counts == {"SECRET_KV": 6}


@pytest.mark.parametrize(
    "text",
    [
        # FU-009 ④: a bare value that holds a keyword, '=', a URL query, base64 padding
        # or a key-like piece is still masked whole, as before the fix (never less).
        "password=ab.tokenizer",
        "token=a.secret=b",
        "api_key=https://h.internal/x?token=y",
        "password=x.token=y.secret=z",
        "token=abc:pwd=def",
        "secret=QUJDREVGR0hJSktMTU5PUA==",
        "secret=AbC+dEpwd9==",
        "secret=AbC/xTokenQ=",
        "DATABASE_PASSWORD=pg-pass:secret@host",
        "password=pre-token=",
        "passwd=Sy.Pass=word",
    ],
)
def test_bare_value_holding_a_key_like_part_is_still_masked_whole(sanitizer, text):
    key, _ = text.split("=", 1)
    masked, report = sanitizer.sanitize_text(text)
    assert masked == f"{key}={marker('SECRET_KV')}"
    assert report.mask_counts == {"SECRET_KV": 1}


# FU-005: a Git Bash user path (/c/Users/<name>) starts at any non-alphanumeric
# character, like the drive-letter form. The punctuation that used to be excluded
# ('-', '.', '/', '_') begins a user path in practice: diff removed lines, relative
# "./" and "../", Docker "-v //c/Users/..." and "file:///c/Users/...".
@pytest.mark.parametrize(
    "prefix",
    [
        *("-", ".", "..", "/", "_", "--- ", "@@ -1 +1 @@\n-", "x-", "x.", "x_", '"-', "'.", "(-"),
        # FU-006 N1: the rest of the "any non-alphanumeric character" contract, e.g.
        # HOME=/c/Users/..., PATH=...:/c/Users/.../bin, (/c/Users/...), ~/c/Users/...
        *("=", ":", "(", "\t", "@", "\\", "~", "HOME=", "PATH=/usr/bin:"),
    ],
)
@pytest.mark.parametrize("name", ["fx16", "Fx Sixteen", "FX16"])
@pytest.mark.parametrize("users", ["/c/Users/", "/C/USERS/", "/d/users/"])
def test_gitbash_user_path_after_punctuation_is_masked(sanitizer, prefix, name, users):
    masked, report = sanitizer.sanitize_text(f"{prefix}{users}{name}/proj/a.py")
    assert masked == f"{prefix}{users}{marker('WINDOWS_USER_PATH')}/proj/a.py"
    assert report.mask_counts == {"WINDOWS_USER_PATH": 1}


@pytest.mark.parametrize(
    "text",
    [
        # Over-masking accepted under DEC-021 (ambiguous -> mask more): a "c" directory
        # reached through "./" or "//" inside a longer path is treated as a user path.
        "/srv/app/./c/Users/fx17/a.py",
        "https://api.fixture.example//c/users/fx17",
        "build-/c/users/fx17",
    ],
)
def test_users_segment_after_punctuation_inside_longer_paths_is_masked(sanitizer, text):
    masked, _ = sanitizer.sanitize_text(text)
    assert "fx17" not in masked
    assert marker("WINDOWS_USER_PATH") in masked


@pytest.mark.parametrize(
    "text",
    [
        # Unchanged by FU-005: a letter or digit right before "/c/Users" means the
        # segment is part of a deeper path, not a Git Bash drive root.
        "/srv/app/c/Users/fx18/a.py",
        "web/src/c/users/view.ts",
        "https://cdn.fixture.example/c/users/list?page=2",
        "--- a/c/users/model.py",
        "v2/c/Users/fx18",
    ],
)
def test_users_segment_after_alphanumeric_is_not_a_user_path(sanitizer, text):
    masked, report = sanitizer.sanitize_text(text)
    assert masked == text
    assert report.mask_count == 0


# ---------------------------------------------------------------- FU-006 (S-1)
# Every detector scans the original text, so a user-name span that runs over a following
# key ("token") or drive letter no longer hides that value from the other detectors.
_JWT_LIKE = "eyJ" + "fixturehdr." + "fixturebody." + "fixturesig"  # JWT-shaped, not a JWT


@pytest.mark.parametrize(
    "text, expected",
    [
        (
            "-/c/Users/fixture-sw03 token=SYNTHswallow0003",
            "-/c/Users/{W}={K}",
        ),
        (
            "cd /c/Users/fixture-sw01 && export TOKEN=SYNTHswallow0001",
            "cd /c/Users/{W}={K}",
        ),
        (
            "--prefix=/c/Users/fixture-sw02 --token=SYNTHswallow0002",
            "--prefix=/c/Users/{W}={K}",
        ),
        (
            "home /c/Users/fixture-sw07 password: SYNTHswallow0007",
            "home /c/Users/{W}: {K}",
        ),
    ],
)
def test_user_name_span_does_not_hide_a_following_secret_value(sanitizer, text, expected):
    masked, report = sanitizer.sanitize_text(text)
    W, K = marker("WINDOWS_USER_PATH"), marker("SECRET_KV")
    assert masked == expected.format(W=W, K=K)
    assert report.mask_counts == {"SECRET_KV": 1, "WINDOWS_USER_PATH": 1}


@pytest.mark.parametrize(
    "first, second",
    [
        ("C:\\Users\\fixture-sw05", " D:\\Users\\{n}\\x"),
        ("C:\\Users\\fixture-sw05", " D:/Users/{n}/x"),
        ("C:\\Users\\fixture-sw05", "   d$\\Users\\{n}\\x"),
        ("/c/Users/fixture-sw05", " D:\\Users\\{n}\\x"),
        ("-/c/Users/fixture-sw05", " C:\\Users\\{n}\\x"),
        ("C:\\Users\\Fixture Swallow15", " D:\\Users\\{n}\\x"),
        # Undelimited words (three-word fallback): the third "word" is the next root.
        (
            "C:\\Users\\Fixtureswallowlongfirstwordnineteenaa Fixtureswallowlongsecondword19",
            " D:\\Users\\{n}\\x tail",
        ),
    ],
)
def test_user_name_stops_before_a_following_drive_root(sanitizer, first, second):
    masked, report = sanitizer.sanitize_text(first + second.format(n="fixture-sw06"))
    prefix = first[: first.lower().index("users") + 6]
    w = marker("WINDOWS_USER_PATH")
    assert masked == prefix + w + second.format(n=w)
    assert report.mask_counts == {"WINDOWS_USER_PATH": 2}


@pytest.mark.parametrize(
    "text",
    [
        # A one-letter word that does not start a drive root stays part of the name.
        "C:\\Users\\Fixture D Person\\x",
        "C:\\Users\\Fixture D Person",
        "C:\\Users\\Fixture D:x",  # ':' ends the name as before; "D:x" is no root
    ],
)
def test_one_letter_word_without_a_root_is_still_part_of_the_name(sanitizer, text):
    masked, _ = sanitizer.sanitize_text(text)
    assert "Fixture" not in masked
    assert "Person" not in masked
    assert masked.startswith("C:\\Users\\" + marker("WINDOWS_USER_PATH"))


@pytest.mark.parametrize(
    "text, rest",
    [
        # A root needs a separator after ':' or '$'; without one the letter stays in the
        # name ("X:" ends the name at ':' as before, "X$" is no delimiter at all).
        ("C:\\Users\\Fixture D:x", ":x"),
        ("C:\\Users\\Fixture d$x\\y", "\\y"),
        ("/c/Users/Fixture D$x/y", "/y"),
    ],
)
def test_letter_colon_or_dollar_without_a_separator_is_no_root(sanitizer, text, rest):
    masked, _ = sanitizer.sanitize_text(text)
    assert masked == text[: text.index("Fixture")] + marker("WINDOWS_USER_PATH") + rest


@pytest.mark.parametrize(
    "text, expected",
    [
        # The root starts at the detector's own boundary (no letter or digit before it),
        # so punctuation before it stays in the name span and the next path is found.
        ("C:\\Users\\fixture-sw22...D:\\Users\\fixture-sw23\\x", "C:\\Users\\{W}D:\\Users\\{W}\\x"),
        ("C:\\Users\\fixture-sw22.d$\\Users\\fixture-sw23\\x", "C:\\Users\\{W}d$\\Users\\{W}\\x"),
        ("C:\\Users\\fixture-sw22(D:/Users/fixture-sw23/x", "C:\\Users\\{W}D:/Users/{W}/x"),
        # Undelimited words: the word itself stops before the root.
        (
            "C:\\Users\\Fixtureswallowlongfirstwordnineteenaa Fixtureswallowlongsecondword19"
            ".D:\\Users\\fixture-sw23\\x tail",
            "C:\\Users\\{W}D:\\Users\\{W}\\x tail",
        ),
        # A letter or digit before "X:" is no root: it stays part of the name.
        ("C:\\Users\\fixture-sw22xD:\\Users\\fixture-sw23", "C:\\Users\\{W}:\\Users\\fixture-sw23"),
    ],
)
def test_user_name_stops_before_a_drive_root_after_punctuation(sanitizer, text, expected):
    masked, _ = sanitizer.sanitize_text(text)
    assert masked == expected.format(W=marker("WINDOWS_USER_PATH"))


@pytest.mark.parametrize(
    "text, expected",
    [
        # FU-006 REVISE (SF-1): the name stops only before a following user path root.
        # Any other drive root ("J$\", "Q$/", "J:/", "D:\tmp") is part of the name
        # (ambiguous -> mask more), so a one-letter last word is not left outside.
        ("C:\\Users\\Fixture J$\\Documents", "C:\\Users\\{W}\\Documents"),
        ("/c/Users/Fixture Q$/repo", "/c/Users/{W}/repo"),
        ("C:\\Users\\Fixture J:/x", "C:\\Users\\{W}:/x"),
        ("C:\\Users\\Fixture D:\\tmp\\x", "C:\\Users\\{W}:\\tmp\\x"),
        ("C:\\Users\\Fixture Sw J$\\x", "C:\\Users\\{W}\\x"),
        # "Users" must be followed by a separator to be a user path root.
        ("C:\\Users\\Fixture D:\\Usersfx\\x", "C:\\Users\\{W}:\\Usersfx\\x"),
        # ... and must be "Users", not "User" (FU-009, REV-016 N-2).
        ("C:\\Users\\Fixture J$\\User\\x", "C:\\Users\\{W}\\User\\x"),
        # Undelimited words (three-word fallback): the third word "J$" is no root.
        (
            "C:\\Users\\Fixtureswallowlongfirstwordnineteenaa Fixtureswallowlongsecondword19"
            " J$\\x tail",
            "C:\\Users\\{W}\\x tail",
        ),
    ],
)
def test_user_name_runs_over_a_drive_root_that_starts_no_user_path(sanitizer, text, expected):
    masked, report = sanitizer.sanitize_text(text)
    assert masked == expected.format(W=marker("WINDOWS_USER_PATH"))
    assert report.mask_counts == {"WINDOWS_USER_PATH": 1}


@pytest.mark.parametrize(
    "text, expected",
    [
        # The user path root that stops the name is matched like the detector's own
        # start: any case of "users", one or more '\' (JSON-escaped) or one '/'.
        ("c:\\users\\fixture-sw24 d:\\users\\fixture-sw25\\x", "c:\\users\\{W} d:\\users\\{W}\\x"),
        (
            "C:\\\\Users\\\\fixture-sw24 D:\\\\USERS\\\\fixture-sw25\\\\x",
            "C:\\\\Users\\\\{W} D:\\\\USERS\\\\{W}\\\\x",
        ),
        ("/c/Users/Fixture Sw24 D:/users\\fixture-sw25/x", "/c/Users/{W} D:/users\\{W}/x"),
    ],
)
def test_user_name_stops_before_any_form_of_a_user_path_root(sanitizer, text, expected):
    masked, report = sanitizer.sanitize_text(text)
    assert masked == expected.format(W=marker("WINDOWS_USER_PATH"))
    assert report.mask_counts == {"WINDOWS_USER_PATH": 2}


@pytest.mark.parametrize("letter", ["\u212a", "\u017f", "\u0131", "\u0130"])
def test_user_name_stops_before_a_root_whose_letter_the_detector_start_accepts(sanitizer, letter):
    # FU-009 (REV-016 N-3): the detector start matches its drive letter case-insensitively,
    # which also takes these non-ASCII letters (KELVIN SIGN, long s, dotless i, dotted I).
    # The stop root uses the same letter class, so the next user name is not left over.
    text = f"C:\\Users\\fixture-n3a {letter}:\\Users\\fixture-n3b\\x"
    masked, report = sanitizer.sanitize_text(text)
    w = marker("WINDOWS_USER_PATH")
    assert masked == f"C:\\Users\\{w} {letter}:\\Users\\{w}\\x"
    assert report.mask_counts == {"WINDOWS_USER_PATH": 2}


def _custom(*specs: tuple[DetectorKind, str]) -> Sanitizer:
    return Sanitizer([Detector(kind, re.compile(p)) for kind, p in specs])


def test_every_detector_sees_the_original_text():
    # The second pattern needs the character the first one masks; sequential masking
    # would hide it, so "cd" would be left in the text.
    s = _custom((DetectorKind.EMAIL, "ab"), (DetectorKind.PHONE, "(?<=b)cd"))
    masked, report = s.sanitize_text("xabcdx")
    assert masked == f"x{marker('EMAIL')}{marker('PHONE')}x"
    assert report.mask_counts == {"EMAIL": 1, "PHONE": 1}


def test_overlapping_spans_merge_into_one_marker_of_the_longest_finding():
    # [1,4) [3,7) [6,8) chain into one span [1,8); the longest finding (PHONE) names it.
    s = _custom((DetectorKind.EMAIL, "abc"), (DetectorKind.PHONE, "cdef"), (DetectorKind.RRN, "fg"))
    masked, report = s.sanitize_text("xabcdefgx")
    assert masked == f"x{marker('PHONE')}x"
    assert report.mask_counts == {"PHONE": 1}


@pytest.mark.parametrize(
    "order, kind",
    [
        ((DetectorKind.EMAIL, DetectorKind.PHONE), "EMAIL"),
        ((DetectorKind.PHONE, DetectorKind.EMAIL), "PHONE"),
    ],
)
def test_equal_length_overlap_takes_the_earlier_detector(order, kind):
    s = Sanitizer([Detector(order[0], re.compile("abcd")), Detector(order[1], re.compile("bcde"))])
    masked, report = s.sanitize_text("abcde")
    assert masked == marker(kind)
    assert report.mask_counts == {kind: 1}


def test_touching_spans_stay_separate_markers():
    s = _custom((DetectorKind.EMAIL, "abc"), (DetectorKind.PHONE, "def"))
    masked, report = s.sanitize_text("abcdef")
    assert masked == marker("EMAIL") + marker("PHONE")
    assert report.mask_counts == {"EMAIL": 1, "PHONE": 1}


def test_a_marker_that_makes_text_detectable_is_masked_in_the_next_pass():
    s = _custom((DetectorKind.EMAIL, "ab"), (DetectorKind.PHONE, r"(?<=\])cd"))
    masked, report = s.sanitize_text("abcd")
    assert masked == marker("EMAIL") + marker("PHONE")
    assert report.mask_counts == {"EMAIL": 1, "PHONE": 1}


def test_one_pass_leaves_what_a_marker_makes_detectable_to_the_residual_check():
    s = Sanitizer(
        [
            Detector(DetectorKind.EMAIL, re.compile("ab")),
            Detector(DetectorKind.PHONE, re.compile(r"(?<=\])cd")),
        ],
        max_passes=1,
    )
    masked, report = s.sanitize_text("abcd")
    assert masked == marker("EMAIL") + "cd"
    assert [f.kind for f in s.detect(masked)] == [DetectorKind.PHONE]
    assert report.mask_counts == {"EMAIL": 1}


def test_passes_stop_at_max_passes_and_leave_the_rest_to_the_residual_check():
    # Each pass after the first finds only the "x" right after the newest marker.
    s = _custom((DetectorKind.EMAIL, "ab"), (DetectorKind.PHONE, r"(?<=\])x"))
    masked, report = s.sanitize_text("ab" + "x" * 6)
    assert MAX_PASSES == 3
    assert masked == marker("EMAIL") + marker("PHONE") * 2 + "x" * 4
    assert report.mask_counts == {"EMAIL": 1, "PHONE": 2}
    assert s.detect(masked)


def test_a_span_over_part_of_a_marker_takes_the_whole_marker():
    # Pass 2 finds "]tail", which starts inside the EMAIL marker: the marker is taken
    # into the span whole (never cut) and, absorbed, no longer counts.
    s = _custom((DetectorKind.EMAIL, "SECRETX"), (DetectorKind.SECRET_KV, r"\]tail"))
    masked, report = s.sanitize_text("SECRETXtail")
    assert masked == marker("SECRET_KV")
    assert report.mask_counts == {"SECRET_KV": 1}


def test_marker_only_spans_are_left_alone():
    s = _custom((DetectorKind.EMAIL, "q@c"))
    text = "[MASKED:PHONE] q@c [MASKED:RRN]"
    masked, report = s.sanitize_text(text)
    assert masked == f"[MASKED:PHONE] {marker('EMAIL')} [MASKED:RRN]"
    assert report.mask_counts == {"EMAIL": 1}


@pytest.mark.parametrize("passes", [0, -1, True, 1.0, "3"])
def test_max_passes_must_be_a_positive_integer(passes):
    with pytest.raises(SanitizerConfigError):
        Sanitizer(BUILTIN_DETECTORS, max_passes=passes)


def test_marker_label_read_as_a_key_is_masked_by_the_next_pass(sanitizer):
    # Pass 1 writes "...=[MASKED:SECRET_KV] :: x"; the label then reads as a key with
    # the value ":". Pass 2 masks it, so nothing is left for the residual check.
    masked, report = sanitizer.sanitize_text("-/c/Users/fixture-sw03 token=SYNTHswallow0003 :: x")
    W, K = marker("WINDOWS_USER_PATH"), marker("SECRET_KV")
    assert masked == f"-/c/Users/{W}={K} :{K} x"
    assert sanitizer.detect(masked) == []
    assert report.mask_counts == {"SECRET_KV": 2, "WINDOWS_USER_PATH": 1}


# Each name takes the next path's leading word ("a", "9"); the marker then puts a ']'
# before the next root, which is only a user path from the next pass on (fuzz set: the
# one text that needed MAX_PASSES).
_CHAIN = ["/mnt/c/Users/Fxa One) a", "/C/USERS/Fxb Two) 9", "/c/Users/fxc3) 7", "/d/users/fxd4)"]


def test_a_chain_of_three_user_paths_is_masked_in_max_passes(sanitizer):
    text = "".join(_CHAIN[:3])
    masked, report = sanitizer.sanitize_text(text)
    w = marker("WINDOWS_USER_PATH")
    assert masked == f"/mnt/c/Users/{w}/C/USERS/{w}/c/Users/{w}"
    assert sanitizer.detect(masked) == []
    assert report.mask_counts == {"WINDOWS_USER_PATH": 3}
    masked2, _ = Sanitizer(BUILTIN_DETECTORS, max_passes=MAX_PASSES - 1).sanitize_text(text)
    assert "fxc3" in masked2 and sanitizer.detect(masked2)


def test_a_longer_chain_is_left_to_the_residual_check(sanitizer):
    masked, _ = sanitizer.sanitize_text("".join(_CHAIN))
    assert "fxd4" in masked
    assert [f.kind for f in sanitizer.detect(masked)] == [DetectorKind.WINDOWS_USER_PATH]


def test_userinfo_password_shaped_like_an_email_stays_url_credentials(sanitizer):
    # Every detector scans the original text, so EMAIL itself must not take the
    # password of scheme://user:pass@host (the host stays readable).
    for text in (
        "postgresql://u1:fixture-pw-01@db.internal.example:5432/app",
        "redis://:fixture-pw-02@cache.internal.example",
        "smtp://u:p@ss-fixture-03@mail.internal.example/x",
        "url=https:\\/\\/u:fixture-pw-04@api.internal.example",
    ):
        masked, report = sanitizer.sanitize_text(text)
        assert report.mask_counts == {"URL_CREDENTIALS": 1}, text
        assert "internal.example" in masked and "fixture-pw" not in masked, text
    # An email after a URL without userinfo, or after whitespace, is still an email.
    for text in ("https://x.example/a mail fx@corp.example", "ftp://u:p fx@corp.example"):
        masked, report = sanitizer.sanitize_text(text)
        assert report.mask_counts.get("EMAIL") == 1, text
        assert "corp.example" not in masked, text


def test_email_after_a_url_with_userinfo_is_found_in_the_same_pass():
    # FU-006 REVISE (N1): only the '@' that ends the userinfo is excluded from EMAIL, not
    # every email near a URL_CREDENTIALS match. One pass (the output re-scan setting)
    # must mask both; a later pass would hide a wider exclusion in the input path.
    one_pass = Sanitizer(BUILTIN_DETECTORS, max_passes=1)
    text = "postgresql://u1:fixture-pw-n1@db.internal.example/app owner fixture.n1@corp.example"
    masked, report = one_pass.sanitize_text(text)
    assert masked == (
        f"postgresql://{marker('URL_CREDENTIALS')}@db.internal.example/app owner {marker('EMAIL')}"
    )
    assert report.mask_counts == {"URL_CREDENTIALS": 1, "EMAIL": 1}


def test_marker_touching_a_next_pass_span_is_still_counted(sanitizer):
    # FU-006 REVISE (N2): the PHONE marker only touches the user name found in pass 2
    # (after "]" opens the Git Bash path), so it is kept and counted, not absorbed.
    text = "fixture.n2@corp-fixture.io/c/Users/fixture-n2+82 10 1234 5678"
    masked, report = sanitizer.sanitize_text(text)
    assert masked == (f"{marker('EMAIL')}/c/Users/{marker('WINDOWS_USER_PATH')}{marker('PHONE')}")
    assert report.mask_counts == {"EMAIL": 1, "PHONE": 1, "WINDOWS_USER_PATH": 1}


def test_token_value_of_a_secret_key_takes_the_token_kind_on_a_tie(sanitizer):
    masked, report = sanitizer.sanitize_text(f"token={_JWT_LIKE}")
    assert masked == f"token={marker('JWT')}"
    assert report.mask_counts == {"JWT": 1}


def test_quoted_secret_value_around_a_token_takes_the_secret_kv_kind(sanitizer):
    masked, report = sanitizer.sanitize_text(f'token="{_JWT_LIKE} more"')
    assert masked == f'token="{marker("SECRET_KV")}"'
    assert report.mask_counts == {"SECRET_KV": 1}


# ---------------------------------------------------------------- FU-010 (BL-011)
# A token right after '-' or '_' ("x-ghp_...", "run -ghp_...", "x_ghp_...") was not found:
# the start boundary blocked every token character, so the token was sent as it is.
# Before a token prefix only an ASCII letter or digit now blocks the start. Synthetic
# values only (FAKE filler, SYNTH JWT segments).
_FU10_JWT = "eyJ" + "SYNTHfu10hdr." + "SYNTHfu10body." + "SYNTHfu10sig"  # JWT-shaped
FU010_TOKENS = {
    "ghp": (DetectorKind.GITHUB_TOKEN, expand("{{FAKE:ghp_:36}}")),
    "gho": (DetectorKind.GITHUB_TOKEN, expand("{{FAKE:gho_:36}}")),
    "ghu": (DetectorKind.GITHUB_TOKEN, expand("{{FAKE:ghu_:36}}")),
    "ghs": (DetectorKind.GITHUB_TOKEN, expand("{{FAKE:ghs_:36}}")),
    "ghr": (DetectorKind.GITHUB_TOKEN, expand("{{FAKE:ghr_:36}}")),
    "github-pat": (DetectorKind.GITHUB_TOKEN, expand("{{FAKE:github_pat_:82}}")),
    "jwt": (DetectorKind.JWT, _FU10_JWT),
    "sk": (DetectorKind.API_TOKEN, expand("{{FAKE:sk-ant-:40}}")),
    "akia": (DetectorKind.API_TOKEN, expand("{{FAKE:AKIA:16}}")),
    "asia": (DetectorKind.API_TOKEN, expand("{{FAKE:ASIA:16}}")),
    "aiza": (DetectorKind.API_TOKEN, expand("{{FAKE:AIza:35}}")),
    "xoxb": (DetectorKind.API_TOKEN, expand("{{FAKE:xoxb-:24}}")),
    "glpat": (DetectorKind.API_TOKEN, expand("{{FAKE:glpat-:20}}")),
}
FU010_PREFIXES = ["-", "_", "--", "__", "=-", "x-", "x_", "run -", "-_", "_-", "a.b-", "키_"]


@pytest.mark.parametrize("prefix", FU010_PREFIXES)
@pytest.mark.parametrize("name", sorted(FU010_TOKENS))
@pytest.mark.parametrize("passes", [MAX_PASSES, 1], ids=["input", "one-pass"])
def test_token_right_after_a_dash_or_underscore_is_masked(passes, name, prefix):
    """FU-010: input (3 passes) and the output re-scan setting (1 pass)."""
    kind, token = FU010_TOKENS[name]
    text = f"{prefix}{token} end"
    masked, report = Sanitizer(BUILTIN_DETECTORS, max_passes=passes).sanitize_text(text)
    assert masked == f"{prefix}{marker(kind)} end"
    assert token not in masked
    assert report.mask_counts == {kind.value: 1}


@pytest.mark.parametrize("name", sorted(FU010_TOKENS))
def test_tokens_after_dashes_and_underscores_along_a_line_are_each_masked(sanitizer, name):
    kind, token = FU010_TOKENS[name]
    text = f"git x-{token} | run -{token} --{token}; cfg_{token}, -{token}."
    masked, report = sanitizer.sanitize_text(text)
    k = marker(kind)
    assert masked == f"git x-{k} | run -{k} --{k}; cfg_{k}, -{k}."
    assert report.mask_counts == {kind.value: 5}


@pytest.mark.parametrize(
    "text",
    [
        # FU-010 ④: a token prefix inside an identifier, or too short for the token
        # format, is no token (no change in false positives for these shapes).
        "test_ghp_case passed; run-ghp_fix and my_github_pat_v2",
        "x-eyJab y_eyJabc.d -eyJab.cd z_eyJa.b.c",
        "run-sk-short --sk-flag task-sk-x1 disk-usage risk-sk-9",
        "Accept-Language: en-US,sk-SK;q=0.9",
        "flask-sqlalchemy pre-commit-hooks x_AKIA_y -ASIA1 my-AIza-key -xoxb- -glpat-x",
        # A letter or digit right before the prefix still blocks the start, as before.
        "xghp_short 9eyJab.cd.ef",
    ],
)
def test_token_prefixes_inside_identifiers_or_too_short_are_not_masked(sanitizer, text):
    assert sanitizer.detect(text) == []


@pytest.mark.parametrize(
    "text, expected, counts",
    [
        # FU-010 ④: a token after '-'/'_' that another detector already masked keeps
        # the same marker (the longer span names it, DEC-031).
        ("token=x-{T}", "token={K}", {"SECRET_KV": 1}),
        ('token="x-{T} more"', 'token="{K}"', {"SECRET_KV": 1}),
        ("password: run_{T}", "password: {K}", {"SECRET_KV": 1}),
        (
            "https://u1:x-{T}@git.internal.example/r",
            "https://{U}@git.internal.example/r",
            {"URL_CREDENTIALS": 1},
        ),
        ("Authorization: token -{T}", "Authorization: {A}", {"AUTH_HEADER": 1}),
        ("C:\\Users\\x_{T}\\a.py", "C:\\Users\\{W}\\a.py", {"WINDOWS_USER_PATH": 1}),
    ],
)
def test_token_after_a_dash_inside_another_finding_keeps_that_marker(
    sanitizer, text, expected, counts
):
    token = expand("{{FAKE:ghp_:36}}")
    masked, report = sanitizer.sanitize_text(text.format(T=token))
    assert masked == expected.format(
        K=marker("SECRET_KV"),
        U=marker("URL_CREDENTIALS"),
        A=marker("AUTH_HEADER"),
        W=marker("WINDOWS_USER_PATH"),
    )
    assert token not in masked
    assert report.mask_counts == counts


@pytest.mark.parametrize(
    "text, expected, counts",
    [
        (
            "run -{G}: /c/Users/fixture-lc1/a.py",
            "run -{T}: {K}",
            {"GITHUB_TOKEN": 1, "SECRET_KV": 1},
        ),
        ("x_{G}=C:\\Users\\fixture-lc2", "x_{T}={K}", {"GITHUB_TOKEN": 1, "SECRET_KV": 1}),
        (
            "run -{G}5/c/Users/fixture-lc4/a.py",
            "run -{T}/c/Users/{W}/a.py",
            {"GITHUB_TOKEN": 1, "WINDOWS_USER_PATH": 1},
        ),
    ],
)
def test_token_label_before_a_separator_is_masked_on_input(sanitizer, text, expected, counts):
    """FU-010: the label chain (and the user path a marker starts) that rejects such an
    answer on output (one pass) is masked by the input passes; nothing is left for the
    residual check."""
    token = expand("{{FAKE:ghp_:36}}")
    masked, report = sanitizer.sanitize_text(text.format(G=token))
    assert masked == expected.format(
        T=marker("GITHUB_TOKEN"), K=marker("SECRET_KV"), W=marker("WINDOWS_USER_PATH")
    )
    assert token not in masked and "fixture-lc" not in masked
    assert sanitizer.detect(masked) == []
    assert report.mask_counts == counts


@pytest.mark.parametrize("passes", [MAX_PASSES, 1], ids=["input", "one-pass"])
def test_jwt_start_after_a_dash_does_not_drop_a_later_jwt_match(passes):
    """FU-010: a start at the first "eyJ" would end before "SYNTHd4", which the match
    at "eyJSb2" (after '.') masks; the old pattern stays and the new start only adds."""
    text = "x-eyJSa1.eyJSb2.eyJSc3.SYNTHd4 end"
    masked, report = Sanitizer(BUILTIN_DETECTORS, max_passes=passes).sanitize_text(text)
    assert masked == f"x-{marker('JWT')} end"
    assert report.mask_counts == {"JWT": 1}


@pytest.mark.parametrize("unit", ["-eyJ", "_eyJ", "-eyJa"])
def test_jwt_detector_scans_a_token_run_once(unit):
    """FU-010: linear, not only under the 2.0 s pack limit. Measured at 12,000 chars:
    about 0.3 ms; a start at every "-eyJ", or a seek that backtracks to the next "eyJ",
    rescans the run (quadratic, about 37 ms), which the pack limit does not catch."""
    import time

    jwt = next(d for d in BUILTIN_DETECTORS if d.kind is DetectorKind.JWT)
    text = unit * (12000 // len(unit))
    best = float("inf")
    for _ in range(3):
        start = time.perf_counter()
        assert jwt.find(text) == []
        best = min(best, time.perf_counter() - start)
    assert best < 0.01


def test_jwt_after_a_dash_inside_a_longer_token_run_is_found_once(sanitizer):
    """FU-010: the JWT start skips to the first "eyJ" of a token run that no letter or
    digit precedes; a later "eyJ" in the same run is never a new start (linear time)."""
    text = f"id-x-{_FU10_JWT}-eyJtail other_eyJ{_FU10_JWT[3:]}"
    masked, report = sanitizer.sanitize_text(text)
    assert masked == f"id-x-{marker('JWT')} other_{marker('JWT')}"
    assert report.mask_counts == {"JWT": 2}


ADVERSARIAL = {
    "repeated-keyword-token": "x_token_" * 1500,
    "underscore-run": "a_" * 6000,
    "scheme-without-at": "s://" + "a:" * 6000,
    "many-schemes": "a://b:c" * 1700,
    "email-local-without-at": "a." * 6000,
    "email-long-domain": "a@" + "b." * 6000,
    "users-path-spaces": "C:\\Users\\" + "a " * 6000,
    "digits": "0" * 12000,
    "phone-like": "+1 " + "12 " * 4000,
    "jwt-prefix": "eyJ" + "a" * 12000,
    "bearer-repeated": "Bearer " * 1700,
    "kv-without-value": "password=" * 1300,
    "backslashes": "\\" * 12000,
    "url-many-at": "a://b:" + "c@" * 6000,
    "token-colon-repeated": "token: " * 1700,
    "unterminated-quotes": 'password="' * 1300,
    "escaped-quote-run": 'password=\\"' + "\\\\" * 6000,
    "authorization-repeated": "Authorization: " * 800,
    "authorization-key-run-no-colon": 'x_authorization"' * 750,
    "authorization-bracket-run": "headers[Authorization]" * 550,
    "authorization-assign-run": "A=authorization=" * 750,
    "users-path-no-delimiter": "C:\\Users\\" + "word " * 2400,
    "users-path-repeated": "C:\\Users\\a b " * 750,
    "phone-prefix-run": "tel" * 4000,
    "hex-digit-run": "ab0212345678" * 1000,
    "authorization-tuple-comma-run": "'authorization', " * 700,
    "authorization-tuple-comma-newlines": "('authorization'," + "\n" * 12000,
    "phone-dot-prefix-run": "Tel." * 3000,
    "gitbash-dash-path-repeated": "-/c/Users/" * 1200,
    "gitbash-dot-path-spaced-names": "./c/Users/a b " * 850,
    "gitbash-slash-run": "/" * 6000 + "c/Users/" + "word " * 1200,
    "gitbash-dash-path-no-delimiter": "-/c/Users/" + "word " * 2400,
    # FU-006: drive-root lookahead in the name group, and the span merge.
    "users-path-one-letter-words": "C:\\Users\\" + "a D " * 3000,
    "users-path-space-runs-before-letter": "C:\\Users\\a" + (" " * 60 + "D") * 195,
    "users-path-chained-drive-roots": "C:\\Users\\a D:\\Users\\b " * 500,
    "users-path-roots-without-separator": "C:\\Users\\a" + " D:x D$y" * 1500,
    "users-path-then-key": "/c/Users/a b token=" * 630,
    "overlapping-spans-in-one-line": "Authorization: token " + "q@c.example token=x " * 590,
    "secret-kv-around-tokens": 'token="' + (_JWT_LIKE + " ") * 300 + '"',
    # FU-009: the bare value that stops before a following secret key.
    "secret-kv-bare-chain-of-keys": "password=" + "a.token=" * 1500,
    "secret-kv-bare-keys-without-separator": "password=x" + "|token" * 2000,
    "secret-kv-bare-keyword-runs-before-pipe": "password=" + ("|" + "token" * 9) * 260,
    "secret-kv-bare-dotted-run-then-colon": "password=" + "x." * 6000 + "token:",
    "secret-kv-bare-quoted-chain": 'password=a.token: "' * 600,
    "secret-kv-bare-equals-run": "token=" * 2000,
    # The stop is tried only at a key boundary; tried at every position of a key run
    # (or after every '_'), these took 15 s and 7 s.
    "secret-kv-bare-long-key-char-run": "password=" + "a" * 11990,
    "secret-kv-bare-underscore-run": "password=" + "a_" * 5995,
    # FU-009 REVISE (REV-018 N-2): the marker-shape check reads one upper-case run after
    # "[MASKED:"; a nested quantifier there was exponential on an unclosed run.
    "secret-kv-masked-prefix-upper-run": "password=x[MASKED:" + "A" * 11982,
    # FU-010: token starts after '-' and '_'. A JWT start inside a token run that rescans
    # the run to its end was quadratic.
    "token-prefix-dash-jwt-run": "-eyJ" * 3000,
    "token-prefix-underscore-jwt-run": "_eyJ" * 3000,
    "token-prefix-jwt-run-then-dot": "x" + "-eyJa" * 2399 + ".",
    "token-prefix-jwt-dotted-segments": "-eyJab." * 1714,
    "token-prefix-dash-github-run": "-ghp_" * 2400,
    "token-prefix-underscore-github-pat-run": "_github_pat_" * 1000,
    "token-prefix-dash-sk-run": "-sk-" * 3000,
    "token-prefix-dash-underscore-run": "-_" * 6000,
    "token-prefix-short-tokens-run": "-ghp_" + "A" * 29 + "-sk-" + "a" * 19 + "_eyJa." * 1990,
}


@pytest.mark.parametrize("name", sorted(ADVERSARIAL))
def test_detectors_stay_fast_on_pack_sized_adversarial_input(sanitizer, name):
    """Pack size cap is 12,000 chars (AC-019); no detector may backtrack super-linearly."""
    import time

    text = ADVERSARIAL[name]
    start = time.perf_counter()
    masked, _ = sanitizer.sanitize_text(text)
    sanitizer.detect(masked)
    assert time.perf_counter() - start < 2.0
