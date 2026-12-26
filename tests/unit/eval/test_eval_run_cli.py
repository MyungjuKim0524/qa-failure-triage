"""``qa-agent eval run`` on synthetic run folders (no network, no key)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import eval_run_folders as rf
import pytest

import qa_agent.eval.cli as eval_cli
from qa_agent.cli import main
from qa_agent.eval.dataset import load_dataset
from qa_agent.eval.runner import PREDICTIONS_FILE, RECORD_FILE


@pytest.fixture
def world(tmp_path: Path) -> rf.World:
    return rf.make_world(tmp_path / "world")


@pytest.fixture
def no_outside(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record any attempt to build the live provider or the GitHub client."""
    touched: list[str] = []

    def live(**_: Any) -> Any:
        touched.append("bemyagent")
        raise AssertionError("the be-myagent settings must not be read")

    def github(*_: Any, **__: Any) -> Any:
        touched.append("github")
        raise AssertionError("the GitHub client must not be built")

    monkeypatch.setattr(eval_cli.BeMyAgentProvider, "from_env", staticmethod(live))
    monkeypatch.setattr(eval_cli.GitHubClient, "from_env", staticmethod(github))
    return touched


def _argv(world: rf.World, out: Path, *extra: str) -> list[str]:
    ds = load_dataset(world.labels, world.splits)
    return [
        "eval",
        "run",
        "--labels",
        str(world.labels),
        "--splits",
        str(world.splits),
        "--labels-sha256",
        ds.labels_sha256,
        "--splits-sha256",
        ds.splits_sha256,
        "--archive-root",
        str(world.archive),
        "--inj-store",
        str(world.lab),
        "--policy",
        str(rf.POLICY),
        "--sanitizer-config",
        str(rf.SANITIZER),
        "--out",
        str(out),
        *extra,
    ]


def test_offline_baselines_then_score_twice(
    world: rf.World, tmp_path: Path, capsys: pytest.CaptureFixture[str], no_outside: list[str]
) -> None:
    out = tmp_path / "out"
    code = main(_argv(world, out, "--split", "test", "--condition", "B-CI", "--condition", "B1"))
    captured = capsys.readouterr()
    assert code == 0, captured.err
    record = json.loads((out / RECORD_FILE).read_text(encoding="utf-8"))
    assert record["status"] == "completed" and record["llm"] == "none"
    assert f"predictions sha256={record['predictions_sha256']}" in captured.out
    assert no_outside == []
    ds = load_dataset(world.labels, world.splits)
    score = [
        "eval", "score", "--labels", str(world.labels), "--splits", str(world.splits),
        "--labels-sha256", ds.labels_sha256, "--splits-sha256", ds.splits_sha256,
        "--predictions", str(out / PREDICTIONS_FILE), "--split", "test",
        "--out", str(tmp_path / "result.json"),
    ]  # fmt: skip
    assert main(score) == 0
    first = (tmp_path / "result.json").read_bytes()
    assert main(score) == 0
    assert "result unchanged" in capsys.readouterr().out
    assert (tmp_path / "result.json").read_bytes() == first


def test_live_test_split_without_confirmation_reads_nothing(
    world: rf.World, tmp_path: Path, capsys: pytest.CaptureFixture[str], no_outside: list[str]
) -> None:
    argv = _argv(
        world, tmp_path / "out", "--split", "test", "--condition", "B3", "--llm", "bemyagent",
        "--release-version", "rel-1", "--diff-source", "github",
    )  # fmt: skip
    assert main(argv) == 2
    err = capsys.readouterr().err
    assert "REFUSED" in err and "--confirm-test-split" in err
    assert no_outside == [] and not (tmp_path / "out").exists()


def test_dev_gate_refusal_reads_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], no_outside: list[str]
) -> None:
    labels = rf.default_labels()
    labels[0]["run_ref"] = "lab/7101@attempt1"
    world = rf.make_world(tmp_path / "w", labels=labels)
    argv = _argv(
        world, tmp_path / "out", "--split", "dev", "--condition", "B2", "--llm", "bemyagent",
        "--release-version", "rel-1", "--diff-source", "github",
    )  # fmt: skip
    assert main(argv) == 2
    assert "dev split gate refused" in capsys.readouterr().err
    assert no_outside == [] and not (tmp_path / "out").exists()


def test_b3_without_diff_source_is_a_usage_error(
    world: rf.World, tmp_path: Path, capsys: pytest.CaptureFixture[str], no_outside: list[str]
) -> None:
    argv = _argv(world, tmp_path / "out", "--split", "dev", "--condition", "B3", "--llm", "fake")
    assert main(argv) == 2
    assert "--diff-source github" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_changed_labels_are_refused(
    world: rf.World, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _argv(world, tmp_path / "out", "--split", "dev", "--condition", "B1")
    argv[argv.index("--labels-sha256") + 1] = "0" * 64
    assert main(argv) == 2
    assert "REFUSED" in capsys.readouterr().err and not (tmp_path / "out").exists()


def test_fake_run_through_the_cli_closes_the_client(
    world: rf.World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    closed: list[str] = []

    class Client:
        def close(self) -> None:
            closed.append("client")

    monkeypatch.setattr(eval_cli.GitHubClient, "from_env", staticmethod(lambda: Client()))
    monkeypatch.setattr(eval_cli, "GitHubChanges", lambda client: rf.FakeChanges())
    argv = _argv(
        world, tmp_path / "out", "--split", "dev", "--condition", "B-CI", "--condition", "B1",
        "--condition", "B2", "--condition", "B3", "--llm", "fake", "--repeats", "1",
        "--diff-source", "github",
    )  # fmt: skip
    assert main(argv) == 0
    record = json.loads((tmp_path / "out" / RECORD_FILE).read_text(encoding="utf-8"))
    assert record["provider"]["release_version"] == "fake-cli"
    assert record["provider_calls"] == 2 and closed == ["client"]
