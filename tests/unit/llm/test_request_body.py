"""INC-001 regression: the request body holds only the documented fields (T-109b ③).

The T-108 spike script once serialized hidden attributes of a PowerShell string into
the request body (local file path, volume name, user folder). These tests pin the
Python send path: exactly ``input_value`` / ``input_type`` / ``output_type``, every
value a plain ``str``, ``input_value`` byte-identical to the guarded payload, no
``session_id``, and nothing that is not exactly a ``str`` is sent at all.
"""

from __future__ import annotations

import hashlib
import json
import re

import httpx
import pytest
from llm_fixtures import (
    ROOT,
    SYNTH_ENV,
    SYNTH_KEY,
    SYNTH_URL,
    VALID_OUTPUT,
    fenced,
    spike_envelope,
)

from qa_agent.domain.models import AnalysisOutcome
from qa_agent.llm import BeMyAgentProvider, ReplyKind
from qa_agent.llm.bemyagent import REQUEST_FIELDS
from qa_agent.llm.cli import LOCAL_PATH_PATTERNS

DOCUMENTED_FIELDS = {"input_value", "input_type", "output_type"}
# Headers httpx and the provider may set; anything else would be new request content.
ALLOWED_HEADERS = {
    "host",
    "accept",
    "accept-encoding",
    "connection",
    "user-agent",
    "content-length",
    "content-type",
    "x-api-key",
}


def capture_provider(seen: list[httpx.Request], answer: str | None = None) -> BeMyAgentProvider:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=spike_envelope(answer or fenced(VALID_OUTPUT)))

    return BeMyAgentProvider(
        url=SYNTH_URL,
        api_key=SYNTH_KEY,
        release_version="v0.2",
        transport=httpx.MockTransport(handler),
    )


def assert_documented_body(request: httpx.Request, payload: str) -> None:
    body = json.loads(request.content)
    assert set(body) == DOCUMENTED_FIELDS
    assert all(type(value) is str for value in body.values())
    assert body == {"input_value": payload, "input_type": "chat", "output_type": "chat"}
    # Byte-exact: nothing beyond the three fields was serialized (no hidden extras).
    expected = json.dumps(
        {"input_value": payload, "input_type": "chat", "output_type": "chat"},
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    assert request.content == expected
    assert "session_id" not in request.content.decode("utf-8")


def test_request_fields_constant_matches_the_documented_contract():
    assert set(REQUEST_FIELDS) == DOCUMENTED_FIELDS
    arch = (ROOT / "docs" / "engineering" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    documented = re.search(r"본문 `(\{\"input_value\".*?\})`", arch)
    assert documented is not None
    assert set(re.findall(r'"([a-z_]+)":', documented.group(1))) == DOCUMENTED_FIELDS
    assert "`session_id`는 보내지 않는다" in arch


def test_body_has_exactly_the_documented_fields_and_plain_strings():
    seen: list[httpx.Request] = []
    payload = json.dumps({"pack_version": "1", "text": "합성 \u2028 line"}, ensure_ascii=False)
    reply = capture_provider(seen).transmit(payload)
    assert reply.kind is ReplyKind.OK
    (request,) = seen
    assert_documented_body(request, payload)


def test_headers_are_the_expected_set_and_the_key_is_only_in_x_api_key():
    seen: list[httpx.Request] = []
    capture_provider(seen).transmit("{}")
    (request,) = seen
    assert {name.lower() for name in request.headers} <= ALLOWED_HEADERS
    assert request.headers["x-api-key"] == SYNTH_KEY
    others = [v for k, v in request.headers.items() if k.lower() != "x-api-key"]
    assert all(SYNTH_KEY not in v for v in others)
    assert SYNTH_KEY.encode() not in request.content
    assert str(request.url) == SYNTH_URL


class TaggedStr(str):
    """A string carrying extra attributes, like PowerShell's Get-Content output."""


def tagged(text: str) -> TaggedStr:
    value = TaggedStr(text)
    # Synthetic stand-ins for the leaked metadata (no real paths).
    value.PSPath = "Microsoft.PowerShell.Core\\FileSystem::X:\\synth\\pack.json"
    value.PSDrive = "X"
    value.PSProvider = "Microsoft.PowerShell.Core\\FileSystem"
    value.ReadCount = 1
    return value


@pytest.mark.parametrize(
    "payload",
    [tagged('{"pack_version": "1"}'), b'{"pack_version": "1"}', {"pack_version": "1"}, None, 1],
    ids=["str-subclass-with-attributes", "bytes", "dict", "none", "int"],
)
def test_payload_that_is_not_exactly_str_is_never_sent(payload):
    seen: list[httpx.Request] = []
    reply = capture_provider(seen).transmit(payload)  # type: ignore[arg-type]
    assert seen == []
    assert reply.kind is ReplyKind.FATAL and reply.reason == "PAYLOAD_NOT_STR"
    assert reply.http_status is None


def test_guarded_send_through_the_analyzer_sends_only_the_audited_payload(
    make_analyzer, pack01, tmp_path
):
    seen: list[httpx.Request] = []
    analyzer = make_analyzer(capture_provider(seen))
    result = analyzer.analyze(pack01)
    assert result.outcome is AnalysisOutcome.ACCEPTED
    (request,) = seen
    body = json.loads(request.content)
    payload = body["input_value"]
    assert_documented_body(request, payload)
    # input_value is the exact guarded payload: its hash is the audit / record hash.
    record = result.attempts[0]
    assert hashlib.sha256(payload.encode("utf-8")).hexdigest() == record.input_hash
    text = request.content.decode("utf-8")
    assert not [p.pattern for p in LOCAL_PATH_PATTERNS if p.search(text)]
    assert SYNTH_ENV["QA_BEMYAGENT_API_KEY"] not in text
    assert SYNTH_URL not in text
