"""TriageAnalyzer: guarded sends, retries, records (AC-021, AC-022, AC-025, AC-039, AC-040)."""

from __future__ import annotations

import hashlib
import json

import httpx
import pytest
from llm_fixtures import BAD_200_BODIES, SYNTH_KEY, SYNTH_URL, VALID_OUTPUT, read_jsonl

from qa_agent.domain.models import AnalysisOutcome, Category, EvidencePack
from qa_agent.guardrails.input_gate import AUDIT_FIELDS
from qa_agent.llm import (
    BeMyAgentProvider,
    FakeProvider,
    ReplyKind,
    Validation,
    parse_triage_output,
    schema_validator,
)
from qa_agent.llm.fake import failure, ok

NOTICE = "Session limit reached. Please try again later."
RECORD_FIELDS = {
    "analysis_id",
    "run_id",
    "cluster_ref",
    "attempt",
    "provider",
    "release_version",
    "prompt_version",
    "input_hash",
    "pack_size",
    "masked_count",
    "http_status",
    "latency_ms",
    "outcome",
    "reason",
    "output",
    "output_masked",
    "output_mask_counts",
    "created_at",
}


def with_text(pack: EvidencePack, extra: str) -> EvidencePack:
    data = pack.model_dump(mode="json")
    data["evidence"][0]["text"] += extra
    return EvidencePack.model_validate(data)


# ------------------------------------------------------------------ AC-021 / AC-025
def test_valid_answer_is_accepted_and_recorded(make_analyzer, pack01):
    provider = FakeProvider([ok(VALID_OUTPUT, latency_ms=1234)], release_version="v0.1")
    analyzer = make_analyzer(provider)

    result = analyzer.analyze(pack01, run_id="run-1", cluster_ref="c-1")

    assert result.outcome is AnalysisOutcome.ACCEPTED
    assert result.output is not None and result.output.model_dump(mode="json") == VALID_OUTPUT
    assert result.category is Category.PRODUCT_DEFECT
    (rec,) = read_jsonl(analyzer.analysis_log_path)
    assert set(rec) == RECORD_FIELDS
    payload = provider.payloads[0]
    assert rec == {
        "analysis_id": rec["analysis_id"],
        "run_id": "run-1",
        "cluster_ref": "c-1",
        "attempt": 1,
        "provider": "fake",
        "release_version": "v0.1",
        "prompt_version": "triage-v1",
        "input_hash": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
        "pack_size": len(payload),
        "masked_count": 0,
        "http_status": 200,
        "latency_ms": 1234,
        "outcome": "ACCEPTED",
        "reason": None,
        "output": VALID_OUTPUT,
        "output_masked": False,
        "output_mask_counts": {},
        "created_at": "2026-12-21T00:00:00+00:00",
    }
    assert len(rec["analysis_id"]) == 32


def test_every_attempt_has_a_record_and_a_transmission_audit(make_analyzer, pack01):
    provider = FakeProvider([failure(ReplyKind.TRANSIENT, 503), ok(NOTICE), ok(VALID_OUTPUT)])
    analyzer = make_analyzer(provider)
    result = analyzer.analyze(pack01, run_id="run-2")

    records = read_jsonl(analyzer.analysis_log_path)
    audits = read_jsonl(analyzer.transmission_audit_path)
    assert [r["attempt"] for r in records] == [1, 2, 3]
    assert [r["outcome"] for r in records] == ["PROVIDER_ERROR", "PROVIDER_INVALID", "ACCEPTED"]
    assert [r["http_status"] for r in records] == [503, 200, 200]
    assert len({r["analysis_id"] for r in records}) == 3
    assert all(r["run_id"] == "run-2" for r in records)
    assert len(audits) == 3 and all(set(a) == AUDIT_FIELDS for a in audits)
    assert all(a["decision"] == "ALLOWED" for a in audits)
    sent = {hashlib.sha256(p.encode("utf-8")).hexdigest() for p in provider.payloads}
    assert {a["pack_sha256"] for a in audits} == sent == {r["input_hash"] for r in records}
    assert result.attempts == tuple(result.attempts) and len(result.attempts) == 3
    assert records[1]["output"] is None and records[0]["output"] is None


# ------------------------------------------------------------------------ AC-022
@pytest.mark.parametrize(
    "bad",
    [
        ok(NOTICE),
        failure(ReplyKind.INVALID, 200, reason="BODY_NOT_JSON"),
        ok("[1, 2, 3]"),
        ok({**VALID_OUTPUT, "verdict": "PASS"}),  # unknown field (no verdict in contract)
        ok({**VALID_OUTPUT, "category": "PASS"}),
        ok({**VALID_OUTPUT, "evidence_refs": []}),
        ok({**VALID_OUTPUT, "hypothesis": "x" * 601}),
        ok({**VALID_OUTPUT, "insufficient_evidence": True}),  # needs TO_INVESTIGATE
        ok({k: v for k, v in VALID_OUTPUT.items() if k != "confidence"}),
    ],
)
def test_invalid_answer_is_retried_once_then_to_investigate(make_analyzer, pack01, bad):
    provider = FakeProvider([bad, bad])
    result = make_analyzer(provider).analyze(pack01)

    assert len(provider.payloads) == 2
    assert result.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert result.output is None and result.category is Category.TO_INVESTIGATE
    assert [r.outcome for r in result.attempts] == [AnalysisOutcome.PROVIDER_INVALID] * 2


def test_invalid_then_valid_is_accepted_on_the_retry(make_analyzer, pack01):
    provider = FakeProvider([ok(NOTICE), ok(VALID_OUTPUT)])
    result = make_analyzer(provider).analyze(pack01)
    assert result.outcome is AnalysisOutcome.ACCEPTED and len(result.attempts) == 2


def test_notice_over_http_200_end_to_end(make_analyzer, pack01):
    """The platform's session-limit notice is HTTP 200 but not an answer."""
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, text=NOTICE)

    provider = BeMyAgentProvider(
        url=SYNTH_URL,
        api_key=SYNTH_KEY,
        release_version="v0.1",
        transport=httpx.MockTransport(handler),
    )
    result = make_analyzer(provider).analyze(pack01)
    assert len(calls) == 2
    assert result.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert [r.reason for r in result.attempts] == ["BODY_NOT_JSON"] * 2
    assert result.category is Category.TO_INVESTIGATE


def test_deeply_nested_answer_text_is_none_not_an_exception():
    deep = "[" * 100_000
    assert parse_triage_output(deep) is None
    assert parse_triage_output(f"```json\n{deep}\n```") is None
    validation = schema_validator(deep, None)  # type: ignore[arg-type]
    assert validation.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert validation.reason == "NOT_TRIAGE_JSON"


def test_deeply_nested_answer_is_provider_invalid_not_validator_error(make_analyzer, pack01):
    provider = FakeProvider([ok("[" * 100_000)] * 2)
    result = make_analyzer(provider).analyze(pack01)
    assert result.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert [r.reason for r in result.attempts] == ["NOT_TRIAGE_JSON"] * 2


@pytest.mark.parametrize(
    "handler, reason, status", list(BAD_200_BODIES.values()), ids=list(BAD_200_BODIES)
)
def test_bad_200_bodies_are_provider_invalid_end_to_end(
    make_analyzer, pack01, handler, reason, status
):
    provider = BeMyAgentProvider(
        url=SYNTH_URL,
        api_key=SYNTH_KEY,
        release_version="v0.1",
        transport=httpx.MockTransport(handler),
    )
    result = make_analyzer(provider).analyze(pack01)
    assert result.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert [r.reason for r in result.attempts] == [reason] * 2
    assert [r.http_status for r in result.attempts] == [status, status]


def test_answer_wrapped_in_one_code_fence_is_parsed():
    body = json.dumps(VALID_OUTPUT, indent=2)
    assert parse_triage_output(f"```json\n{body}\n```") is not None
    assert parse_triage_output(f"  ```\n{body}\n```\n") is not None
    assert parse_triage_output(f"Here it is:\n```json\n{body}\n```") is None
    assert parse_triage_output(f"```json\n{body}\n```\n```json\n{body}\n```") is None


# ------------------------------------------------------------------------ AC-040
def test_transient_errors_back_off_three_times_then_provider_error(
    make_analyzer, pack01, fake_time
):
    provider = FakeProvider([failure(ReplyKind.TRANSIENT, 429)] * 4)
    result = make_analyzer(provider).analyze(pack01)

    assert len(provider.payloads) == 4
    assert fake_time.sleeps == [2.0, 4.0, 8.0]
    assert result.outcome is AnalysisOutcome.PROVIDER_ERROR
    assert result.category is Category.TO_INVESTIGATE


def test_retry_after_is_honoured(make_analyzer, pack01, fake_time):
    provider = FakeProvider(
        [failure(ReplyKind.TRANSIENT, 429, retry_after_s=30.0), ok(VALID_OUTPUT)]
    )
    result = make_analyzer(provider).analyze(pack01)
    assert fake_time.sleeps == [30.0]
    assert result.outcome is AnalysisOutcome.ACCEPTED


def test_timeout_is_retried_once(make_analyzer, pack01, fake_time):
    provider = FakeProvider([failure(ReplyKind.TIMEOUT)] * 2)
    result = make_analyzer(provider).analyze(pack01)
    assert len(provider.payloads) == 2 and fake_time.sleeps == [2.0]
    assert result.outcome is AnalysisOutcome.PROVIDER_ERROR
    assert [r.http_status for r in result.attempts] == [None, None]


@pytest.mark.parametrize("status", [401, 403, 404, 302])
def test_fatal_errors_are_not_retried(make_analyzer, pack01, status):
    provider = FakeProvider([failure(ReplyKind.FATAL, status)])
    result = make_analyzer(provider).analyze(pack01)
    assert len(provider.payloads) == 1
    assert result.outcome is AnalysisOutcome.PROVIDER_ERROR


def test_mixed_failures_use_separate_budgets(make_analyzer, pack01):
    provider = FakeProvider(
        [
            failure(ReplyKind.TRANSIENT, 500),
            failure(ReplyKind.TIMEOUT),
            ok(NOTICE),
            failure(ReplyKind.TRANSIENT, 502),
            ok(VALID_OUTPUT),
        ]
    )
    result = make_analyzer(provider).analyze(pack01)
    assert result.outcome is AnalysisOutcome.ACCEPTED and len(result.attempts) == 5


def test_requests_respect_the_per_minute_cap(make_analyzer, pack01, fake_time):
    from qa_agent.llm import CallLimiter

    limiter = CallLimiter(2, monotonic=fake_time.monotonic, sleep=fake_time.sleep)
    provider = FakeProvider(lambda payload: ok(VALID_OUTPUT))
    analyzer = make_analyzer(provider, limiter=limiter)
    starts = []
    real_transmit = provider.transmit

    def timed(payload):
        starts.append(fake_time.now)
        return real_transmit(payload)

    provider.transmit = timed  # type: ignore[method-assign]
    for _ in range(5):
        analyzer.analyze(pack01)
    assert starts == [1000.0, 1000.0, 1060.0, 1060.0, 1120.0]


def test_clusters_per_run_are_capped(make_analyzer, pack01):
    provider = FakeProvider(lambda payload: ok(VALID_OUTPUT))
    analyzer = make_analyzer(provider, max_clusters_per_run=2)
    results = [analyzer.analyze(pack01) for _ in range(3)]
    assert [r.outcome for r in results[:2]] == [AnalysisOutcome.ACCEPTED] * 2
    assert results[2].outcome is None and results[2].skipped_reason == "RUN_CLUSTER_LIMIT"
    assert results[2].attempts == () and results[2].category is Category.TO_INVESTIGATE
    assert len(provider.payloads) == 2


@pytest.mark.parametrize("value", [0, -1, True, 2.0])
def test_cluster_cap_must_be_a_positive_int(make_analyzer, value):
    with pytest.raises(ValueError):
        make_analyzer(FakeProvider([]), max_clusters_per_run=value)


# ------------------------------------------------------------------ input guardrail
def test_payload_reaching_the_provider_is_masked(make_analyzer, pack01):
    pack = with_text(pack01, "\nnotify fixture.person@corp.example key=" + SYNTH_KEY)
    provider = FakeProvider([ok(VALID_OUTPUT)])
    analyzer = make_analyzer(provider)
    result = analyzer.analyze(pack)

    (payload,) = provider.payloads
    assert "fixture.person@corp.example" not in payload and SYNTH_KEY not in payload
    assert "[MASKED:" in payload
    assert result.attempts[0].masked_count >= 2


def test_residual_finding_blocks_without_sending(make_analyzer, pack01):
    """A secret the Sanitizer was not built with (env changed after construction) is
    still caught by the gate's own residual check: nothing is sent, no retry."""
    environ = {}
    provider = FakeProvider([ok(VALID_OUTPUT)])
    analyzer = make_analyzer(provider, environ=environ)
    environ["QA_DATABASE_URL"] = "SYNTHdatabase-value-0001"
    result = analyzer.analyze(with_text(pack01, " SYNTHdatabase-value-0001"))

    assert provider.payloads == []
    assert result.outcome is AnalysisOutcome.BLOCKED_BY_GUARDRAIL
    assert result.category is Category.TO_INVESTIGATE
    (rec,) = read_jsonl(analyzer.analysis_log_path)
    assert rec["outcome"] == "BLOCKED_BY_GUARDRAIL" and rec["http_status"] is None
    assert rec["reason"] == "SECRET_ENV_VALUE"
    (audit,) = read_jsonl(analyzer.transmission_audit_path)
    assert audit["decision"] == "BLOCKED_BY_GUARDRAIL"


def test_sanitizer_error_blocks_without_sending(make_analyzer, pack01):
    environ = {}
    provider = FakeProvider([ok(VALID_OUTPUT)])
    analyzer = make_analyzer(provider, environ=environ)
    environ["QA_GITHUB_TOKEN"] = "short"  # refused by the residual detector build
    result = analyzer.analyze(pack01)
    assert provider.payloads == []
    assert result.outcome is AnalysisOutcome.BLOCKED_BY_GUARDRAIL
    assert result.attempts[0].reason == "SANITIZER_ERROR"
    assert result.attempts[0].input_hash is None


def test_audit_write_failure_stops_before_sending(make_analyzer, pack01, tmp_path):
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("x", encoding="utf-8")
    provider = FakeProvider([ok(VALID_OUTPUT)])
    analyzer = make_analyzer(provider, log_dir=blocker)
    with pytest.raises(OSError):
        analyzer.analyze(pack01)
    assert provider.payloads == []


# -------------------------------------------------------------- validator fail-closed
def test_validator_exception_is_never_accepted(make_analyzer, pack01):
    def broken(text, pack):
        raise RuntimeError("boom " + text)

    result = make_analyzer(FakeProvider([ok(VALID_OUTPUT)] * 2), validator=broken).analyze(pack01)
    assert result.outcome is AnalysisOutcome.PROVIDER_INVALID
    assert {r.reason for r in result.attempts} == {"VALIDATOR_ERROR"}


def test_validator_wrong_return_type_is_never_accepted(make_analyzer, pack01):
    result = make_analyzer(
        FakeProvider([ok(VALID_OUTPUT)] * 2), validator=lambda text, pack: True
    ).analyze(pack01)
    assert result.outcome is AnalysisOutcome.PROVIDER_INVALID


def test_ungrounded_answer_is_final_and_not_shown(make_analyzer, pack01):
    def ungrounded(text, pack):
        return Validation(AnalysisOutcome.REJECTED_UNGROUNDED, reason="REF_NOT_IN_PACK")

    provider = FakeProvider([ok(VALID_OUTPUT)])
    result = make_analyzer(provider, validator=ungrounded).analyze(pack01)
    assert len(provider.payloads) == 1
    assert result.outcome is AnalysisOutcome.REJECTED_UNGROUNDED
    assert result.output is None and result.category is Category.TO_INVESTIGATE


def test_validation_invariants():
    with pytest.raises(ValueError):
        Validation(AnalysisOutcome.ACCEPTED)
    with pytest.raises(ValueError):
        Validation(AnalysisOutcome.PROVIDER_ERROR)
    with pytest.raises(ValueError):
        Validation(AnalysisOutcome.BLOCKED_BY_GUARDRAIL)
    assert schema_validator("{}", None).outcome is AnalysisOutcome.PROVIDER_INVALID  # type: ignore[arg-type]


def test_provider_exception_becomes_provider_error(make_analyzer, pack01):
    def explode(payload):
        raise RuntimeError("secret detail " + payload[:20])

    result = make_analyzer(FakeProvider(explode)).analyze(pack01)
    assert result.outcome is AnalysisOutcome.PROVIDER_ERROR
    assert result.attempts[0].reason == "PROVIDER_EXCEPTION"
    assert len(result.attempts) == 1


# ------------------------------------------------------------------------ AC-039
def test_api_key_never_appears_in_logs_records_or_reprs(make_analyzer, pack01, capsys, caplog):
    replies = iter(
        [
            httpx.Response(429, headers={"retry-after": "1"}),
            httpx.Response(200, json={"outputs": [], "echo": SYNTH_KEY}),
            httpx.Response(200, text="notice " + SYNTH_KEY),
            httpx.Response(401, text="bad key " + SYNTH_KEY),
        ]
    )
    sent_bodies: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent_bodies.append(request.content)
        return next(replies)

    provider = BeMyAgentProvider(
        url=SYNTH_URL,
        api_key=SYNTH_KEY,
        release_version="v0.1",
        transport=httpx.MockTransport(handler),
    )
    analyzer = make_analyzer(provider)
    first = analyzer.analyze(with_text(pack01, f"\nheader x-api-key: {SYNTH_KEY}"))
    second = analyzer.analyze(pack01)

    assert len(sent_bodies) == 4
    texts = [
        analyzer.analysis_log_path.read_text(encoding="utf-8"),
        analyzer.transmission_audit_path.read_text(encoding="utf-8"),
        repr(first),
        repr(second),
        repr(provider),
        capsys.readouterr().out,
        capsys.readouterr().err,
        caplog.text,
        *(b.decode("utf-8") for b in sent_bodies),
    ]
    for text in texts:
        assert SYNTH_KEY not in text


def test_each_attempt_holds_the_concurrency_lock(make_analyzer, pack01, limiter):
    held = []

    def check(payload):
        held.append(limiter._lock.locked())
        return ok(VALID_OUTPUT)

    make_analyzer(FakeProvider(check)).analyze(pack01)
    assert held == [True]
    assert not limiter._lock.locked()
