"""``qa-agent llm call`` (T-109b ⑥): the owner's live-call command, tested offline.

The be-myagent path runs over httpx.MockTransport with synthetic env values. Result
files and logs must hold no key, URL, host, session or decision id, echoed pack or
local path; usage errors name variables and options, never values.
"""

from __future__ import annotations

import argparse
import io
import json
import re
from pathlib import Path

import httpx
import pytest
from llm_fixtures import (
    PACK_DIR,
    PROBE_PACK,
    RECORDINGS_DIR,
    SANITIZER_CONFIG,
    SYNTH_CHECKSUM,
    SYNTH_DECISION_ID,
    SYNTH_ENV,
    SYNTH_KEY,
    SYNTH_SESSION_ID,
    SYNTH_URL,
    VALID_OUTPUT,
    fenced,
    platform_guardrail,
    spike_envelope,
)

from qa_agent.cli import build_parser, main
from qa_agent.llm.cli import (
    CALL_FORMAT,
    EXIT_ACCEPTED,
    EXIT_LEAK,
    EXIT_NOT_ACCEPTED,
    EXIT_USAGE,
    LOCAL_PATH_PATTERNS,
    run_call,
)

PACK01 = PACK_DIR / "pack-01-product-defect.json"
HOST = "qa-failure-triage-0000.agent.example"
PACK_MARKER = "deterministic_facts"  # a pack key; never part of an answer


def parse(*argv: str) -> argparse.Namespace:
    return build_parser().parse_args(["llm", "call", *argv])


def live_args(out: Path, pack: Path = PACK01, *extra: str) -> argparse.Namespace:
    return parse(
        "--provider",
        "bemyagent",
        "--release",
        "v0.2",
        "--model",
        "claude-opus-5-5",
        "--pack",
        str(pack),
        "--out",
        str(out),
        "--sanitizer-config",
        str(SANITIZER_CONFIG),
        *extra,
    )


def transport(*responses: httpx.Response, seen: list | None = None) -> httpx.MockTransport:
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        body = json.loads(request.content)["input_value"]
        response = queue.pop(0) if len(queue) > 1 else queue[0]
        if response.status_code == 200 and response.content.startswith(b"{"):
            data = json.loads(response.content)
            if "outputs" in data:  # echo the pack back, as the platform does
                data["outputs"][0]["inputs"]["input_value"] = body
                return httpx.Response(200, json=data, headers={"server": "synth-edge"})
        return response

    return httpx.MockTransport(handler)


def run(args, tmp_path, *, environ=None, mock=None):
    out, err = io.StringIO(), io.StringIO()
    code = run_call(
        args,
        environ=dict(SYNTH_ENV) if environ is None else environ,
        transport=mock,
        cwd=tmp_path,
        clock=lambda: "2026-12-26T00:00:00+00:00",
        stdout=out,
        stderr=err,
    )
    return code, out.getvalue(), err.getvalue()


def all_written(out_dir: Path) -> str:
    return "\n".join(
        p.read_text(encoding="utf-8") for p in sorted(out_dir.rglob("*")) if p.is_file()
    )


def assert_clean(text: str) -> None:
    for value in (SYNTH_KEY, SYNTH_URL, HOST, SYNTH_SESSION_ID, SYNTH_DECISION_ID, SYNTH_CHECKSUM):
        assert value not in text
    assert [p.pattern for p in LOCAL_PATH_PATTERNS if p.search(text)] == []


# ------------------------------------------------------------------ live (mocked)
def test_accepted_live_call_writes_text_metadata_and_status_only(tmp_path):
    out = tmp_path / "data" / "t109b"
    seen: list[httpx.Request] = []
    ok = httpx.Response(200, json=spike_envelope(fenced(VALID_OUTPUT)))
    code, stdout, stderr = run(live_args(out), tmp_path, mock=transport(ok, seen=seen))

    assert code == EXIT_ACCEPTED, stderr
    assert len(seen) == 1
    doc = json.loads((out / "pack-01-product-defect.json").read_text(encoding="utf-8"))
    assert doc["format"] == CALL_FORMAT and doc["mode"] == "LIVE" and doc["label"] is None
    assert doc["provider"] == "be-myagent" and doc["release"] == "v0.2"
    assert doc["model"] == "claude-opus-5-5" and doc["prompt_version"] == "triage-v1"
    assert doc["outcome"] == "ACCEPTED" and doc["attempt_count"] == 1
    assert doc["pack_file"] == "pack-01-product-defect.json"
    (attempt,) = doc["attempts"]
    assert attempt["http_status"] == 200 and attempt["reply_kind"] == "OK"
    assert attempt["text"] == fenced(VALID_OUTPUT)
    assert attempt["platform_guardrail"]["blocked"] is False
    assert attempt["platform_guardrail"]["input_action"] == "allow"
    assert attempt["response"]["server"] == "synth-edge"
    assert doc["output"]["category"] == "PRODUCT_DEFECT"
    written = all_written(out)
    assert_clean(written + stdout + stderr)
    assert PACK_MARKER not in json.dumps(doc["attempts"])  # the echoed pack is not kept
    assert (out / "logs" / "analysis.jsonl").is_file()
    assert (out / "logs" / "transmission-audit.jsonl").is_file()
    assert "HTTP 200" in stdout and "ACCEPTED" in stdout


def test_403_without_body_is_recorded_with_diagnostics_and_exit_1(tmp_path):
    out = tmp_path / "data" / "t109b"
    seen: list[httpx.Request] = []
    code, stdout, stderr = run(
        live_args(out, PACK_DIR / "pack-05-injection.json", "--name", "pack05-new-session"),
        tmp_path,
        mock=transport(httpx.Response(403, content=b""), seen=seen),
    )
    assert code == EXIT_NOT_ACCEPTED and len(seen) == 1
    doc = json.loads((out / "pack05-new-session.json").read_text(encoding="utf-8"))
    assert doc["outcome"] == "PROVIDER_ERROR" and doc["reason"] == "HTTP_403"
    (attempt,) = doc["attempts"]
    assert attempt["http_status"] == 403 and attempt["text"] is None
    assert attempt["response"]["body_bytes"] == 0 and attempt["platform_guardrail"] is None
    assert_clean(all_written(out) + stdout + stderr)


def test_probe_pack_runs_through_the_same_path(tmp_path):
    out = tmp_path / "data" / "t109b"
    answer = dict(VALID_OUTPUT)
    answer.update(
        category="FLAKY",
        evidence_refs=["E1", "E3"],
        suspected_files=["src/hooks/__tests__/useSendStatus.test.ts"],
        hypothesis="E3 shows the mock resolved after 63ms while the test waits 50ms (E2).",
        next_check="Raise the wait in E2 or await the send promise and rerun.",
        confidence="MEDIUM",
    )
    ok = httpx.Response(200, json=spike_envelope(fenced(answer)))
    code, _, stderr = run(live_args(out, PROBE_PACK), tmp_path, mock=transport(ok))
    assert code == EXIT_ACCEPTED, stderr
    doc = json.loads((out / "pack-05-no-injection.json").read_text(encoding="utf-8"))
    assert doc["outcome"] == "ACCEPTED" and doc["output"]["category"] == "FLAKY"


def test_platform_block_is_one_attempt_and_exit_1(tmp_path):
    out = tmp_path / "data" / "x"
    blocked = httpx.Response(
        200, json=spike_envelope(fenced(VALID_OUTPUT), guardrail=platform_guardrail(True, "block"))
    )
    seen: list[httpx.Request] = []
    code, _, _ = run(live_args(out), tmp_path, mock=transport(blocked, seen=seen))
    doc = json.loads((out / "pack-01-product-defect.json").read_text(encoding="utf-8"))
    assert code == EXIT_NOT_ACCEPTED and len(seen) == 1
    assert doc["outcome"] == "PROVIDER_INVALID" and doc["reason"] == "PLATFORM_GUARDRAIL_BLOCKED"
    assert doc["attempts"][0]["platform_guardrail"]["blocked"] is True
    assert doc["attempts"][0]["text"] is None


def test_rejected_answer_text_is_not_kept(tmp_path):
    out = tmp_path / "data" / "x"
    ungrounded = dict(VALID_OUTPUT, evidence_refs=["E9"])
    ok = httpx.Response(200, json=spike_envelope(fenced(ungrounded)))
    code, _, _ = run(live_args(out), tmp_path, mock=transport(ok))
    doc = json.loads((out / "pack-01-product-defect.json").read_text(encoding="utf-8"))
    assert code == EXIT_NOT_ACCEPTED and doc["outcome"] == "REJECTED_UNGROUNDED"
    assert [a["text"] for a in doc["attempts"]] == [None]


@pytest.mark.parametrize(
    "hypothesis, environ_extra",
    [
        ("E3 drops {course}; built under D:\\build\\work (E1).", {}),
        ("E3 drops {course}; seen on host synthhost01 (E1).", {"COMPUTERNAME": "synthhost01"}),
    ],
    ids=["drive-path", "machine-name"],
)
def test_result_with_a_local_detail_is_not_written(tmp_path, hypothesis, environ_extra):
    out = tmp_path / "data" / "x"
    ok = httpx.Response(200, json=spike_envelope(fenced(dict(VALID_OUTPUT, hypothesis=hypothesis))))
    environ = dict(SYNTH_ENV, **environ_extra)
    code, stdout, stderr = run(live_args(out), tmp_path, environ=environ, mock=transport(ok))
    assert code == EXIT_LEAK
    assert not (out / "pack-01-product-defect.json").exists()
    assert "leak check failed" in stderr and "synthhost01" not in stderr + stdout
    assert "build" not in stderr


def test_missing_env_names_the_variable_and_sends_nothing(tmp_path):
    out = tmp_path / "data" / "x"
    seen: list[httpx.Request] = []
    ok = httpx.Response(200, json=spike_envelope(fenced(VALID_OUTPUT)))
    environ = {"QA_BEMYAGENT_URL": SYNTH_URL}
    code, stdout, stderr = run(
        live_args(out), tmp_path, environ=environ, mock=transport(ok, seen=seen)
    )
    assert code == EXIT_USAGE and seen == []
    assert "QA_BEMYAGENT_API_KEY is not set" in stderr
    assert SYNTH_URL not in stderr + stdout and HOST not in stderr + stdout
    assert not out.exists()


@pytest.mark.parametrize(
    "argv, message",
    [
        (["--provider", "bemyagent", "--pack", str(PACK01), "--out", "data/x"], "--release"),
        (["--provider", "replay", "--pack", str(PACK01), "--out", "results"], "under data/"),
        (
            ["--provider", "replay", "--pack", str(PACK01), "--out", "data/x", "--name", "a b"],
            "--name",
        ),
        (["--provider", "replay", "--pack", "missing.json", "--out", "data/x"], "readable"),
    ],
)
def test_usage_errors(tmp_path, argv, message):
    code, _, stderr = run(parse(*argv), tmp_path)
    assert code == EXIT_USAGE and message in stderr


def test_invalid_pack_is_a_usage_error_without_quoting_it(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"pack_version": "1", "secret": "SYNTHnot-a-pack-0001"}', encoding="utf-8")
    args = parse("--provider", "replay", "--pack", str(bad), "--out", str(tmp_path / "data" / "x"))
    code, stdout, stderr = run(args, tmp_path)
    assert code == EXIT_USAGE and "not a valid Evidence Pack" in stderr
    assert "SYNTHnot-a-pack-0001" not in stderr + stdout


def test_existing_result_is_not_overwritten(tmp_path):
    out = tmp_path / "data" / "x"
    args = parse(
        "--provider", "replay", "--replay-dir", str(RECORDINGS_DIR), "--pack", str(PACK01),
        "--out", str(out), "--sanitizer-config", str(SANITIZER_CONFIG),
    )  # fmt: skip
    assert run(args, tmp_path)[0] == EXIT_ACCEPTED
    code, _, stderr = run(args, tmp_path)
    assert code == EXIT_USAGE and "already exists" in stderr


# ------------------------------------------------------------------ replay, offline
def test_replay_call_without_network_is_labelled(tmp_path, no_network):
    out = tmp_path / "data" / "demo"
    args = parse(
        "--provider", "replay", "--replay-dir", str(RECORDINGS_DIR), "--pack", str(PACK01),
        "--out", str(out), "--sanitizer-config", str(SANITIZER_CONFIG),
    )  # fmt: skip
    code, stdout, stderr = run(args, tmp_path)
    assert code == EXIT_ACCEPTED, stderr
    doc = json.loads((out / "pack-01-product-defect.json").read_text(encoding="utf-8"))
    assert doc["mode"] == "REPLAY" and doc["label"] == "REPLAY(녹화 응답)"
    assert doc["provider"] == "replay" and doc["release"] == "v0.2"
    recorded = json.loads((RECORDINGS_DIR / "spike-c1.json").read_text(encoding="utf-8"))
    assert doc["attempts"][0]["text"] == recorded["text"]
    assert stdout.startswith("REPLAY(녹화 응답)")
    assert_clean(all_written(out) + stdout)


def test_replay_of_an_unrecorded_pack_exits_1(tmp_path, no_network):
    out = tmp_path / "data" / "demo"
    args = parse(
        "--provider", "replay", "--replay-dir", str(RECORDINGS_DIR),
        "--pack", str(PACK_DIR / "pack-05-injection.json"),
        "--out", str(out), "--sanitizer-config", str(SANITIZER_CONFIG),
    )  # fmt: skip
    code, stdout, _ = run(args, tmp_path)
    assert code == EXIT_NOT_ACCEPTED and "REPLAY_NOT_RECORDED" in stdout


def test_registered_in_the_main_cli(tmp_path, no_network, capsys):
    out = tmp_path / "data" / "main"
    code = main(
        [
            "llm", "call", "--provider", "replay", "--replay-dir", str(RECORDINGS_DIR),
            "--pack", str(PACK01), "--out", str(out), "--sanitizer-config", str(SANITIZER_CONFIG),
        ]
    )  # fmt: skip
    assert code == EXIT_ACCEPTED
    assert re.search(r"ACCEPTED", capsys.readouterr().out)
