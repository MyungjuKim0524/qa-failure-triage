"""Base resolution (DEC-038 A), the memo DiffSource, ``run_ref`` parsing, failed-step logs and
the B2 pack. No network: the GitHub client is a stub that answers from a dict."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import eval_run_folders as rf
import pytest

from qa_agent.collect.github_client import GitHubError
from qa_agent.domain.models import EvidencePack
from qa_agent.eval.b2 import B2_MAX_CHARS, B2_SOURCE, B2PackError, build_b2_pack
from qa_agent.eval.changes import METHOD_PR, METHOD_PUSH, GitHubChanges, MemoDiff
from qa_agent.eval.runs import (
    RunRefError,
    load_facts,
    parse_run_ref,
    printed_lines,
    run_dir_of,
)
from qa_agent.guardrails.sanitizer import Sanitizer

SHA = {k: k * 40 for k in "abcdef"}


class StubClient:
    """``get_json`` answers from ``routes`` (path -> value or exception); records requests."""

    def __init__(self, routes: dict[str, Any]) -> None:
        self.routes = routes
        self.requests: list[tuple[str, dict[str, Any] | None]] = []

    def get_json(self, path: str, *, params: dict[str, Any] | None = None) -> Any:
        self.requests.append((path, params))
        value = self.routes[path]
        if isinstance(value, Exception):
            raise value
        return value


def _facts(tmp_path: Path, run: rf.Run) -> Any:
    store = rf.write_lab_store(tmp_path / "lab", [run])
    ref = parse_run_ref(f"lab/{run.run_id}@attempt1")
    return load_facts(ref, run_dir_of(ref, {"lab": store}), tmp_path / "work")


RUNS = f"/repos/{rf.LAB_REPO}/actions/runs"


def test_push_base_is_the_previous_successful_run_on_the_branch(tmp_path: Path) -> None:
    facts = _facts(tmp_path, rf.Run(7001, event="push"))
    earlier = [
        {
            "id": 6999,
            "created_at": "2025-12-31T10:00:00Z",
            "head_sha": SHA["a"],
            "head_branch": "inj/sample",
            "conclusion": "success",
        },
        {
            "id": 7000,
            "created_at": "2025-12-31T12:00:00Z",
            "head_sha": SHA["b"],
            "head_branch": "inj/sample",
            "conclusion": "success",
        },
        {
            "id": 6998,
            "created_at": "2025-12-31T13:00:00Z",
            "head_sha": SHA["c"],
            "head_branch": "other",
            "conclusion": "success",
        },
        {
            "id": 7002,
            "created_at": "2026-01-02T00:00:00Z",
            "head_sha": SHA["d"],
            "head_branch": "inj/sample",
            "conclusion": "success",
        },
    ]
    client = StubClient(
        {
            f"{RUNS}/7001": {"workflow_id": 55, "created_at": "2026-01-01T00:00:00Z"},
            f"/repos/{rf.LAB_REPO}/actions/workflows/55/runs": {"workflow_runs": earlier},
        }
    )
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.method, result.reason) == (SHA["b"], METHOD_PUSH, None)
    params = client.requests[1][1]
    assert params is not None
    assert params["branch"] == "inj/sample" and params["status"] == "success"
    assert params["created"] == "<2026-01-01T00:00:00Z"


def test_push_without_an_earlier_success_has_no_base(tmp_path: Path) -> None:
    facts = _facts(tmp_path, rf.Run(7001, event="push"))
    client = StubClient(
        {
            f"{RUNS}/7001": {"workflow_id": 55, "created_at": "2026-01-01T00:00:00Z"},
            f"/repos/{rf.LAB_REPO}/actions/workflows/55/runs": {"workflow_runs": []},
        }
    )
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.reason) == (None, "no_previous_success")


def test_pr_base_is_the_merge_base(tmp_path: Path) -> None:
    facts = _facts(tmp_path, rf.Run(7001))
    pr = {"head": {"sha": rf.HEAD}, "base": {"sha": SHA["e"], "ref": "main"}}
    client = StubClient(
        {
            f"{RUNS}/7001": {"pull_requests": [pr]},
            f"/repos/{rf.LAB_REPO}/compare/{SHA['e']}...{rf.HEAD}": {
                "merge_base_commit": {"sha": SHA["f"]}
            },
        }
    )
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.method) == (SHA["f"], METHOD_PR)


def test_closed_pr_is_found_through_the_commit(tmp_path: Path) -> None:
    facts = _facts(tmp_path, rf.Run(7001))
    pr = {"head": {"sha": rf.HEAD}, "base": {"sha": SHA["e"]}}
    client = StubClient(
        {
            f"{RUNS}/7001": {"pull_requests": []},
            f"/repos/{rf.LAB_REPO}/commits/{rf.HEAD}/pulls": [pr, {"head": {"sha": SHA["a"]}}],
            f"/repos/{rf.LAB_REPO}/compare/{SHA['e']}...{rf.HEAD}": {
                "merge_base_commit": {"sha": SHA["f"]}
            },
        }
    )
    assert GitHubChanges(client).base_for(facts).base == SHA["f"]  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("routes", "reason"),
    [
        ({f"{RUNS}/7001": GitHubError("HTTP 500 for x", 500)}, "github_error:GitHubError"),
        (
            {
                f"{RUNS}/7001": {"pull_requests": []},
                f"/repos/{rf.LAB_REPO}/commits/{rf.HEAD}/pulls": [],
            },
            "no_pull_request",
        ),
        (
            {f"{RUNS}/7001": {"pull_requests": [{"head": {"sha": rf.HEAD}, "base": {"sha": "x"}}]}},
            "pull_request_base_not_a_sha",
        ),
    ],
)
def test_pr_problems_mean_no_base(tmp_path: Path, routes: dict[str, Any], reason: str) -> None:
    facts = _facts(tmp_path, rf.Run(7001))
    result = GitHubChanges(StubClient(routes)).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.reason) == (None, reason)


def test_other_events_have_no_base(tmp_path: Path) -> None:
    facts = _facts(tmp_path, rf.Run(7001, event="workflow_dispatch"))
    client = StubClient({})
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert result.reason == "unsupported_event:workflow_dispatch" and client.requests == []


def test_memo_diff_asks_once_and_replays_errors() -> None:
    calls: list[tuple[str, ...]] = []
    memo = MemoDiff(rf.FakeDiff(calls))
    first = memo.changed_files(SHA["a"], SHA["b"])
    assert memo.changed_files(SHA["a"], SHA["b"]) == first
    memo.file_text(SHA["b"], "x.ts")
    memo.file_text(SHA["b"], "x.ts")
    assert calls == [("changed_files", SHA["a"], SHA["b"]), ("file_text", "x.ts")]
    failing = MemoDiff(rf.FakeDiff(calls, fail=True))
    for _ in range(2):
        with pytest.raises(RuntimeError):
            failing.changed_files(SHA["a"], SHA["b"])
    assert calls.count(("changed_files", SHA["a"], SHA["b"])) == 2  # once per source


# -------------------------------------------------------------------------- runs.py
@pytest.mark.parametrize(
    ("text", "parts"),
    [
        ("lab/51308571815@attempt1", ("lab", 51308571815, 1, 1)),
        ("archive/50027729111@attempts1-2", ("archive", 50027729111, 1, 2)),
    ],
)
def test_run_ref_forms(text: str, parts: tuple[object, ...]) -> None:
    ref = parse_run_ref(text)
    assert (ref.store, ref.run_id, ref.first_attempt, ref.last_attempt) == parts


@pytest.mark.parametrize(
    "text",
    ["lab/1@attempt", "lab/01@attempt1", "lab/1@attempt1 ", "../1@attempt1", "lab/1@attempts3-2"],
)
def test_bad_run_refs(text: str) -> None:
    with pytest.raises(RunRefError):
        parse_run_ref(text)


def test_printed_lines_drop_timestamps_colours_and_the_echoed_command() -> None:
    lines = [
        "2026-01-01T00:00:01.0000000Z start",
        "2026-01-01T00:00:02.0000000Z ##[group]Run echo '::error::did not become ready'",
        "2026-01-01T00:00:02.1000000Z echo '::error::did not become ready'",
        "2026-01-01T00:00:02.2000000Z ##[endgroup]",
        "2026-01-01T00:00:03.0000000Z \x1b[31mFAIL\x1b[0m x" + "y" * 500,
    ]
    out = printed_lines(lines)
    assert out[0] == "start" and len(out) == 2
    assert out[1].startswith("FAIL x") and len(out[1]) == 400


def test_failure_log_is_the_same_for_a_collected_run_and_a_backup(tmp_path: Path) -> None:
    run = rf.Run(7001, "two", role="PROBE", log_lines=["expected 'saved'"])
    collected = _facts(tmp_path / "c", run)
    archive = rf.write_archive(tmp_path / "a", [run])
    ref = parse_run_ref("archive/7001@attempt1")
    backup = load_facts(ref, run_dir_of(ref, {"archive": archive}), tmp_path / "work")
    assert collected.kind == "collected" and backup.kind == "backup"
    assert collected.failure_log == backup.failure_log
    assert (
        collected.failed_steps
        == backup.failed_steps
        == (
            "Backend/Run integration tests",
            "Frontend/Run Vitest",
        )
    )
    assert "npx vitest run --reporter" not in collected.failure_log  # echoed command dropped
    assert collected.failure_log.endswith("expected 'saved'")
    assert backup.role == "PROBE" and collected.raw_log_chars > len(collected.failure_log)


def test_backup_log_without_step_names_falls_back_to_the_failed_job(tmp_path: Path) -> None:
    run = rf.Run(7001, "llm", role="FAIL", log_lines=["expected 'saved'"])
    named = rf.write_archive(tmp_path / "named", [run])
    bare = rf.write_archive(
        tmp_path / "bare", [rf.Run(7001, "llm", role="FAIL", log_lines=["expected 'saved'"],
                                   unattributed_log=True)]
    )  # fmt: skip
    ref = parse_run_ref("archive/7001@attempt1")
    a = load_facts(ref, run_dir_of(ref, {"archive": named}), tmp_path / "w1")
    b = load_facts(ref, run_dir_of(ref, {"archive": bare}), tmp_path / "w2")
    assert (a.failure_log_source, b.failure_log_source) == ("steps", "job_unattributed")
    assert b.failure_log.endswith("expected 'saved'")
    assert "start Set up job" in b.failure_log  # the whole job, not only the failed step
    assert "start Run unit tests" not in b.failure_log  # other jobs stay out


def test_a_run_without_failed_steps_has_no_failure_log(tmp_path: Path) -> None:
    facts = _facts(tmp_path, rf.Run(7003, "not_run"))
    assert (facts.failure_log, facts.failure_log_source, facts.raw_log_chars) == ("", "none", 0)


# ------------------------------------------------------------------------------ B2
def _skeleton() -> EvidencePack:
    return EvidencePack.model_validate(
        {
            "cluster": {"test_key": "vitest::a::b::c", "tool": "vitest", "occurrences": 1},
            "deterministic_facts": {
                "check_status": "FAIL",
                "attempts": [{"n": 1, "status": "FAILED"}],
                "changed_files_count": 1,
            },
            "evidence": [
                {"ref": "E1", "kind": "failure_message", "source": "junit:x", "text": "t"}
            ],
            "allowed_categories": ["PRODUCT_DEFECT", "TO_INVESTIGATE"],
        }
    )


def _sanitizer() -> Sanitizer:
    return Sanitizer.from_config(rf.SANITIZER, {})


def test_b2_pack_keeps_the_tail_within_the_b3_limit() -> None:
    log = "\n".join(f"line {n:05d} " + "x" * 80 for n in range(3000))
    built = build_b2_pack(_skeleton(), log, _sanitizer())
    assert built.size_chars == len(built.pack.model_dump_json()) <= B2_MAX_CHARS
    assert built.size_chars > B2_MAX_CHARS - 200  # cut by whole lines, not far below
    (item,) = built.pack.evidence
    assert (item.ref, item.kind, item.source) == ("E1", "log_excerpt", B2_SOURCE)
    assert item.text.endswith("line 02999 " + "x" * 80) and "line 00000" not in item.text
    assert built.pack.cluster == _skeleton().cluster
    assert built.pack.deterministic_facts == _skeleton().deterministic_facts


def test_b2_pack_masks_before_it_cuts_and_is_a_fixed_point() -> None:
    secret = "https://synth-user:synth-pass-0000@db.example.invalid/x"
    log = "\n".join([f"connect {secret}"] * 3 + ["y" * 90] * 500 + [f"retry {secret}"])
    built = build_b2_pack(_skeleton(), log, _sanitizer())
    text = built.pack.model_dump_json()
    assert "synth-pass-0000" not in text and "[MASKED:" in text and built.mask_count >= 4
    again, _ = _sanitizer().sanitize_pack(built.pack)
    assert again == built.pack


def test_b2_pack_refuses_an_empty_log() -> None:
    with pytest.raises(B2PackError):
        build_b2_pack(_skeleton(), "  \n", _sanitizer())


def test_b2_pack_refuses_a_skeleton_over_the_limit() -> None:
    with pytest.raises(B2PackError):
        build_b2_pack(_skeleton(), "a\nb", _sanitizer(), max_chars=100)


def test_run_payload_never_leaves_a_synthetic_secret(tmp_path: Path) -> None:
    secret = "https://synth-user:synth-pass-1111@db.example.invalid/x"
    runs = [rf.Run(7001, "llm", log_lines=[f"connecting to {secret}"]), *rf.LAB_RUNS[1:]]
    world = rf.make_world(tmp_path / "w", lab_runs=runs)
    from qa_agent.eval.dataset import load_dataset
    from qa_agent.eval.runner import RunConfig, run_evaluation

    provider = rf.fake_provider()
    run_evaluation(
        load_dataset(world.labels, world.splits),
        RunConfig(
            split="dev",
            conditions=("B2", "B3"),
            out=tmp_path / "out",
            stores=world.stores,
            repeats=1,
            llm="fake",
            policy_path=rf.POLICY,
            sanitizer_config=rf.SANITIZER,
            environ={},
        ),
        provider_factory=lambda: provider,
        changes_factory=rf.FakeChanges,
    )
    assert provider.payloads and all("synth-pass-1111" not in p for p in provider.payloads)
    b2 = [p for p in provider.payloads if [e["ref"] for e in json.loads(p)["evidence"]] == ["E1"]]
    assert b2 and "[MASKED:" in b2[0]
    for path in (tmp_path / "out").rglob("*"):
        if path.is_file():
            assert b"synth-pass-1111" not in path.read_bytes(), path.name
