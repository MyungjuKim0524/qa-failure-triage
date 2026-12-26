"""Platform guardrail and response diagnostics (T-109b ②, MEAS-001).

``guardrail.blocked`` true -> PLATFORM_BLOCKED -> PROVIDER_INVALID without retry. A
``guardrail`` that is present but unreadable is INVALID (retried once). Replies keep only
short status codes and response metadata, never ids, checksums or body content.
"""

from __future__ import annotations

import json

import httpx
import pytest
from llm_fixtures import (
    SYNTH_CHECKSUM,
    SYNTH_DECISION_ID,
    SYNTH_KEY,
    SYNTH_SESSION_ID,
    SYNTH_URL,
    VALID_OUTPUT,
    FakeTime,
    fenced,
    platform_guardrail,
    read_jsonl,
    spike_envelope,
)

from qa_agent.domain.models import AnalysisOutcome, Category
from qa_agent.llm import BeMyAgentProvider, PlatformGuardrail, ProviderReply, ReplyKind
from qa_agent.llm.bemyagent import MAX_ERROR_BODY_BYTES


def provider_for(responses, seen=None) -> BeMyAgentProvider:
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return queue.pop(0) if len(queue) > 1 else queue[0]

    return BeMyAgentProvider(
        url=SYNTH_URL,
        api_key=SYNTH_KEY,
        release_version="v0.2",
        transport=httpx.MockTransport(handler),
    )


def ok_body(**kwargs) -> httpx.Response:
    return httpx.Response(200, json=spike_envelope(fenced(VALID_OUTPUT), **kwargs))


def no_content(reply: ProviderReply) -> None:
    shown = repr(reply)
    for value in (SYNTH_SESSION_ID, SYNTH_DECISION_ID, SYNTH_CHECKSUM, SYNTH_KEY, SYNTH_URL):
        assert value not in shown


# ------------------------------------------------------------------- provider level
def test_spike_shaped_allow_is_ok_with_a_status_summary():
    reply = provider_for([ok_body()]).transmit("{}")
    assert reply.kind is ReplyKind.OK and json.loads(reply.text[8:-4]) == VALID_OUTPUT
    assert reply.guardrail == PlatformGuardrail(
        blocked=False,
        input_status="applied",
        input_action="allow",
        output_status="applied",
        output_action="allow",
    )
    assert reply.diagnostics is not None
    assert reply.diagnostics.content_type == "application/json"
    assert reply.diagnostics.body_bytes is not None and reply.diagnostics.body_bytes > 0
    no_content(reply)


def test_blocked_is_platform_blocked_even_with_an_answer_present():
    reply = provider_for([ok_body(guardrail=platform_guardrail(blocked=True, action="block"))])
    result = reply.transmit("{}")
    assert result.kind is ReplyKind.PLATFORM_BLOCKED
    assert result.reason == "PLATFORM_GUARDRAIL_BLOCKED" and result.text is None
    assert result.guardrail is not None and result.guardrail.blocked
    assert result.guardrail.input_action == "block"
    no_content(result)


@pytest.mark.parametrize(
    "guardrail",
    [
        [],
        "blocked",
        {"input": {}},
        {"blocked": "false"},
        {"blocked": 0},
        {"blocked": None},
    ],
    ids=["list", "str", "no-blocked", "blocked-str", "blocked-int", "blocked-null"],
)
def test_present_but_unreadable_guardrail_is_invalid(guardrail):
    body = spike_envelope(fenced(VALID_OUTPUT))
    body["guardrail"] = guardrail
    reply = provider_for([httpx.Response(200, json=body)]).transmit("{}")
    assert reply.kind is ReplyKind.INVALID and reply.reason == "GUARDRAIL_UNREADABLE"


def test_missing_guardrail_is_accepted_as_before():
    body = spike_envelope(fenced(VALID_OUTPUT))
    del body["guardrail"]
    reply = provider_for([httpx.Response(200, json=body)]).transmit("{}")
    assert reply.kind is ReplyKind.OK and reply.guardrail is None


def test_guardrail_summary_keeps_only_short_codes():
    g = platform_guardrail()
    g["input"]["status"] = "applied\n"
    g["input"]["action"] = "x" * 33
    g["output"]["action"] = "https://example.invalid/x"
    g["output"]["status"] = 7
    g["input"]["categories"] = ["prompt_injection", "bad value!", {"name": "x"}]
    reply = provider_for([ok_body(guardrail=g)]).transmit("{}")
    assert reply.guardrail is not None
    assert reply.guardrail.input_status == "?"
    assert reply.guardrail.input_action == "?"
    assert reply.guardrail.output_action == "?"
    assert reply.guardrail.output_status == "?"
    assert reply.guardrail.categories == ("prompt_injection", "?", "?")


def test_403_without_body_is_fatal_with_size_diagnostics():
    reply = provider_for([httpx.Response(403, content=b"")]).transmit("{}")
    assert reply.kind is ReplyKind.FATAL and reply.reason == "HTTP_403"
    assert reply.diagnostics is not None and reply.diagnostics.body_bytes == 0
    assert reply.diagnostics.error_code is None


@pytest.mark.parametrize(
    "body, code",
    [
        ({"error": "scope_denied"}, "scope_denied"),
        ({"detail": {"code": "forbidden"}}, "forbidden"),
        ({"error": {"code": "waf.blocked"}}, "waf.blocked"),
        ({"code": "a b c"}, None),  # not a short code
        ({"detail": "Request blocked because it looked like X"}, None),
        (["scope_denied"], None),
    ],
)
def test_error_code_is_kept_only_when_it_is_a_short_code(body, code):
    reply = provider_for([httpx.Response(403, json=body)]).transmit("{}")
    assert reply.kind is ReplyKind.FATAL and reply.reason == "HTTP_403"
    assert reply.diagnostics is not None and reply.diagnostics.error_code == code


def test_error_body_over_the_cap_is_not_parsed():
    big = json.dumps({"error": "scope_denied", "pad": "x" * MAX_ERROR_BODY_BYTES})
    reply = provider_for([httpx.Response(403, text=big)]).transmit("{}")
    assert reply.kind is ReplyKind.FATAL and reply.reason == "HTTP_403"
    assert reply.diagnostics is not None
    assert reply.diagnostics.body_bytes is None and reply.diagnostics.error_code is None


def test_error_body_read_failure_keeps_the_status_classification():
    class Broken(httpx.SyncByteStream):
        def __iter__(self):
            raise httpx.ReadError("dropped")
            yield b""  # pragma: no cover

    response = httpx.Response(403, stream=Broken())
    reply = provider_for([response]).transmit("{}")
    assert reply.kind is ReplyKind.FATAL and reply.reason == "HTTP_403"
    assert reply.diagnostics is not None and reply.diagnostics.body_bytes is None


def test_header_values_outside_the_safe_set_are_replaced():
    response = httpx.Response(
        403, headers={"server": "edge{x}<1>", "content-type": "text/plain"}, content=b""
    )
    reply = provider_for([response]).transmit("{}")
    assert reply.diagnostics is not None
    assert reply.diagnostics.server == "?" and reply.diagnostics.content_type == "text/plain"


# ------------------------------------------------------------------- analyzer level
def test_blocked_answer_is_provider_invalid_without_retry(make_analyzer, pack01):
    seen: list[httpx.Request] = []
    blocked = ok_body(guardrail=platform_guardrail(blocked=True, action="block"))
    result = make_analyzer(provider_for([blocked], seen)).analyze(pack01)
    assert len(seen) == 1 and len(result.attempts) == 1
    assert result.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert result.attempts[0].reason == "PLATFORM_GUARDRAIL_BLOCKED"
    assert result.output is None and result.category is Category.TO_INVESTIGATE


def test_unreadable_guardrail_is_retried_once_like_other_invalid_bodies(make_analyzer, pack01):
    seen: list[httpx.Request] = []
    body = spike_envelope(fenced(VALID_OUTPUT))
    body["guardrail"] = {"blocked": "no"}
    result = make_analyzer(provider_for([httpx.Response(200, json=body)], seen)).analyze(pack01)
    assert len(seen) == 2
    assert [r.reason for r in result.attempts] == ["GUARDRAIL_UNREADABLE"] * 2


def test_403_is_not_retried(make_analyzer, pack01):
    seen: list[httpx.Request] = []
    result = make_analyzer(provider_for([httpx.Response(403)], seen)).analyze(pack01)
    assert len(seen) == 1 and result.outcome is AnalysisOutcome.PROVIDER_ERROR
    assert result.attempts[0].reason == "HTTP_403" and result.attempts[0].http_status == 403


def test_reply_observer_sees_each_attempt_after_it_is_recorded(make_analyzer, pack01):
    calls: list[tuple] = []
    analyzer = None

    def observe(record, reply):
        assert analyzer is not None and analyzer.analysis_log_path.exists()
        calls.append((record.attempt, record.outcome, reply.kind if reply else None))

    bad = httpx.Response(200, text="Session limit reached.")
    analyzer = make_analyzer(provider_for([bad, ok_body()]), reply_observer=observe)
    result = analyzer.analyze(pack01)
    assert result.outcome is AnalysisOutcome.ACCEPTED
    assert calls == [
        (1, AnalysisOutcome.PROVIDER_INVALID, ReplyKind.INVALID),
        (2, AnalysisOutcome.ACCEPTED, ReplyKind.OK),
    ]


def test_reply_observer_gets_none_when_the_input_guardrail_blocks(make_analyzer, pack01):
    """As in test_analysis: an env secret added after construction is caught by the
    gate's residual check, so nothing is sent and the observer sees no reply."""
    calls = []
    environ: dict[str, str] = {}
    seen: list[httpx.Request] = []
    analyzer = make_analyzer(
        provider_for([ok_body()], seen),
        environ=environ,
        reply_observer=lambda record, reply: calls.append((record.outcome, reply)),
    )
    environ["QA_DATABASE_URL"] = "SYNTHdatabase-value-0002"
    secret = pack01.evidence[0].model_copy(update={"text": " SYNTHdatabase-value-0002"})
    result = analyzer.analyze(
        pack01.model_copy(update={"evidence": [secret, *pack01.evidence[1:]]})
    )
    assert seen == []
    assert result.outcome is AnalysisOutcome.BLOCKED_BY_GUARDRAIL
    assert calls == [(AnalysisOutcome.BLOCKED_BY_GUARDRAIL, None)]


def test_reply_observer_exception_propagates_after_the_record(make_analyzer, pack01):
    """REV-022 N-5 (documented behaviour): the observer is not guarded; its exception
    leaves ``analyze`` after the attempt is logged, and nothing is retried."""
    seen: list[httpx.Request] = []
    bad = httpx.Response(200, text="Session limit reached.")

    def observe(record, reply):
        raise RuntimeError("observer failed")

    analyzer = make_analyzer(provider_for([bad, ok_body()], seen), reply_observer=observe)
    with pytest.raises(RuntimeError, match="observer failed"):
        analyzer.analyze(pack01)
    assert len(seen) == 1
    assert len(read_jsonl(analyzer.analysis_log_path)) == 1


def test_fake_time_is_unused_by_platform_block(make_analyzer, pack01, fake_time: FakeTime):
    blocked = ok_body(guardrail=platform_guardrail(blocked=True))
    make_analyzer(provider_for([blocked])).analyze(pack01)
    assert fake_time.sleeps == []  # no backoff: not retried
