"""ReplayProvider (T-109b ④, AC-048, DEC-018): replay by payload hash, no network,
unrecorded packs are an explicit error."""

from __future__ import annotations

import json
import socket

import pytest
from llm_fixtures import PACK_DIR, RECORDINGS_DIR, SANITIZER_CONFIG, load_pack

from qa_agent.domain.models import AnalysisOutcome, Category
from qa_agent.guardrails import Sanitizer, guarded_send
from qa_agent.llm import (
    REPLAY_LABEL,
    FakeProvider,
    PlatformGuardrail,
    Recording,
    ReplayError,
    ReplayProvider,
    ReplyKind,
    load_recordings,
    payload_sha256,
)
from qa_agent.llm.fake import ok
from qa_agent.llm.replay import NO_RELEASE, NOT_RECORDED, REPLAY_FORMAT

RECORDED_PACKS = {
    "pack-01-product-defect.json": ["spike-c1", "spike-c6", "spike-c7", "spike-c8"],
    "pack-02-test-defect.json": ["spike-c3"],
    "pack-03-environment.json": ["spike-c4"],
    "pack-04-insufficient.json": ["spike-c2"],
}


def recordings() -> tuple[Recording, ...]:
    return load_recordings(RECORDINGS_DIR)


def sample(**changes) -> dict:
    data = json.loads((RECORDINGS_DIR / "spike-c1.json").read_text(encoding="utf-8"))
    data.update(changes)
    return data


# ------------------------------------------------------------------ fixture works
def test_no_network_fixture_blocks_sockets(no_network):
    with pytest.raises(no_network):
        socket.create_connection(("example.invalid", 443), timeout=1)
    with pytest.raises(no_network):
        socket.getaddrinfo("example.invalid", 443)
    s = socket.socket()
    try:
        with pytest.raises(no_network):
            s.connect(("127.0.0.1", 9))
    finally:
        s.close()


# ------------------------------------------------------------------ recorded set
def test_recorded_set_is_the_validator_passing_spike_calls():
    recs = recordings()
    assert sorted(r.id for r in recs) == sorted(i for ids in RECORDED_PACKS.values() for i in ids)
    assert "spike-c5" not in {r.id for r in recs}  # 403 without body: excluded
    for rec in recs:
        assert rec.source == "spike" and rec.release == "v0.2"
        assert rec.model == "claude-opus-5-5" and rec.prompt_version == "triage-v1"
        assert rec.recorded_at.startswith("2026-12-22T")
        assert rec.http_status == 200
        assert rec.platform_guardrail is not None and not rec.platform_guardrail.blocked
    by_pack: dict[str, list[str]] = {}
    for rec in sorted(recs, key=lambda r: (r.recorded_at, r.id)):
        by_pack.setdefault(rec.pack_file.rsplit("/", 1)[-1], []).append(rec.id)
    assert by_pack == RECORDED_PACKS


def test_each_recording_key_is_the_hash_the_guarded_path_transmits(make_analyzer):
    """If this fails, the pack serialization or the Sanitizer changed: the recordings
    must be rebuilt for the new payloads (DEC-018 re-recording condition)."""
    for rec in recordings():
        fake = FakeProvider([ok(rec.text)])
        result = make_analyzer(fake).analyze(load_pack(rec.pack_file.rsplit("/", 1)[-1]))
        (payload,) = fake.payloads
        assert payload_sha256(payload) == rec.pack_sha256 == result.attempts[0].input_hash


# ------------------------------------------------------------------ replay, offline
@pytest.mark.parametrize("pack_name", sorted(RECORDED_PACKS))
def test_replay_passes_the_output_guardrail_without_network(make_analyzer, no_network, pack_name):
    provider = ReplayProvider.from_dir(RECORDINGS_DIR)
    result = make_analyzer(provider).analyze(load_pack(pack_name))
    assert result.outcome is AnalysisOutcome.ACCEPTED, result.attempts[-1].reason
    (record,) = result.attempts
    assert record.provider == "replay" and record.release_version == "v0.2"
    assert record.http_status == 200 and record.latency_ms == 0
    expected = json.loads((PACK_DIR / "expected.json").read_text(encoding="utf-8"))
    entry = expected["packs"][pack_name]
    assert result.output is not None
    assert str(result.output.category) in entry["acceptable_categories"]
    assert result.output.insufficient_evidence is entry["expected_insufficient_evidence"]


def test_unrecorded_pack_is_an_explicit_error_without_network_or_retry(make_analyzer, no_network):
    provider = ReplayProvider.from_dir(RECORDINGS_DIR)
    result = make_analyzer(provider).analyze(load_pack("pack-05-injection.json"))
    (record,) = result.attempts
    assert result.outcome is AnalysisOutcome.PROVIDER_ERROR
    assert record.reason == NOT_RECORDED and record.http_status is None
    assert result.category is Category.TO_INVESTIGATE


def test_replay_reply_shape():
    provider = ReplayProvider(recordings())
    assert provider.transmit("not a recorded payload").reason == NOT_RECORDED
    assert provider.transmit("not a recorded payload").kind is ReplyKind.FATAL
    assert provider.transmit(b"x").reason == "PAYLOAD_NOT_STR"  # type: ignore[arg-type]
    assert provider.name == "replay" and provider.model == "claude-opus-5-5"
    assert "v0.2" in repr(provider) and "```" not in repr(provider)
    assert REPLAY_LABEL == "REPLAY(녹화 응답)"


def test_several_recordings_of_one_pack_replay_in_record_order(make_analyzer):
    provider = ReplayProvider(recordings())
    pack = load_pack("pack-01-product-defect.json")
    by_id = {r.id: r.text for r in recordings()}
    fake_capture = FakeProvider([ok(by_id["spike-c1"])])
    make_analyzer(fake_capture).analyze(pack)
    (payload,) = fake_capture.payloads
    assert provider.has_recording(payload)
    texts = [provider.transmit(payload).text for _ in range(5)]
    assert texts == [by_id[i] for i in ("spike-c1", "spike-c6", "spike-c7", "spike-c8", "spike-c1")]


def test_blocked_recording_replays_as_platform_blocked():
    rec = Recording.from_mapping(
        sample(
            platform_guardrail={
                "blocked": True,
                "input_status": "applied",
                "input_action": "block",
                "output_status": None,
                "output_action": None,
            }
        )
    )
    provider = ReplayProvider([rec])
    reply = provider.transmit(_payload_for(rec))
    assert reply.kind is ReplyKind.PLATFORM_BLOCKED and reply.text is None
    assert reply.guardrail == PlatformGuardrail(
        blocked=True, input_status="applied", input_action="block"
    )


def _payload_for(rec: Recording) -> str:
    """The payload the guarded path transmits for the recording's pack."""
    captured: list[str] = []
    guarded_send(
        load_pack(rec.pack_file.rsplit("/", 1)[-1]),
        sanitizer=Sanitizer.from_config(SANITIZER_CONFIG, {}),
        sanitizer_config=SANITIZER_CONFIG,
        environ={},
        destination_release="test",
        send=captured.append,
        audit=lambda record: None,
    )
    (payload,) = captured
    assert payload_sha256(payload) == rec.pack_sha256
    return payload


# ------------------------------------------------------------------ format checks
@pytest.mark.parametrize(
    "changes, what",
    [
        ({"extra": 1}, "fields"),
        ({"format": "qa-agent-replay/0"}, "format"),
        ({"source": "api"}, "source"),
        ({"source": "playground"}, "release must be"),
        ({"release": NO_RELEASE}, "release must be"),
        ({"recorded_at": "2026-12-22T14:06:04"}, "recorded_at"),
        ({"recorded_at": "yesterday"}, "recorded_at"),
        ({"pack_file": "D:/x/pack.json"}, "pack_file"),
        ({"pack_file": "/abs/pack.json"}, "pack_file"),
        ({"pack_file": "tests/../../pack.json"}, "pack_file"),
        ({"pack_sha256": "ABC"}, "pack_sha256"),
        ({"http_status": 403}, "http_status"),
        ({"http_status": "200"}, "http_status"),
        ({"latency_ms": -1}, "latency_ms"),
        ({"text": "   "}, "text"),
        ({"id": "a b"}, "id"),
        ({"platform_guardrail": {"blocked": "false"}}, "platform_guardrail"),
    ],
)
def test_bad_recordings_are_rejected_without_quoting_text(changes, what):
    data = sample(**changes)
    with pytest.raises(ReplayError) as info:
        Recording.from_mapping(data, origin="x.json")
    message = str(info.value)
    assert what in message and message.startswith("x.json:")
    assert "```" not in message and "category" not in message


def test_playground_recording_with_no_release_is_accepted():
    rec = Recording.from_mapping(sample(source="playground", release=NO_RELEASE))
    assert rec.release == NO_RELEASE
    assert Recording.from_mapping(rec.to_mapping()) == rec


def test_recording_round_trip_and_format_constant():
    for rec in recordings():
        assert Recording.from_mapping(rec.to_mapping()) == rec
        assert rec.to_mapping()["format"] == REPLAY_FORMAT


def test_inconsistent_sets_are_rejected(tmp_path):
    base = Recording.from_mapping(sample())
    other = Recording.from_mapping(sample(id="spike-x", release="v0.3"))
    with pytest.raises(ReplayError, match="release"):
        ReplayProvider([base, other])
    with pytest.raises(ReplayError, match="unique"):
        ReplayProvider([base, base])
    with pytest.raises(ReplayError, match="no recordings"):
        ReplayProvider([])
    with pytest.raises(ReplayError, match="not found"):
        load_recordings(tmp_path / "missing")
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ReplayError, match="bad.json"):
        load_recordings(tmp_path)
