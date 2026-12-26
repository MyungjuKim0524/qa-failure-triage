"""``analyze_run(limiter=...)``: one CallLimiter across runs (T-207b REVISE 1, REV-033 SF-1).

The evaluation harness analyses many runs in one process; the per-minute cap (SEC-002, AC-040)
must count every request of that process, not restart for each run. No network: FakeProvider,
a fake clock and a recording sleep.
"""

from __future__ import annotations

from pathlib import Path

import run_folders as rf

from qa_agent.llm import CallLimiter, FakeProvider
from qa_agent.llm.limits import WINDOW_S
from qa_agent.report.cli import analyze_run, fake_answer

ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "config" / "policy.academy.toml"
SANITIZER = ROOT / "config" / "sanitizer.toml"


class Clock:
    """Fake monotonic clock; ``sleep`` advances it and records the wait."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def _analyze(tmp_path: Path, name: str, limiter: CallLimiter | None) -> int:
    run_dir = rf.make_backup(tmp_path / f"archive-{name}", rf.failing_spec())
    result = analyze_run(
        run_dir,
        tmp_path / f"out-{name}",
        llm="fake",
        provider=FakeProvider(fake_answer),
        policy_path=POLICY,
        sanitizer_config=SANITIZER,
        environ={},
        limiter=limiter,
    )
    return result.provider_calls


def test_a_given_limiter_counts_the_requests_of_every_run(tmp_path: Path) -> None:
    clock = Clock()
    shared = CallLimiter(1, monotonic=clock.monotonic, sleep=clock.sleep)
    assert _analyze(tmp_path, "a", shared) == 1
    assert clock.slept == []
    assert _analyze(tmp_path, "b", shared) == 1
    assert clock.slept == [WINDOW_S]  # the second run waited for the first run's request


def test_without_a_limiter_each_run_gets_a_new_one(tmp_path: Path, monkeypatch) -> None:
    """The default (no argument) is unchanged: a new CallLimiter per analyze_run call."""
    made: list[CallLimiter] = []
    real_init = CallLimiter.__init__

    def init(self: CallLimiter, *args: object, **kwargs: object) -> None:
        made.append(self)
        real_init(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(CallLimiter, "__init__", init)
    assert _analyze(tmp_path, "a", None) == 1
    assert _analyze(tmp_path, "b", None) == 1
    assert len(made) == 2 and made[0] is not made[1]
