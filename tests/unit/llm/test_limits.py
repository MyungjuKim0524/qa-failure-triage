"""Call limits: concurrency 1, per-minute cap below the platform limit, backoff (AC-040)."""

from __future__ import annotations

import threading
import time

import pytest
from llm_fixtures import FakeTime

from qa_agent.llm import CallLimiter, backoff_delay


def test_default_cap_is_20_per_minute():
    assert CallLimiter().max_per_minute == 20


@pytest.mark.parametrize("value", [0, -1, 70, 71, True, 20.0, "20"])
def test_cap_must_stay_below_platform_limit(value):
    with pytest.raises(ValueError):
        CallLimiter(value)


def test_69_is_the_highest_allowed_cap():
    assert CallLimiter(69).max_per_minute == 69


def test_at_most_n_starts_in_any_60_second_window():
    t = FakeTime()
    limiter = CallLimiter(3, monotonic=t.monotonic, sleep=t.sleep)
    starts = []
    for _ in range(7):
        limiter.wait_for_slot()
        starts.append(t.now)
        t.now += 1.0  # each call takes one second
    for i in range(len(starts)):
        in_window = [s for s in starts if starts[i] <= s < starts[i] + 60.0]
        assert len(in_window) <= 3
    assert starts[:3] == [1000.0, 1001.0, 1002.0]
    assert starts[3] == 1060.0  # waited until the first start left the window
    assert t.sleeps and all(s > 0 for s in t.sleeps)


def test_no_wait_below_the_cap():
    t = FakeTime()
    limiter = CallLimiter(20, monotonic=t.monotonic, sleep=t.sleep)
    for _ in range(20):
        limiter.wait_for_slot()
    assert t.sleeps == []


def test_backoff_is_exponential_and_capped():
    assert [backoff_delay(i) for i in range(3)] == [2.0, 4.0, 8.0]
    assert backoff_delay(10) == 60.0


def test_retry_after_wins_when_longer_but_is_capped():
    assert backoff_delay(0, 30.0) == 30.0
    assert backoff_delay(2, 1.0) == 8.0
    assert backoff_delay(0, 3600.0) == 60.0


def test_exclusive_allows_one_holder_at_a_time():
    limiter = CallLimiter()
    active = 0
    peak = 0
    guard = threading.Lock()

    def work():
        nonlocal active, peak
        with limiter.exclusive():
            with guard:
                active += 1
                peak = max(peak, active)
            time.sleep(0.01)
            with guard:
                active -= 1

    threads = [threading.Thread(target=work) for _ in range(6)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert peak == 1


def test_a_start_leaves_the_window_only_after_60_seconds():
    t = FakeTime()
    limiter = CallLimiter(3, monotonic=t.monotonic, sleep=t.sleep)
    for _ in range(3):
        limiter.wait_for_slot()
    t.now += 59.0  # idle time, not spent in the limiter
    limiter.wait_for_slot()
    assert t.now == 1060.0 and t.sleeps == [1.0]
