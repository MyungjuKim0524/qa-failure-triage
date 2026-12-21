"""Call limits for the LLM provider (SEC-002 / AC-040).

- concurrency 1: one lock around each whole attempt (guard, request, classification),
- at most ``max_per_minute`` request starts in any 60-second window (default 20, and
  always below the platform limit of 70 per key per minute),
- exponential backoff for transient failures, honouring ``Retry-After`` up to a cap.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager

PLATFORM_LIMIT_PER_MINUTE = 70
DEFAULT_MAX_PER_MINUTE = 20
WINDOW_S = 60.0
BACKOFF_BASE_S = 2.0
BACKOFF_CAP_S = 60.0


def backoff_delay(retry_index: int, retry_after_s: float | None = None) -> float:
    """Delay before retry number ``retry_index`` (0-based): 2, 4, 8 ... seconds, capped;
    a larger ``Retry-After`` wins, also capped."""
    delay = min(BACKOFF_CAP_S, BACKOFF_BASE_S * 2**retry_index)
    if retry_after_s is not None and retry_after_s > delay:
        delay = min(BACKOFF_CAP_S, retry_after_s)
    return delay


class CallLimiter:
    """Shared by every analyzer that uses the same key (one per process is enough)."""

    def __init__(
        self,
        max_per_minute: int = DEFAULT_MAX_PER_MINUTE,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if type(max_per_minute) is not int or not 1 <= max_per_minute < PLATFORM_LIMIT_PER_MINUTE:
            raise ValueError(f"max_per_minute must be an int in 1..{PLATFORM_LIMIT_PER_MINUTE - 1}")
        self.max_per_minute = max_per_minute
        self._monotonic = monotonic
        self._sleep = sleep
        self._lock = threading.Lock()
        self._starts: deque[float] = deque()

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        """Concurrency 1: hold for the whole attempt."""
        with self._lock:
            yield

    def wait_for_slot(self) -> None:
        """Block until a request may start, then record the start. Call inside exclusive()."""
        while True:
            now = self._monotonic()
            while self._starts and now - self._starts[0] >= WINDOW_S:
                self._starts.popleft()
            if len(self._starts) < self.max_per_minute:
                self._starts.append(now)
                return
            self._sleep(WINDOW_S - (now - self._starts[0]))

    def pause(self, seconds: float) -> None:
        self._sleep(seconds)
