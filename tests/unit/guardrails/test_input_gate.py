"""AC-035 (residual finding -> no HTTP call, BLOCKED_BY_GUARDRAIL) and
AC-037 (transmission audit: hash, size, mask counts, release; no body)."""

import hashlib
import json

import httpx
import pytest
from guardrail_corpus import CONFIG_PATH

from qa_agent.domain.models import AnalysisOutcome, EvidencePack
from qa_agent.guardrails.detectors import BUILTIN_DETECTORS, DetectorKind
from qa_agent.guardrails.input_gate import (
    AUDIT_FIELDS,
    JsonlAuditLog,
    TransmissionAudit,
    guarded_send,
)
from qa_agent.guardrails.sanitizer import Sanitizer, SanitizeReport

RELEASE = "qa-failure-triage-v0.1-fixture"
ENV_KEY = "fixture-env-api-key-0099"
ENVIRON = {"QA_BEMYAGENT_API_KEY": ENV_KEY}
FIXED_TIME = "2026-12-21T00:00:00+00:00"


class CountingTransport:
    """httpx.MockTransport that counts every request that reaches the wire."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={"ok": True})

    def send(self, payload: str) -> httpx.Response:
        with httpx.Client(transport=self.transport) as client:
            return client.post(
                "https://agent.fixture.invalid/agent/v1/run",
                json={"input_value": payload, "input_type": "chat", "output_type": "chat"},
            )


class NoopSanitizer(Sanitizer):
    """Simulates a sanitizer that missed a value: masks nothing, real residual check."""

    def sanitize_pack(self, pack: EvidencePack) -> tuple[EvidencePack, SanitizeReport]:
        return pack, SanitizeReport()


class BlindSanitizer(NoopSanitizer):
    """Masks nothing and claims its own detection finds nothing."""

    def detect(self, text: str) -> list:
        return []


class _NotAPack:
    """Duck-typed stand-in: clean JSON, but outside the pack contract (extra field)."""

    def model_dump_json(self) -> str:
        return json.dumps({"pack_version": "1", "raw_log": "full unfiltered log"})


class WrongTypeSanitizer(Sanitizer):
    def sanitize_pack(self, pack: EvidencePack):
        return _NotAPack(), SanitizeReport()


class ExplodingSanitizer(Sanitizer):
    def sanitize_pack(self, pack: EvidencePack) -> tuple[EvidencePack, SanitizeReport]:
        raise RuntimeError("boom with qa.lead@corp.example inside")


def _dirty(pack: EvidencePack) -> EvidencePack:
    data = pack.model_dump(mode="json")
    data["evidence"][0]["text"] += " notify qa.lead@corp.example; password=fixture-pass-21"
    return EvidencePack.model_validate(data)


def _run(pack, sanitizer, tmp_path, *, config=CONFIG_PATH, environ=None):
    transport = CountingTransport()
    log = JsonlAuditLog(tmp_path / "logs" / "transmission-audit.jsonl")
    result = guarded_send(
        pack,
        sanitizer=sanitizer,
        sanitizer_config=config,
        environ=ENVIRON if environ is None else environ,
        destination_release=RELEASE,
        send=transport.send,
        audit=log,
        clock=lambda: FIXED_TIME,
    )
    lines = log.path.read_text(encoding="utf-8").splitlines()
    return result, transport, lines


# ------------------------------------------------------------------ AC-035
def test_residual_finding_blocks_with_zero_http_calls(pack01, tmp_path):
    result, transport, lines = _run(_dirty(pack01), NoopSanitizer.from_secret_values(), tmp_path)
    assert transport.requests == []
    assert result.outcome is AnalysisOutcome.BLOCKED_BY_GUARDRAIL
    assert result.blocked and result.response is None
    assert result.audit.decision == "BLOCKED_BY_GUARDRAIL"
    assert result.audit.residual_kinds == {"EMAIL": 1, "SECRET_KV": 1}
    assert len(lines) == 1


def test_sanitizer_error_fails_closed_with_zero_http_calls(pack01, tmp_path):
    result, transport, lines = _run(pack01, ExplodingSanitizer.from_secret_values(), tmp_path)
    assert transport.requests == []
    assert result.outcome is AnalysisOutcome.BLOCKED_BY_GUARDRAIL
    assert result.audit.residual_kinds == {"SANITIZER_ERROR": 1}
    assert "qa.lead@corp.example" not in lines[0]


def test_audit_failure_prevents_sending(pack01):
    transport = CountingTransport()

    def broken_sink(record: TransmissionAudit) -> None:
        raise OSError("disk full")

    with pytest.raises(OSError):
        guarded_send(
            pack01,
            sanitizer=Sanitizer.from_secret_values(),
            sanitizer_config=CONFIG_PATH,
            environ=ENVIRON,
            destination_release=RELEASE,
            send=transport.send,
            audit=broken_sink,
        )
    assert transport.requests == []


def test_release_is_required(pack01):
    transport = CountingTransport()
    with pytest.raises(ValueError):
        guarded_send(
            pack01,
            sanitizer=Sanitizer.from_secret_values(),
            sanitizer_config=CONFIG_PATH,
            environ=ENVIRON,
            destination_release="",
            send=transport.send,
            audit=lambda r: None,
        )
    assert transport.requests == []


def test_clean_after_masking_sends_exactly_once_without_secrets(pack01, tmp_path):
    result, transport, _ = _run(_dirty(pack01), Sanitizer.from_secret_values(), tmp_path)
    assert len(transport.requests) == 1
    assert result.outcome is None and not result.blocked
    assert result.response.status_code == 200
    wire = transport.requests[0].content.decode("utf-8")
    assert "qa.lead@corp.example" not in wire
    assert "fixture-pass-21" not in wire
    assert "[MASKED:EMAIL]" in wire


# --------------------------------------- residual check is not injectable (review #5)
def test_blind_sanitizer_cannot_disable_residual_check(pack01, tmp_path):
    result, transport, _ = _run(_dirty(pack01), BlindSanitizer.from_secret_values(), tmp_path)
    assert transport.requests == []
    assert result.blocked
    assert result.audit.residual_kinds == {"EMAIL": 1, "SECRET_KV": 1}


def test_sanitizer_without_env_detector_is_caught_by_gate_env_detector(pack01, tmp_path):
    data = pack01.model_dump(mode="json")
    data["evidence"][0]["text"] += f" key={ENV_KEY}"
    pack = EvidencePack.model_validate(data)
    weak = Sanitizer(BUILTIN_DETECTORS)  # no secret-env detector
    result, transport, _ = _run(pack, weak, tmp_path)
    assert transport.requests == []
    assert result.blocked
    assert result.audit.residual_kinds["SECRET_ENV_VALUE"] == 1


def test_sanitizer_with_subset_of_detectors_is_caught(pack01, tmp_path):
    only_jwt = Sanitizer([d for d in BUILTIN_DETECTORS if d.kind is DetectorKind.JWT])
    result, transport, _ = _run(_dirty(pack01), only_jwt, tmp_path)
    assert transport.requests == []
    assert result.audit.residual_kinds == {"EMAIL": 1, "SECRET_KV": 1}


def test_sanitizer_returning_wrong_type_fails_closed(pack01, tmp_path):
    result, transport, _ = _run(pack01, WrongTypeSanitizer.from_secret_values(), tmp_path)
    assert transport.requests == []
    assert result.audit.residual_kinds == {"SANITIZER_ERROR": 1}


def test_invalid_config_fails_closed(pack01, tmp_path):
    bad = tmp_path / "sanitizer.toml"
    bad.write_text("version = true\n", encoding="utf-8")
    result, transport, _ = _run(pack01, Sanitizer.from_secret_values(), tmp_path, config=bad)
    assert transport.requests == []
    assert result.audit.residual_kinds == {"SANITIZER_ERROR": 1}


def test_residual_check_sees_strings_decoded_from_the_sent_payload(pack01, tmp_path):
    # Quote- and line-scoped values that are JSON-escaped in the payload text.
    data = pack01.model_dump(mode="json")
    data["evidence"][0]["text"] += ' {"password": "fixture pass, phrase"}\nAuthorization: token x1'
    pack = EvidencePack.model_validate(data)
    result, transport, _ = _run(pack, Sanitizer.from_config(CONFIG_PATH, ENVIRON), tmp_path)
    assert len(transport.requests) == 1 and result.audit.residual_count == 0
    wire = transport.requests[0].content.decode("utf-8")
    assert "fixture pass" not in wire and "phrase" not in wire and "token x1" not in wire


def _with_gitbash_paths(pack: EvidencePack) -> EvidencePack:
    # FU-005: diff removed line and "./" relative Git Bash user paths.
    data = pack.model_dump(mode="json")
    data["evidence"][0]["text"] += (
        "\n@@ -1,2 +1,2 @@\n-/c/Users/fixture-gb16/proj/a.py\n+./c/Users/fixture-gb17/proj/a.py"
    )
    return EvidencePack.model_validate(data)


def test_gitbash_user_paths_after_dash_or_dot_are_residual_findings(pack01, tmp_path):
    result, transport, _ = _run(
        _with_gitbash_paths(pack01), NoopSanitizer.from_secret_values(), tmp_path
    )
    assert transport.requests == []
    assert result.outcome is AnalysisOutcome.BLOCKED_BY_GUARDRAIL
    assert result.audit.residual_kinds == {"WINDOWS_USER_PATH": 2}


def test_gitbash_user_paths_after_dash_or_dot_are_masked_before_sending(pack01, tmp_path):
    sanitizer = Sanitizer.from_config(CONFIG_PATH, ENVIRON)
    result, transport, _ = _run(_with_gitbash_paths(pack01), sanitizer, tmp_path)
    assert len(transport.requests) == 1 and result.audit.residual_count == 0
    assert result.audit.mask_counts == {"WINDOWS_USER_PATH": 2}
    wire = transport.requests[0].content.decode("utf-8")
    assert "fixture-gb16" not in wire and "fixture-gb17" not in wire


# FU-006 (S-1): a user name that runs over a following secret key or drive letter.
SWALLOW_LINES = {
    "space-export": (
        "cd /c/Users/fixture-sw01 && export TOKEN=SYNTHswallow0001",
        ["fixture-sw01", "SYNTHswallow0001"],
    ),
    "prefix-eq": (
        "--prefix=/c/Users/fixture-sw02 --token=SYNTHswallow0002",
        ["fixture-sw02", "SYNTHswallow0002"],
    ),
    "dash-token": (
        "-/c/Users/fixture-sw03 token=SYNTHswallow0003",
        ["fixture-sw03", "SYNTHswallow0003"],
    ),
    "dot-export": (
        "cd ./c/Users/fixture-sw04 && export TOKEN=SYNTHswallow0004",
        ["fixture-sw04", "SYNTHswallow0004"],
    ),
    "drive-drive": (
        "C:\\Users\\fixture-sw05 D:\\Users\\fixture-sw06\\x",
        ["fixture-sw05", "fixture-sw06"],
    ),
}


@pytest.mark.parametrize("label", sorted(SWALLOW_LINES))
def test_value_after_a_user_name_never_reaches_the_wire(pack01, tmp_path, label):
    line, values = SWALLOW_LINES[label]
    data = pack01.model_dump(mode="json")
    data["evidence"][0]["text"] += "\n" + line
    pack = EvidencePack.model_validate(data)
    result, transport, _ = _run(pack, Sanitizer.from_config(CONFIG_PATH, ENVIRON), tmp_path)
    assert len(transport.requests) == 1 and result.audit.residual_count == 0
    wire = transport.requests[0].content.decode("utf-8")
    for value in values:
        assert value not in wire, (label, value)
    assert result.audit.mask_count == 2


# FU-009 (BL-009): a bare value that ran over the next secret key hid that key's value.
BARE_VALUE_LINES = {
    "dot-key-colon-quoted": 'password=SYNTHfu9gwA01.token: "SYNTHfu9gwB01"',
    "paren-key-single-quoted": "API_KEY=SYNTHfu9gwA02)token='SYNTHfu9gwB02'",
    "pipe-key-quoted-with-space": 'user=bob|password=SYNTHfu9gwA03|token="SYNTHfu9gwB03 x"',
    "dot-key-equals-quoted": 'password=SYNTHfu9gwA04.token="SYNTHfu9gwB04"',
    "dash-key-colon-quoted": 'password=SYNTHfu9gwA05-token: "SYNTHfu9gwB05"',
}


@pytest.mark.parametrize("label", sorted(BARE_VALUE_LINES))
def test_value_after_a_bare_secret_value_never_reaches_the_wire(pack01, tmp_path, label):
    line = BARE_VALUE_LINES[label]
    n = line.split("SYNTHfu9gwA", 1)[1][:2]
    data = pack01.model_dump(mode="json")
    data["evidence"][0]["text"] += "\n" + line
    pack = EvidencePack.model_validate(data)
    result, transport, _ = _run(pack, Sanitizer.from_config(CONFIG_PATH, ENVIRON), tmp_path)
    assert len(transport.requests) == 1 and result.audit.residual_count == 0
    wire = transport.requests[0].content.decode("utf-8")
    for value in (f"SYNTHfu9gwA{n}", f"SYNTHfu9gwB{n}"):
        assert value not in wire, (label, value)
    assert result.audit.mask_counts == {"SECRET_KV": 2}


# FU-010 (BL-011): a token right after '-' or '_' was sent as it is. Synthetic values.
_FU10_GH = "ghp_" + "SYNTHfu10gw" * 3 + "XYZ"
_FU10_PAT = "github_pat_" + "SYNTHfu10gwPAT" * 4
_FU10_JWT = "eyJ" + "SYNTHfu10gwH." + "SYNTHfu10gwB." + "SYNTHfu10gwS"
_FU10_SK = "sk-" + "SYNTHfu10gwSK" * 2
TOKEN_BOUNDARY_LINES = {
    "dash": (f"remote: rejected x-{_FU10_GH}", _FU10_GH, "GITHUB_TOKEN"),
    "option-dash": (f"run -{_FU10_GH} --verbose", _FU10_GH, "GITHUB_TOKEN"),
    "underscore": (f"cache x_{_FU10_GH}", _FU10_GH, "GITHUB_TOKEN"),
    "double-dash-pat": (f"gh auth --{_FU10_PAT}", _FU10_PAT, "GITHUB_TOKEN"),
    "equals-dash-pat": (f"ARGS=-{_FU10_PAT}", _FU10_PAT, "GITHUB_TOKEN"),
    "jwt-dash": (f"cookie x-{_FU10_JWT} expired", _FU10_JWT, "JWT"),
    "jwt-underscore": (f"id_{_FU10_JWT}", _FU10_JWT, "JWT"),
    "api-dash": (f"llm x-{_FU10_SK}", _FU10_SK, "API_TOKEN"),
    "api-underscore": (f"llm cfg_{_FU10_SK}", _FU10_SK, "API_TOKEN"),
}


@pytest.mark.parametrize("label", sorted(TOKEN_BOUNDARY_LINES))
def test_token_after_a_dash_or_underscore_never_reaches_the_wire(pack01, tmp_path, label):
    line, token, kind = TOKEN_BOUNDARY_LINES[label]
    data = pack01.model_dump(mode="json")
    data["evidence"][0]["text"] += "\n" + line
    pack = EvidencePack.model_validate(data)
    result, transport, _ = _run(pack, Sanitizer.from_config(CONFIG_PATH, ENVIRON), tmp_path)
    assert len(transport.requests) == 1 and result.audit.residual_count == 0
    wire = transport.requests[0].content.decode("utf-8")
    assert token not in wire and token[4:20] not in wire, label
    assert result.audit.mask_counts == {kind: 1}


def test_token_after_a_dash_is_a_residual_finding(pack01, tmp_path):
    """A sanitizer that missed it is caught by the gate's own detectors (fail closed)."""
    data = pack01.model_dump(mode="json")
    data["evidence"][0]["text"] += f"\nrun -{_FU10_GH}"
    pack = EvidencePack.model_validate(data)
    result, transport, _ = _run(pack, NoopSanitizer.from_secret_values(), tmp_path)
    assert transport.requests == []
    assert result.outcome is AnalysisOutcome.BLOCKED_BY_GUARDRAIL
    assert result.audit.residual_kinds == {"GITHUB_TOKEN": 1}


def test_marker_label_read_as_a_key_does_not_block_the_pack(pack01, tmp_path):
    # FU-006: the Sanitizer masks what its own markers make detectable (next pass), so
    # this pack is sent with every value masked instead of blocked on every retry.
    data = pack01.model_dump(mode="json")
    data["evidence"][0]["text"] += "\n-/c/Users/fixture-sw03 token=SYNTHswallow0003 :: x"
    pack = EvidencePack.model_validate(data)
    result, transport, _ = _run(pack, Sanitizer.from_config(CONFIG_PATH, ENVIRON), tmp_path)
    assert len(transport.requests) == 1 and result.audit.residual_count == 0
    wire = transport.requests[0].content.decode("utf-8")
    assert "fixture-sw03" not in wire and "SYNTHswallow0003" not in wire
    assert result.audit.mask_counts == {"SECRET_KV": 2, "WINDOWS_USER_PATH": 1}


# ------------------------------------------------------------------ AC-037
def test_audit_record_has_hash_size_masks_release_and_no_body(pack01, tmp_path):
    dirty = _dirty(pack01)
    result, transport, lines = _run(dirty, Sanitizer.from_secret_values(), tmp_path)
    sent_payload = json.loads(transport.requests[0].content)["input_value"]

    assert len(lines) == 1
    record = json.loads(lines[0])
    assert set(record) == AUDIT_FIELDS
    assert record["destination_release"] == RELEASE
    assert record["decision"] == "ALLOWED"
    assert record["recorded_at"] == FIXED_TIME
    assert record["pack_sha256"] == hashlib.sha256(sent_payload.encode("utf-8")).hexdigest()
    assert record["pack_size_chars"] == len(sent_payload)
    assert record["pack_size_bytes"] == len(sent_payload.encode("utf-8"))
    assert record["mask_count"] == 2
    assert record["mask_counts"] == {"EMAIL": 1, "SECRET_KV": 1}
    assert record["residual_count"] == 0

    # No body: no evidence text, no test key, no masked or unmasked value.
    for item in dirty.evidence:
        assert item.text not in lines[0]
    assert dirty.cluster.test_key not in lines[0]
    for fragment in ("qa.lead@corp.example", "fixture-pass-21", "[MASKED:", "AssertionError"):
        assert fragment not in lines[0]


def test_every_attempt_appends_one_record(pack01, tmp_path):
    log = JsonlAuditLog(tmp_path / "audit.jsonl")
    transport = CountingTransport()
    for sanitizer in (Sanitizer.from_secret_values(), NoopSanitizer.from_secret_values()):
        guarded_send(
            _dirty(pack01),
            sanitizer=sanitizer,
            sanitizer_config=CONFIG_PATH,
            environ=ENVIRON,
            destination_release=RELEASE,
            send=transport.send,
            audit=log,
        )
    decisions = [json.loads(x)["decision"] for x in log.path.read_text("utf-8").splitlines()]
    assert decisions == ["ALLOWED", "BLOCKED_BY_GUARDRAIL"]
    assert len(transport.requests) == 1
