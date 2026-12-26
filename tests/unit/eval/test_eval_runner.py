"""Evaluation runner (T-207b) end to end on synthetic run folders, with fake providers only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import eval_run_folders as rf
import pytest
from pydantic import ValidationError

from qa_agent.collect.importer import import_backup
from qa_agent.collect.raw_store import RawStore
from qa_agent.domain.models import Category, EvidencePack
from qa_agent.eval import runner
from qa_agent.eval.changes import METHOD_PR, PR_ANCESTOR, BaseResult
from qa_agent.eval.dataset import Dataset, load_dataset
from qa_agent.eval.records import NO_BASE_DIFF, RUN_CLUSTER_LIMIT, load_predictions
from qa_agent.eval.runner import (
    CALLS_FILE,
    NO_BASE_DIFF_SHARE,
    PREDICTIONS_FILE,
    RECORD_FILE,
    GateError,
    RunConfig,
    RunnerError,
    RunnerUsageError,
    _output_problem,
    run_evaluation,
)
from qa_agent.eval.runs import parse_run_ref, read_role, run_dir_of
from qa_agent.eval.scorer import render_result, score
from qa_agent.llm import CallLimiter
from qa_agent.llm.fake import FakeProvider
from qa_agent.llm.provider import ProviderReply

ALL = ("B-CI", "B1", "B2", "B3")


class Factory:
    """Counts how often the runner asked for a provider (the key would be read here)."""

    def __init__(self, provider: Any | None = None) -> None:
        self.provider = provider if provider is not None else rf.fake_provider()
        self.calls = 0

    def __call__(self) -> Any:
        self.calls += 1
        return self.provider


class ChangesFactory:
    def __init__(self, changes: rf.FakeChanges | None = None) -> None:
        self.changes = changes or rf.FakeChanges()
        self.calls = 0

    def __call__(self) -> rf.FakeChanges:
        self.calls += 1
        return self.changes


@pytest.fixture
def world(tmp_path: Path) -> rf.World:
    return rf.make_world(tmp_path / "world")


def _dataset(world: rf.World) -> Dataset:
    return load_dataset(world.labels, world.splits)


def _config(world: rf.World, out: Path, split: str = "dev", **kw: Any) -> RunConfig:
    kw.setdefault("conditions", ALL)
    kw.setdefault("llm", "fake")
    kw.setdefault("repeats", 2)
    return RunConfig(
        split=split,
        out=out,
        stores=world.stores,
        policy_path=rf.POLICY,
        sanitizer_config=rf.SANITIZER,
        environ={},
        **kw,
    )


def _run(
    world: rf.World,
    out: Path,
    split: str = "dev",
    *,
    factory: Factory | None = None,
    changes: ChangesFactory | None = None,
    **kw: Any,
) -> Any:
    config = _config(world, out, split, **kw)
    llm = config.llm != "none"
    return run_evaluation(
        _dataset(world),
        config,
        provider_factory=(factory or Factory()) if llm else None,
        changes_factory=(changes or ChangesFactory()) if llm else changes,
    )


def _payload_refs(payload: str) -> list[str]:
    return [e["ref"] for e in json.loads(payload)["evidence"]]


# ------------------------------------------------------------------------ end to end
@pytest.mark.parametrize("split", ["dev", "test"])
def test_four_conditions_end_to_end_and_scored(world: rf.World, tmp_path: Path, split: str) -> None:
    factory = Factory()
    outcome = _run(world, tmp_path / "out", split, factory=factory)
    out = tmp_path / "out"
    record = json.loads((out / RECORD_FILE).read_text(encoding="utf-8"))
    assert record["status"] == "completed" and record["split"] == split
    assert record["conditions"] == list(ALL)
    assert record["repeats"] == {"B-CI": 1, "B1": 1, "B2": 2, "B3": 2}
    assert record["labels_sha256"] == _dataset(world).labels_sha256
    assert record["provider"]["release_version"] == "fake-release"
    assert record["started_at"] and record["ended_at"]

    predictions, digest = load_predictions(out / PREDICTIONS_FILE)
    assert digest == record["predictions_sha256"]
    cases = [c.case_id for c in _dataset(world).cases(split)]
    for cond, repeats in (("B-CI", 1), ("B1", 1), ("B2", 2), ("B3", 2)):
        rows = [p for p in predictions if p.condition == cond]
        assert sorted((p.repeat, p.case_id) for p in rows) == sorted(
            (r, c) for r in range(1, repeats + 1) for c in cases
        )
    result = score(_dataset(world), predictions, split=split, predictions_sha256=digest)
    assert [c.condition for c in result.conditions] == list(ALL)

    # every planned analysis was sent once (fake replies are accepted: no retries)
    sent = factory.provider.payloads
    assert len(sent) == outcome.provider_calls == sum(record["plan"].values())
    calls = [json.loads(line) for line in (out / CALLS_FILE).read_text().splitlines()]
    assert [c["seq"] for c in calls] == list(range(1, len(calls) + 1))
    order = [(c["repeat"], c["condition"]) for c in calls]
    assert order == sorted(order)  # per repeat: all of B2, then all of B3
    b2 = [p for p, c in zip(sent, calls, strict=True) if c["condition"] == "B2"]
    assert b2 and all(_payload_refs(p) == ["E1"] for p in b2)  # B2: one evidence E1
    b3 = [p for p, c in zip(sent, calls, strict=True) if c["condition"] == "B3"]
    assert all(len(_payload_refs(p)) > 1 for p in b3)


def test_rule_cases_are_never_sent_and_rows_follow_the_contract(
    world: rf.World, tmp_path: Path
) -> None:
    outcome = _run(world, tmp_path / "out", "dev")
    rows = {(p.condition, p.repeat, p.case_id): p for p in outcome.predictions}
    env, nr, llm = rows[("B3", 1, "d-env")], rows[("B3", 1, "d-nr")], rows[("B3", 1, "d-llm")]
    assert (env.category, env.handled_by, env.outcome) == (Category.ENVIRONMENT, "RULE", None)
    assert (nr.category, nr.handled_by, nr.clusters_total) == (Category.NOT_RUN, "RULE", 0)
    assert llm.handled_by == "LLM" and llm.outcome == "ACCEPTED" and llm.pack_chars
    assert rows[("B1", 1, "d-llm")].category is Category.TO_INVESTIGATE
    assert rows[("B1", 1, "d-llm")].handled_by is None and rows[("B1", 1, "d-llm")].outcome is None
    assert rows[("B-CI", 1, "d-nr")].reported_verdict == "PASS"  # CI green, check not run
    assert rows[("B1", 1, "d-nr")].reported_verdict == "BLOCKED"


def test_rerun_gives_byte_identical_predictions(world: rf.World, tmp_path: Path) -> None:
    _run(world, tmp_path / "a", "test", conditions=("B-CI", "B1"), llm="none")
    _run(world, tmp_path / "b", "test", conditions=("B-CI", "B1"), llm="none")
    a = (tmp_path / "a" / PREDICTIONS_FILE).read_bytes()
    assert a == (tmp_path / "b" / PREDICTIONS_FILE).read_bytes()
    # with every condition (scripted fake) the B-CI/B1 rows, and here the whole file, repeat
    _run(world, tmp_path / "c", "test")
    _run(world, tmp_path / "d", "test")
    c = (tmp_path / "c" / PREDICTIONS_FILE).read_bytes()
    assert c == (tmp_path / "d" / PREDICTIONS_FILE).read_bytes()
    ci_b1 = b"".join(
        line + b"\n" for line in c.splitlines() if b'"B-CI"' in line or b'"B1"' in line
    )
    assert ci_b1 == a


def test_rescoring_the_output_is_identical(world: rf.World, tmp_path: Path) -> None:
    _run(world, tmp_path / "out", "test")
    first = load_predictions(tmp_path / "out" / PREDICTIONS_FILE)
    again = load_predictions(tmp_path / "out" / PREDICTIONS_FILE)
    one = render_result(score(_dataset(world), first[0], split="test", predictions_sha256=first[1]))
    two = render_result(score(_dataset(world), again[0], split="test", predictions_sha256=again[1]))
    assert one == two


def test_pack_files_are_envelopes_not_evidence_packs(world: rf.World, tmp_path: Path) -> None:
    _run(world, tmp_path / "out", "dev", repeats=1)
    files = sorted((tmp_path / "out").rglob("pack.json")) + sorted(
        (tmp_path / "out").rglob("packs/C*.json")
    )
    assert len(files) == 2  # one B2, one B3 (d-llm)
    for path in files:
        text = path.read_text(encoding="utf-8")
        body = json.loads(text)
        assert body["split"] == "dev" and body["run_id"] == 7001
        EvidencePack.model_validate(body["pack"])
        with pytest.raises(ValidationError):  # what ``qa-agent llm call --pack`` would parse
            EvidencePack.model_validate_json(text)


# ---------------------------------------------------------------------------- dev gate
def _refused(world: rf.World, tmp_path: Path, split: str = "dev", **kw: Any) -> str:
    factory, changes = Factory(), ChangesFactory()
    kw.setdefault("llm", "bemyagent")
    kw.setdefault("release_version", "rel-1")
    with pytest.raises(GateError) as info:
        _run(world, tmp_path / "out", split, factory=factory, changes=changes, **kw)
    assert factory.calls == 0 and changes.calls == 0  # no key read, no GitHub, no request
    assert factory.provider.payloads == []
    assert not (tmp_path / "out").exists()
    return str(info.value)


def test_dev_gate_refuses_a_case_on_the_gt_real_backup(tmp_path: Path) -> None:
    labels = rf.default_labels()
    labels[1]["run_ref"] = "archive/8002@attempt1"  # d-env on a backup run
    world = rf.make_world(
        tmp_path / "w",
        labels=labels,
        archive_runs=[*rf.ARCHIVE_RUNS, rf.Run(8002, "env", role="PROBE", event="push")],
    )
    assert "d-env: run_ref names the GT-REAL backup store" in _refused(world, tmp_path)


def test_dev_gate_refuses_a_run_shared_with_the_test_split(tmp_path: Path) -> None:
    labels = rf.default_labels()
    labels[0]["run_ref"] = "lab/7101@attempt1"  # d-llm on t-llm's run
    world = rf.make_world(tmp_path / "w", labels=labels)
    assert "d-llm: its run is also a test-split or GT-REAL run" in _refused(world, tmp_path)


def test_dev_gate_refuses_a_gt_real_role_in_a_lab_run(tmp_path: Path) -> None:
    runs = [rf.Run(7001, "llm", role="RERUN"), *rf.LAB_RUNS[1:]]
    world = rf.make_world(tmp_path / "w", lab_runs=runs)
    assert "d-llm: its run folder has ROLE RERUN" in _refused(world, tmp_path)


def test_dev_gate_refuses_an_imported_backup_posing_as_a_lab_store(tmp_path: Path) -> None:
    world = rf.make_world(tmp_path / "w")
    backup = rf.write_archive(tmp_path / "other-backup", [rf.Run(7001, "llm", role="PROBE")])
    store = tmp_path / "imported"
    import_backup(backup, RawStore(store))  # collection.json with source "backup"
    for run in rf.LAB_RUNS[1:]:
        rf.write_lab_store(store, [run])
    fake = rf.World(world.root, world.labels, world.splits, store, world.archive)
    assert "d-llm: its run index is not a GitHub collection" in _refused(fake, tmp_path)


def test_dev_gate_refuses_a_lab_store_that_is_the_backup(tmp_path: Path) -> None:
    world = rf.make_world(tmp_path / "w", archive_runs=[*rf.ARCHIVE_RUNS, rf.Run(7001, "llm")])
    fake = rf.World(world.root, world.labels, world.splits, world.archive, world.archive)
    assert "inside the GT-REAL backup" in _refused(fake, tmp_path)


def test_dev_gate_lists_every_problem_and_refuses_in_fake_mode_too(tmp_path: Path) -> None:
    labels = rf.default_labels()
    labels[0]["run_ref"] = "lab/7101@attempt1"
    labels[2]["run_ref"] = "archive/8001@attempt1"
    world = rf.make_world(tmp_path / "w", labels=labels)
    message = _refused(world, tmp_path, llm="fake", release_version=None)
    assert "d-llm:" in message and "d-nr:" in message and "d-env" not in message


def test_dev_gate_opens_allow_gt_real_only_for_the_checked_runs(
    world: rf.World, tmp_path: Path
) -> None:
    # A live stand-in (bemyagent mode): collected runs have no ROLE.txt, so analyze_run sends
    # them only because the gate passed allow_gt_real=True for exactly these runs.
    factory = Factory(FakeProvider(rf.answer, release_version="rel-1"))
    outcome = _run(
        world, tmp_path / "out", "dev", factory=factory, llm="bemyagent", release_version="rel-1"
    )
    assert outcome.record["gate"]["allow_gt_real_runs"] == [7001, 7002, 7003]
    assert len(factory.provider.payloads) == outcome.provider_calls == 4


# --------------------------------------------------------------------------- test gate
def test_test_split_live_send_needs_the_confirmation(world: rf.World, tmp_path: Path) -> None:
    message = _refused(world, tmp_path, "test")
    assert "--confirm-test-split SEND-TEST-SPLIT:<release-version>" in message


@pytest.mark.parametrize(
    "value", ["SEND-TEST-SPLIT:rel-0", "send-test-split:rel-1", "SEND-TEST-SPLIT:", "yes", ""]
)
def test_test_split_refuses_a_wrong_confirmation(
    world: rf.World, tmp_path: Path, value: str
) -> None:
    _refused(world, tmp_path, "test", confirm_test_split=value)


def test_test_split_confirmed_sends_and_records_it(world: rf.World, tmp_path: Path) -> None:
    factory = Factory(FakeProvider(rf.answer, release_version="rel-1"))
    outcome = _run(
        world,
        tmp_path / "out",
        "test",
        factory=factory,
        llm="bemyagent",
        release_version="rel-1",
        confirm_test_split="SEND-TEST-SPLIT:rel-1",
        repeats=1,
    )
    gate = outcome.record["gate"]
    assert gate["test_split_confirmation"] == "SEND-TEST-SPLIT:rel-1"
    assert gate["allow_gt_real_runs"] == [7101, 7102, 8001]  # GT-REAL 8001 (ROLE FAIL) included
    assert len(factory.provider.payloads) == outcome.provider_calls == 6


def test_confirmation_is_refused_outside_a_live_test_run(world: rf.World, tmp_path: Path) -> None:
    with pytest.raises(RunnerUsageError, match="only used with --split test --llm bemyagent"):
        _run(world, tmp_path / "out", "test", confirm_test_split="SEND-TEST-SPLIT:fake-release")
    assert not (tmp_path / "out").exists()


def test_fake_mode_takes_the_fake_provider_only(world: rf.World, tmp_path: Path) -> None:
    class Live:  # a live provider under the mode name "fake" (REV-029 RC-2)
        name, release_version, prompt_version = "bemyagent", "rel-1", "triage-v1"

        def __init__(self) -> None:
            self.payloads: list[str] = []

        def transmit(self, payload: str) -> ProviderReply:
            self.payloads.append(payload)
            raise AssertionError("must not be called")

    factory = Factory(Live())
    with pytest.raises(RunnerUsageError, match="fake provider only"):
        _run(world, tmp_path / "out", "test", factory=factory)
    assert factory.provider.payloads == [] and not (tmp_path / "out").exists()


# ----------------------------------------------------------------------- not sent (DEC-041)
def test_no_base_run_is_not_sent_and_leaves_every_condition(
    world: rf.World, tmp_path: Path
) -> None:
    factory = Factory()
    changes = ChangesFactory(rf.FakeChanges(no_base={7001}))
    outcome = _run(world, tmp_path / "out", "dev", factory=factory, changes=changes)
    assert factory.provider.payloads == [] and outcome.provider_calls == 0
    rows = [p for p in outcome.predictions if p.case_id == "d-llm"]
    assert {p.condition for p in rows} == set(ALL)
    assert all(p.not_sent == NO_BASE_DIFF and p.outcome is None for p in rows)
    record = outcome.record
    assert record["not_sent"][NO_BASE_DIFF] == ["d-llm"] and record["plan"] == {"B2": 0, "B3": 0}
    run = next(r for r in record["runs"] if r["run_id"] == 7001)
    assert (run["sendable"], run["base"], run["no_base_reason"]) == (
        False,
        None,
        "no_previous_success",
    )
    assert not (tmp_path / "out" / "raw").exists()
    predictions, digest = load_predictions(tmp_path / "out" / PREDICTIONS_FILE)
    result = score(_dataset(world), predictions, split="dev", predictions_sha256=digest)
    assert result.excluded_no_base_diff == ["d-llm"]
    assert (result.n_cases, result.split_cases) == (2, 3)
    assert all(c.n_cases == 2 for c in result.conditions)
    b3 = next(c for c in result.conditions if c.condition == "B3").per_repeat[0]
    assert (b3.llm_attempts, b3.evidence_valid_rate) == (0, None)


def test_a_failing_diff_counts_as_no_diff(world: rf.World, tmp_path: Path) -> None:
    factory = Factory()
    changes = ChangesFactory(rf.FakeChanges(diff_fails=True))
    outcome = _run(world, tmp_path / "out", "test", factory=factory, changes=changes)
    assert factory.provider.payloads == []
    assert outcome.record["not_sent"][NO_BASE_DIFF] == ["r-real", "t-llm", "t-two"]
    assert {r["diff_reason"] for r in outcome.record["runs"]} == {"diff_error:RuntimeError"}


def test_cluster_limit_case_abstains_in_b3(tmp_path: Path) -> None:
    labels = rf.default_labels()
    labels[0]["test_key"] = f"{rf.VITEST_FILE}::{rf.EXTRA_PREFIX}20"  # the 22nd LLM cluster
    runs = [rf.Run(7001, "llm", extra_failures=21), *rf.LAB_RUNS[1:]]
    world = rf.make_world(tmp_path / "w", labels=labels, lab_runs=runs)
    factory = Factory()
    outcome = _run(world, tmp_path / "out", "dev", factory=factory, repeats=1)
    rows = {(p.condition, p.case_id): p for p in outcome.predictions}
    b3, b2 = rows[("B3", "d-llm")], rows[("B2", "d-llm")]
    assert (b3.not_sent, b3.category, b3.handled_by) == (
        RUN_CLUSTER_LIMIT,
        Category.TO_INVESTIGATE,
        "LLM",
    )
    assert b2.not_sent is None and b2.outcome == "ACCEPTED"  # B2 sends one pack per case
    assert outcome.record["not_sent"][RUN_CLUSTER_LIMIT] == {"B3 r1": ["d-llm"]}
    assert outcome.provider_calls == 1 + 20  # B2 one case, B3 stops at 20 clusters
    predictions, digest = load_predictions(tmp_path / "out" / PREDICTIONS_FILE)
    result = score(_dataset(world), predictions, split="dev", predictions_sha256=digest)
    rep = next(c for c in result.conditions if c.condition == "B3").per_repeat[0]
    assert rep.n == 3 and rep.cluster_limit_cases == ["d-llm"] and rep.llm_attempts == 0
    assert rep.classification is not None and rep.classification.abstained == 1


# ------------------------------------------------------------------- output and inputs
def test_output_folder_reuse_is_refused(world: rf.World, tmp_path: Path) -> None:
    _run(world, tmp_path / "out", "dev", conditions=("B-CI",), llm="none")
    before = {p: p.read_bytes() for p in (tmp_path / "out").rglob("*") if p.is_file()}
    with pytest.raises(RunnerUsageError, match="not empty"):
        _run(world, tmp_path / "out", "dev", conditions=("B-CI",), llm="none")
    after = {p: p.read_bytes() for p in (tmp_path / "out").rglob("*") if p.is_file()}
    assert before == after


def test_output_location_rules(world: rf.World, tmp_path: Path) -> None:
    stores = world.stores
    assert "store" in str(_output_problem(world.lab / "out", stores))
    assert "store" in str(_output_problem(world.root, stores))  # around a store
    assert "evidence-archive" in str(_output_problem(tmp_path / "evidence-archive" / "x", stores))
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    assert "Git work tree" in str(_output_problem(repo / "out", stores))
    assert _output_problem(repo / "data" / "eval" / "out", stores) is None
    (tmp_path / "file").write_text("x")
    assert "not a folder" in str(_output_problem(tmp_path / "file", stores))


def test_unmatched_case_stops_before_any_request(tmp_path: Path) -> None:
    labels = rf.default_labels()
    labels[0]["test_key"] = "suite::no_such_test"
    labels[2]["test_key"] = "check::no-such-check"
    world = rf.make_world(tmp_path / "w", labels=labels)
    factory = Factory()
    with pytest.raises(RunnerError) as info:
        _run(world, tmp_path / "out", "dev", factory=factory)
    assert "d-llm: no failure cluster" in str(info.value)
    assert "d-nr: test_key names an unknown check" in str(info.value)
    assert factory.provider.payloads == []
    record = json.loads((tmp_path / "out" / RECORD_FILE).read_text(encoding="utf-8"))
    assert record["status"] == "failed" and not (tmp_path / "out" / PREDICTIONS_FILE).exists()


def test_label_must_name_the_latest_attempt(tmp_path: Path) -> None:
    labels = rf.default_labels()
    labels[0]["run_ref"] = "lab/7001@attempt2"
    world = rf.make_world(tmp_path / "w", labels=labels)
    factory = Factory()
    with pytest.raises(RunnerError, match="latest attempt is 1"):
        _run(world, tmp_path / "out", "dev", factory=factory)
    assert factory.provider.payloads == []


@pytest.mark.parametrize(
    "ref", ["7001", "lab/7001", "lab/7001@attempt0", "store/7001@attempt1", "lab/7001@attempts2-1"]
)
def test_malformed_run_ref_is_a_usage_error(tmp_path: Path, ref: str) -> None:
    labels = rf.default_labels()
    labels[0]["run_ref"] = ref
    world = rf.make_world(tmp_path / "w", labels=labels)
    with pytest.raises(RunnerUsageError, match="unusable run_ref"):
        _run(world, tmp_path / "out", "dev")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    ("kw", "message"),
    [
        ({"conditions": ("B3",), "llm": "none"}, "need --llm fake"),
        ({"conditions": ("B1",), "llm": "fake"}, "only used with B2 or B3"),
        ({"repeats": 0}, "--repeats"),
        ({"repeats": 11}, "--repeats"),
        ({"conditions": ("B0",)}, "--condition"),
        ({"llm": "bemyagent"}, "--release-version is required"),
        ({"release_version": "rel-1"}, "only used with --llm bemyagent"),
    ],
)
def test_usage_errors_create_nothing(
    world: rf.World, tmp_path: Path, kw: dict[str, Any], message: str
) -> None:
    factory = Factory()
    with pytest.raises(RunnerUsageError, match=message):
        config = _config(world, tmp_path / "out", **kw)
        run_evaluation(
            _dataset(world), config, provider_factory=factory, changes_factory=ChangesFactory()
        )
    assert factory.calls == 0 and not (tmp_path / "out").exists()


def test_b2_and_b3_need_a_change_source(world: rf.World, tmp_path: Path) -> None:
    with pytest.raises(RunnerUsageError, match="--diff-source github"):
        run_evaluation(
            _dataset(world), _config(world, tmp_path / "out"), provider_factory=Factory()
        )


# ------------------------------------------------------------- REVISE 1 (REV-033 SF-1, nits)
def test_one_call_limiter_is_shared_by_every_b2_and_b3_analysis(
    world: rf.World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SF-1 (SEC-002, AC-040): the per-minute cap holds across the whole evaluation, so every
    B2 analyzer and every B3 analyze_run get the same CallLimiter object."""
    seen: list[tuple[str, Any]] = []
    real_analyzer, real_analyze_run = runner.TriageAnalyzer, runner.analyze_run

    def analyzer(*args: Any, **kwargs: Any) -> Any:
        seen.append(("B2", kwargs["limiter"]))
        return real_analyzer(*args, **kwargs)

    def analyze(*args: Any, **kwargs: Any) -> Any:
        if kwargs.get("llm") != "none":
            seen.append(("B3", kwargs["limiter"]))
        return real_analyze_run(*args, **kwargs)

    monkeypatch.setattr(runner, "TriageAnalyzer", analyzer)
    monkeypatch.setattr(runner, "analyze_run", analyze)
    outcome = _run(world, tmp_path / "out", "test", repeats=2)
    kinds = [kind for kind, _ in seen]
    assert kinds.count("B2") == 2 * 3 and kinds.count("B3") == 2 * 3  # 3 LLM cases, 3 runs
    limiters = {id(limiter) for _, limiter in seen}
    assert len(limiters) == 1 and isinstance(seen[0][1], CallLimiter)
    assert outcome.provider_calls == 12


def test_dev_gate_refuses_an_unknown_role(tmp_path: Path) -> None:
    """REV-033 N-5 (G05): only SENDABLE roles pass; an unknown one is refused, not ignored."""
    runs = [rf.Run(7001, "llm", role="BOGUS"), *rf.LAB_RUNS[1:]]
    world = rf.make_world(tmp_path / "w", lab_runs=runs)
    assert "d-llm: its run folder has ROLE unknown" in _refused(world, tmp_path)


def test_dev_gate_refuses_a_role_file_that_cannot_be_read(tmp_path: Path) -> None:
    """REV-033 N-1: a ROLE.txt that exists but cannot be read (here a folder) is refused."""
    world = rf.make_world(tmp_path / "w")
    ref = parse_run_ref("lab/7001@attempt1")
    (run_dir_of(ref, world.stores) / "ROLE.txt").mkdir()
    assert read_role(run_dir_of(ref, world.stores)) == ""
    assert "d-llm: its run folder has ROLE unknown" in _refused(world, tmp_path)


def test_provider_release_must_be_the_release_version(world: rf.World, tmp_path: Path) -> None:
    """REV-033 N-5 (A05): the record names the release that answered, so they must agree."""
    factory = Factory(FakeProvider(rf.answer, release_version="rel-2"))
    with pytest.raises(RunnerUsageError, match="provider's release is not --release-version"):
        _run(
            world,
            tmp_path / "out",
            "dev",
            factory=factory,
            llm="bemyagent",
            release_version="rel-1",
        )
    assert factory.provider.payloads == [] and not (tmp_path / "out").exists()


@pytest.mark.parametrize(("no_base", "exceeds"), [(set(), False), ({7001}, True)])
def test_no_base_diff_share_is_recorded_and_flagged_over_a_third(
    world: rf.World, tmp_path: Path, no_base: set[int], exceeds: bool
) -> None:
    """REV-033 N-4 (DEC-041 re-review): the share is in run.json; the run still completes."""
    changes = ChangesFactory(rf.FakeChanges(no_base=no_base))
    outcome = _run(world, tmp_path / "out", "dev", changes=changes, repeats=1)
    share = outcome.record[NO_BASE_DIFF_SHARE]
    assert share == {"no_base_diff": len(no_base), "llm_cases": 1, "exceeds_one_third": exceeds}
    assert outcome.record["status"] == "completed"


def test_offline_run_has_no_no_base_diff_share(world: rf.World, tmp_path: Path) -> None:
    outcome = _run(world, tmp_path / "out", "dev", conditions=("B-CI", "B1"), llm="none")
    assert NO_BASE_DIFF_SHARE not in outcome.record  # the change source was not consulted


def test_run_record_names_the_pull_request_and_the_rule(world: rf.World, tmp_path: Path) -> None:
    """REV-033 B-1: run.json keeps which PR gave the base and by which rule."""

    class PrChanges(rf.FakeChanges):
        def base_for(self, facts: Any) -> BaseResult:
            return BaseResult(rf.BASE, METHOD_PR, None, 15, PR_ANCESTOR)

    changes = ChangesFactory(PrChanges())
    outcome = _run(world, tmp_path / "out", "dev", changes=changes, repeats=1)
    runs = outcome.record["runs"]
    assert {(r["pull_request"], r["pull_request_rule"]) for r in runs} == {(15, PR_ANCESTOR)}
