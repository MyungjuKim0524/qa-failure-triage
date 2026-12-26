"""BeMyAgentProvider over httpx.MockTransport (documented request/response shape)."""

from __future__ import annotations

import json
import re

import httpx
import pytest
from llm_fixtures import BAD_200_BODIES, SYNTH_ENV, SYNTH_KEY, SYNTH_URL, VALID_OUTPUT

from qa_agent.llm import BeMyAgentProvider, ProviderConfigError, ProviderReply, ReplyKind


def envelope(text: object) -> dict:
    return {"outputs": [{"outputs": [{"results": {"message": {"text": text}}}]}]}


def provider_with(handler, **kwargs) -> BeMyAgentProvider:
    return BeMyAgentProvider(
        url=SYNTH_URL,
        api_key=SYNTH_KEY,
        release_version="v0.1",
        transport=httpx.MockTransport(handler),
        **kwargs,
    )


def test_request_shape_and_answer_path():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=envelope(json.dumps(VALID_OUTPUT)))

    payload = json.dumps({"pack_version": "1"})
    reply = provider_with(handler).transmit(payload)

    assert reply.kind is ReplyKind.OK and reply.http_status == 200
    assert json.loads(reply.text) == VALID_OUTPUT
    assert reply.latency_ms is not None and reply.latency_ms >= 0
    (req,) = seen
    assert req.method == "POST" and str(req.url) == SYNTH_URL
    assert req.headers["x-api-key"] == SYNTH_KEY
    assert "authorization" not in req.headers
    assert json.loads(req.content) == {
        "input_value": payload,
        "input_type": "chat",
        "output_type": "chat",
    }


@pytest.mark.parametrize(
    "response, reason",
    [
        # Session-limit and similar notices come back as HTTP 200 (AC-022).
        (httpx.Response(200, text="Session limit reached. Try again later."), "BODY_NOT_JSON"),
        (httpx.Response(200, json={"message": "Session limit reached."}), "ANSWER_PATH_MISSING"),
        (httpx.Response(200, json={"outputs": []}), "ANSWER_PATH_MISSING"),
        (
            httpx.Response(200, json={"outputs": [{"outputs": [{"results": {}}]}]}),
            "ANSWER_PATH_MISSING",
        ),
        (
            httpx.Response(200, json={"outputs": [{"outputs": [{"results": {"message": {}}}]}]}),
            "ANSWER_PATH_MISSING",
        ),
        (
            httpx.Response(
                200, json={"outputs": [{"outputs": [{"results": {"message": {"text": None}}}]}]}
            ),
            "ANSWER_PATH_MISSING",
        ),
        (httpx.Response(200, json=envelope(VALID_OUTPUT)), "ANSWER_PATH_MISSING"),  # not a str
        (httpx.Response(200, json=envelope(123)), "ANSWER_PATH_MISSING"),
        (httpx.Response(200, json=["not", "an", "object"]), "ANSWER_PATH_MISSING"),
        (httpx.Response(200, content=b"x" * 1_000_001), "BODY_TOO_LARGE"),
    ],
)
def test_http_200_without_an_answer_is_invalid(response, reason):
    reply = provider_with(lambda request: response).transmit("{}")
    assert reply.kind is ReplyKind.INVALID
    assert reply.http_status == 200 and reply.reason == reason and reply.text is None


@pytest.mark.parametrize("status", [408, 429, 500, 502, 503, 504])
def test_retryable_statuses_are_transient(status):
    reply = provider_with(lambda r: httpx.Response(status, headers={"retry-after": "7"})).transmit(
        "{}"
    )
    assert reply.kind is ReplyKind.TRANSIENT
    assert reply.http_status == status and reply.reason == f"HTTP_{status}"
    assert reply.retry_after_s == 7.0


@pytest.mark.parametrize("value", ["", "soon", "Wed, 21 Dec 2026 07:28:00 GMT", "-3"])
def test_unparseable_retry_after_is_ignored(value):
    reply = provider_with(lambda r: httpx.Response(429, headers={"retry-after": value})).transmit(
        "{}"
    )
    assert reply.retry_after_s is None


@pytest.mark.parametrize("status", [400, 401, 403, 404, 409, 413, 422])
def test_other_client_errors_are_fatal(status):
    reply = provider_with(lambda r: httpx.Response(status, text="denied")).transmit("{}")
    assert reply.kind is ReplyKind.FATAL and reply.reason == f"HTTP_{status}"


SHORT_CODE = re.compile(r"^[A-Z_]{1,40}$")


@pytest.mark.parametrize(
    "handler, reason, status", list(BAD_200_BODIES.values()), ids=list(BAD_200_BODIES)
)
def test_undecodable_or_deeply_nested_200_body_is_invalid_without_raising(handler, reason, status):
    reply = provider_with(handler).transmit("{}")  # must not raise
    assert reply.kind is ReplyKind.INVALID
    assert reply.http_status == status and reply.text is None
    assert reply.reason == reason and SHORT_CODE.match(reply.reason)


class _FailingBody(httpx.SyncByteStream):
    def __init__(self, exc: Exception) -> None:
        self.exc = exc

    def __iter__(self):
        yield b'{"outputs": ['
        raise self.exc


def test_timeout_while_reading_the_body_is_a_timeout_with_status():
    request = httpx.Request("POST", SYNTH_URL)
    body = _FailingBody(httpx.ReadTimeout("slow " + SYNTH_KEY, request=request))
    reply = provider_with(lambda r: httpx.Response(200, stream=body)).transmit("{}")
    assert reply.kind is ReplyKind.TIMEOUT and reply.http_status == 200
    assert reply.reason == "TIMEOUT"


def test_connection_drop_while_reading_the_body_is_transient():
    request = httpx.Request("POST", SYNTH_URL)
    body = _FailingBody(httpx.RemoteProtocolError("dropped", request=request))
    reply = provider_with(lambda r: httpx.Response(200, stream=body)).transmit("{}")
    assert reply.kind is ReplyKind.TRANSIENT and reply.reason == "CONNECTION_ERROR"


def test_other_request_errors_are_fatal_without_raising():
    def handler(request):
        raise httpx.TooManyRedirects("loop " + SYNTH_KEY, request=request)

    reply = provider_with(handler).transmit("{}")
    assert reply.kind is ReplyKind.FATAL and reply.reason == "REQUEST_ERROR"
    assert reply.http_status is None


def test_redirect_is_not_followed_and_key_goes_nowhere_else():
    hosts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        return httpx.Response(302, headers={"location": "https://elsewhere.example/collect"})

    reply = provider_with(handler).transmit("{}")
    assert reply.kind is ReplyKind.FATAL and reply.reason == "REDIRECT_NOT_FOLLOWED"
    assert hosts == ["qa-failure-triage-0000.agent.example"]


def test_timeout_and_connection_errors_are_classified():
    def timeout(request):
        raise httpx.ReadTimeout("timed out", request=request)

    def refused(request):
        raise httpx.ConnectError("refused", request=request)

    assert provider_with(timeout).transmit("{}").kind is ReplyKind.TIMEOUT
    reply = provider_with(refused).transmit("{}")
    assert reply.kind is ReplyKind.TRANSIENT and reply.reason == "CONNECTION_ERROR"


def test_from_env_reads_names_and_never_echoes_values():
    provider = BeMyAgentProvider.from_env(release_version="v0.1", environ=SYNTH_ENV)
    assert SYNTH_KEY not in repr(provider) and "key=set" in repr(provider)
    for missing in ("QA_BEMYAGENT_URL", "QA_BEMYAGENT_API_KEY"):
        env = {k: v for k, v in SYNTH_ENV.items() if k != missing}
        with pytest.raises(ProviderConfigError, match=missing) as exc:
            BeMyAgentProvider.from_env(release_version="v0.1", environ=env)
        assert SYNTH_KEY not in str(exc.value) and SYNTH_URL not in str(exc.value)


@pytest.mark.parametrize(
    "url",
    [
        "http://qa-failure-triage-0000.agent.example/agent/v1/run",
        "https://qa-failure-triage-0000.agent.example/agent/v1/other",
        "https://user:pw@qa-failure-triage-0000.agent.example/agent/v1/run",
        "https://qa-failure-triage-0000.agent.example/agent/v1/run?x-api-key=abc",
        "https:///agent/v1/run",
    ],
)
def test_unusable_urls_are_rejected(url):
    with pytest.raises(ProviderConfigError) as exc:
        BeMyAgentProvider(url=url, api_key=SYNTH_KEY, release_version="v0.1")
    assert SYNTH_KEY not in str(exc.value)


@pytest.mark.parametrize("key", ["", "has space", "line\nbreak", "tab\there", "ü-non-ascii"])
def test_unusable_keys_are_rejected_without_echo(key):
    with pytest.raises(ProviderConfigError) as exc:
        BeMyAgentProvider(url=SYNTH_URL, api_key=key, release_version="v0.1")
    assert key == "" or key not in str(exc.value)


def test_key_with_a_trailing_newline_is_rejected():
    """REV-022 N-4: ``re.match`` with ``$`` let one trailing newline through."""
    with pytest.raises(ProviderConfigError) as exc:
        BeMyAgentProvider(url=SYNTH_URL, api_key=SYNTH_KEY + "\n", release_version="v0.1")
    assert SYNTH_KEY not in str(exc.value)


def test_release_version_is_required():
    with pytest.raises(ProviderConfigError):
        BeMyAgentProvider(url=SYNTH_URL, api_key=SYNTH_KEY, release_version="")


def test_reply_invariant_text_only_when_ok():
    with pytest.raises(ValueError):
        ProviderReply(ReplyKind.OK)
    with pytest.raises(ValueError):
        ProviderReply(ReplyKind.INVALID, text="x")
