"""Base resolution (DEC-038 A), the memo DiffSource, ``run_ref`` parsing, failed-step logs and
the B2 pack. No network: the GitHub client is a stub that answers from a dict."""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from typing import Any

import eval_run_folders as rf
import pytest

from qa_agent.collect.github_client import GitHubError
from qa_agent.domain.models import EvidencePack
from qa_agent.eval.b2 import B2_MAX_CHARS, B2_SOURCE, B2PackError, build_b2_pack
from qa_agent.eval.changes import (
    METHOD_PR,
    METHOD_PUSH,
    PR_ANCESTOR,
    PR_HEAD_EQUAL,
    GitHubChanges,
    MemoDiff,
)
from qa_agent.eval.runs import (
    RunRefError,
    load_facts,
    parse_run_ref,
    printed_lines,
    run_dir_of,
)
from qa_agent.evidence.pack_builder import PackLimits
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
PULLS = f"/repos/{rf.LAB_REPO}/pulls"
OWNER = rf.LAB_REPO.split("/")[0]
# What GitHub answers (REV-033 B-1, GET copies): a run payload lists no PR once the PR is
# closed, and ``commits/{sha}/pulls`` leaves closed unmerged PRs out.
SAME_REPO = {"full_name": rf.LAB_REPO, "owner": {"login": OWNER}}


def _workflow_run(**fields: Any) -> dict[str, Any]:
    """One entry of ``/actions/workflows/{id}/runs`` in the real shape (push on this repo)."""
    return {
        "event": "push",
        "head_branch": "inj/sample",
        "conclusion": "success",
        "head_repository": {"full_name": rf.LAB_REPO},
    } | fields


def _pr_run(**fields: Any) -> dict[str, Any]:
    """``/actions/runs/{id}`` of a PR run in the real shape (closed PR: empty list)."""
    return {
        "event": "pull_request",
        "head_branch": "inj/sample",
        "head_sha": rf.HEAD,
        "pull_requests": [],
        "repository": SAME_REPO,
        "head_repository": SAME_REPO,
    } | fields


def _pull(number: int, head: str, **fields: Any) -> dict[str, Any]:
    """One entry of ``/pulls?state=all&head=<owner>:<branch>`` in the real shape."""
    return {
        "number": number,
        "state": "closed",
        "merged_at": None,
        "head": {"sha": head, "ref": "inj/sample", "repo": {"full_name": rf.LAB_REPO}},
        "base": {"sha": SHA["e"], "ref": "main", "repo": {"full_name": rf.LAB_REPO}},
    } | fields


def _merge_base() -> dict[str, Any]:
    return {
        f"/repos/{rf.LAB_REPO}/compare/{SHA['e']}...{rf.HEAD}": {
            "merge_base_commit": {"sha": SHA["f"]}
        }
    }


def test_push_base_is_the_previous_successful_run_on_the_branch(tmp_path: Path) -> None:
    facts = _facts(tmp_path, rf.Run(7001, event="push"))
    earlier = [
        _workflow_run(id=6999, created_at="2025-12-31T10:00:00Z", head_sha=SHA["a"]),
        _workflow_run(id=7000, created_at="2025-12-31T12:00:00Z", head_sha=SHA["b"]),
        _workflow_run(
            id=6998, created_at="2025-12-31T13:00:00Z", head_sha=SHA["c"], head_branch="other"
        ),
        _workflow_run(id=7002, created_at="2026-01-02T00:00:00Z", head_sha=SHA["d"]),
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


@pytest.mark.parametrize(
    "later",
    [
        {"conclusion": "failure"},  # REV-033 H01: only a successful run is a base
        {"event": "pull_request"},  # N-7: a PR run of a branch with the same name
        {"head_repository": {"full_name": "someone-else/example-lab"}},  # N-7: a fork's run
        {"head_repository": None},  # N-7: no head repository, not taken as this repository
    ],
)
def test_push_base_skips_failed_pr_and_fork_runs(tmp_path: Path, later: dict[str, Any]) -> None:
    facts = _facts(tmp_path, rf.Run(7001, event="push"))
    earlier = [
        _workflow_run(id=7000, created_at="2025-12-31T12:00:00Z", head_sha=SHA["b"]),
        _workflow_run(id=6997, created_at="2025-12-31T23:00:00Z", head_sha=SHA["c"]) | later,
    ]
    client = StubClient(
        {
            f"{RUNS}/7001": {"workflow_id": 55, "created_at": "2026-01-01T00:00:00Z"},
            f"/repos/{rf.LAB_REPO}/actions/workflows/55/runs": {"workflow_runs": earlier},
        }
    )
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.method) == (SHA["b"], METHOD_PUSH)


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


def test_merged_pr_is_found_through_the_head_branch(tmp_path: Path) -> None:
    """A merged PR is closed, so the run payload no longer lists it (real shape); the PR list
    of the head branch does. (Was ``test_closed_pr_is_found_through_the_commit``, whose
    premise that ``commits/{sha}/pulls`` returns closed PRs did not hold, REV-033 B-1.)"""
    facts = _facts(tmp_path, rf.Run(7001))
    merged = _pull(21, rf.HEAD, merged_at="2026-01-01T01:00:00Z")
    other_branch = _pull(22, rf.HEAD) | {"head": {"sha": rf.HEAD, "ref": "other"}}
    client = StubClient({f"{RUNS}/7001": _pr_run(), PULLS: [merged, other_branch], **_merge_base()})
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.method, result.reason) == (SHA["f"], METHOD_PR, None)
    assert (result.pull_request, result.pull_request_rule) == (21, PR_HEAD_EQUAL)
    path, params = client.requests[1]
    assert path == PULLS
    assert params == {"state": "all", "head": f"{OWNER}:inj/sample", "per_page": 100}
    assert all("/commits/" not in path for path, _ in client.requests)


# ---------------------------------------------- PR base in the real GitHub shape (REV-033 B-1)
def test_closed_unmerged_pr_with_the_run_head_is_the_pr(tmp_path: Path) -> None:
    """(a) The lab shape: every INJ PR is closed without merge and its head is the run head."""
    facts = _facts(tmp_path, rf.Run(7001))
    client = StubClient(
        {
            f"{RUNS}/7001": _pr_run(),
            f"/repos/{rf.LAB_REPO}/commits/{rf.HEAD}/pulls": [],  # what GitHub answers
            PULLS: [_pull(15, rf.HEAD)],
            **_merge_base(),
        }
    )
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.method) == (SHA["f"], METHOD_PR)
    assert (result.pull_request, result.pull_request_rule) == (15, PR_HEAD_EQUAL)


def test_pr_whose_head_moved_on_is_found_as_a_descendant(tmp_path: Path) -> None:
    """(b) SUT PR #27/#29 shape: commits were pushed after the run, so the PR head is ahead of
    the run head. A PR of the branch whose head is not a descendant is not taken."""
    facts = _facts(tmp_path, rf.Run(7001))
    compare = f"/repos/{rf.LAB_REPO}/compare/{rf.HEAD}..."
    client = StubClient(
        {
            f"{RUNS}/7001": _pr_run(),
            PULLS: [_pull(26, SHA["c"]), _pull(27, SHA["d"])],
            f"{compare}{SHA['c']}": {"status": "diverged", "ahead_by": 1, "behind_by": 2},
            f"{compare}{SHA['d']}": {"status": "ahead", "ahead_by": 8, "behind_by": 0},
            **_merge_base(),
        }
    )
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.method) == (SHA["f"], METHOD_PR)
    assert (result.pull_request, result.pull_request_rule) == (27, PR_ANCESTOR)


@pytest.mark.parametrize(
    "compare",
    [
        {"status": "behind", "ahead_by": 0, "behind_by": 3},
        {"status": "ahead", "ahead_by": 1, "behind_by": 2},  # inconsistent: still not taken
    ],
)
def test_pr_head_behind_the_run_head_is_not_taken(tmp_path: Path, compare: dict[str, Any]) -> None:
    facts = _facts(tmp_path, rf.Run(7001))
    client = StubClient(
        {
            f"{RUNS}/7001": _pr_run(),
            PULLS: [_pull(27, SHA["d"])],
            f"/repos/{rf.LAB_REPO}/compare/{rf.HEAD}...{SHA['d']}": compare,
        }
    )
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.reason) == (None, "no_pull_request")


@pytest.mark.parametrize("ancestors", [False, True])
def test_two_prs_of_the_branch_are_not_unique(tmp_path: Path, ancestors: bool) -> None:
    """(c) The branch was used for two PRs: never guess which one the run belongs to."""
    facts = _facts(tmp_path, rf.Run(7001))
    heads = [SHA["c"], SHA["d"]] if ancestors else [rf.HEAD, rf.HEAD]
    routes: dict[str, Any] = {
        f"{RUNS}/7001": _pr_run(),
        PULLS: [_pull(30, heads[0]), _pull(31, heads[1])],
    }
    for head in heads:
        routes[f"/repos/{rf.LAB_REPO}/compare/{rf.HEAD}...{head}"] = {
            "status": "ahead",
            "behind_by": 0,
        }
    client = StubClient(routes)
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.reason) == (None, "pull_request_not_unique")


@pytest.mark.parametrize(
    "head_repository",
    [{"full_name": "someone-else/example-lab", "owner": {"login": "someone-else"}}, None],
)
def test_fork_pr_run_is_refused(tmp_path: Path, head_repository: Any) -> None:
    """(d) Only a run of a branch of this repository is looked up (no PR list request)."""
    facts = _facts(tmp_path, rf.Run(7001))
    client = StubClient({f"{RUNS}/7001": _pr_run(head_repository=head_repository)})
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.reason) == (None, "pull_request_from_fork")
    assert [path for path, _ in client.requests] == [f"{RUNS}/7001"]


@pytest.mark.parametrize(
    "routes",
    [
        {f"{RUNS}/7001": _pr_run(head_repository={"full_name": rf.LAB_REPO})},  # no owner
        {
            f"{RUNS}/7001": _pr_run(),
            PULLS: [{k: v for k, v in _pull(15, rf.HEAD).items() if k != "base"}],
        },
        {f"{RUNS}/7001": {k: v for k, v in _pr_run().items() if k != "head_branch"}},
    ],
)
def test_malformed_pr_payload_fails_closed(tmp_path: Path, routes: dict[str, Any]) -> None:
    """(e) REV-033 H04: a payload without the fields read is a GitHub error, never a base."""
    facts = _facts(tmp_path, rf.Run(7001))
    result = GitHubChanges(StubClient(routes)).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.reason) == (None, "github_error:KeyError")


def test_pr_list_that_is_not_a_list_fails_closed(tmp_path: Path) -> None:
    facts = _facts(tmp_path, rf.Run(7001))
    client = StubClient({f"{RUNS}/7001": _pr_run(), PULLS: {"message": "x"}})
    result = GitHubChanges(client).base_for(facts)  # type: ignore[arg-type]
    assert (result.base, result.reason) == (None, "github_error:TypeError")


@pytest.mark.parametrize(
    ("routes", "reason"),
    [
        ({f"{RUNS}/7001": GitHubError("HTTP 500 for x", 500)}, "github_error:GitHubError"),
        ({f"{RUNS}/7001": _pr_run(), PULLS: []}, "no_pull_request"),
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


def test_b2_limit_is_the_b3_pack_limit() -> None:
    """REV-033 N-5 (B01): B2 and B3 send packs of the same size limit (TASKS ③)."""
    assert B2_MAX_CHARS == PackLimits().max_chars
    assert inspect.signature(build_b2_pack).parameters["max_chars"].default == B2_MAX_CHARS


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
