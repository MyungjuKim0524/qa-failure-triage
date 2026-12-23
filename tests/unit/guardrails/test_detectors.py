"""Detector and Sanitizer unit tests (PRIV-001)."""

import json

import pytest
from guardrail_corpus import PACK_DIR, expand

from qa_agent.domain.models import EvidencePack
from qa_agent.guardrails.detectors import (
    BUILTIN_DETECTORS,
    SECRET_MIN_LENGTH,
    DetectorKind,
    Finding,
    build_detectors,
    marker,
)
from qa_agent.guardrails.sanitizer import Sanitizer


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


# FU-005: a Git Bash user path (/c/Users/<name>) starts at any non-alphanumeric
# character, like the drive-letter form. The punctuation that used to be excluded
# ('-', '.', '/', '_') begins a user path in practice: diff removed lines, relative
# "./" and "../", Docker "-v //c/Users/..." and "file:///c/Users/...".
@pytest.mark.parametrize(
    "prefix",
    ["-", ".", "..", "/", "_", "--- ", "@@ -1 +1 @@\n-", "x-", "x.", "x_", '"-', "'.", "(-"],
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
