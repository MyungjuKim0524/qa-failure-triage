"""Per-step output lines from a combined CI log (``gh run view --log`` format) (T-105).

The Classifier looks for environment signatures in what a failed step *printed*. A CI log also
contains the step's own command, echoed before it runs, and for a script such as
``echo "::error::... did not become ready ..."`` that echo holds the very words a real failure
would print. Reading it would label every healthy E2E log as an environment failure, so the
echoed command block (``##[group]Run ...`` up to ``##[endgroup]``) is dropped here.

Format of one line: ``<job>\\t<step>\\t<timestamp> <text>``. Lines whose step is not known
(``UNKNOWN STEP``) cannot be attributed to a step and are skipped, so a signature is never
credited to the wrong step. The result is bounded (lines per step, characters per line); the
raw text never leaves the process (DEC-006).

Head and tail (FU-013, DEC-044): of each step's printed output (the echoed command block already
dropped) the first :data:`HEAD_LINES` and the last :data:`TAIL_LINES` lines are kept, all of them
when there are no more than both together. A failed step usually reports its error at the end
(the failing Vitest test names come after more than 3000 lines), so the tail is evidence too.
Every kept line carries its original number in the printed output, counted from 1 (DEC-038 F):
the value of each step is a :class:`StepLines`, a tuple of the kept lines whose ``numbers``
attribute holds those numbers. Where the numbers jump, lines were left out between head and tail.

A collected run (GitHub's log zip) has no combined log but one file per step, whose lines are
``<timestamp> <text>`` (FU-012). :func:`parse_step_logs` reads those texts with the same rule:
timestamps and ANSI codes removed, the echoed command block dropped, the same bounds.

Pure: it takes text and returns data.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterable, Mapping

UNKNOWN_STEP = "UNKNOWN STEP"
HEAD_LINES = 400  # first printed lines kept per step (DEC-044, fixed in advance)
TAIL_LINES = 400  # last printed lines kept per step (DEC-044, fixed in advance)
MAX_LINES_PER_STEP = HEAD_LINES + TAIL_LINES
MAX_LINE_CHARS = 400

_TIMESTAMP = re.compile(r"^\ufeff?\d{4}-\d{2}-\d{2}T[\d:.]+Z ?")
_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_GROUP_RUN = "##[group]Run "
_END_GROUP = "##[endgroup]"

StepKey = tuple[str, str]  # (job name, step name)


class StepLines(tuple[str, ...]):
    """The kept output lines of one step; ``numbers`` are their original line numbers.

    A plain tuple of strings for every reader that only looks at the text (the Classifier joins
    the kept lines). ``numbers[i]`` is the 1-based number of ``self[i]`` in the step's printed
    output (echoed command block dropped). Numbers rise; a jump marks the lines left out.
    """

    numbers: tuple[int, ...]

    def __new__(cls, lines: Iterable[str], numbers: Iterable[int]) -> StepLines:
        self = super().__new__(cls, lines)
        self.numbers = tuple(numbers)
        if len(self.numbers) != len(self) or any(
            not a < b for a, b in zip(self.numbers, self.numbers[1:], strict=False)
        ):
            raise ValueError("StepLines needs one rising line number per line")
        if self.numbers and self.numbers[0] < 1:
            raise ValueError("StepLines line numbers start at 1")
        return self

    def __reduce__(self):  # type: ignore[override]
        return (StepLines, (tuple(self), self.numbers))


class _Step:
    """Head and tail of one step's printed output (bounded: ``MAX_LINES_PER_STEP`` lines)."""

    def __init__(self) -> None:
        self.count = 0  # printed lines seen so far = number of the last one
        self.head: list[str] = []
        self.tail: deque[tuple[int, str]] = deque(maxlen=TAIL_LINES)

    def add(self, text: str) -> None:
        self.count += 1
        if len(self.head) < HEAD_LINES:
            self.head.append(text)
        else:
            self.tail.append((self.count, text))

    def lines(self) -> StepLines:
        numbers = [*range(1, len(self.head) + 1), *(n for n, _ in self.tail)]
        return StepLines([*self.head, *(t for _, t in self.tail)], numbers)


class _Printed:
    """What each step printed, under the one rule both log formats share."""

    def __init__(self) -> None:
        self._steps: dict[StepKey, _Step] = {}
        self._in_command: set[StepKey] = set()

    def add(self, key: StepKey, rest: str) -> None:
        body = _ANSI.sub("", _TIMESTAMP.sub("", rest, count=1))
        if body.startswith(_GROUP_RUN):
            self._in_command.add(key)
            return
        if key in self._in_command:
            if body.startswith(_END_GROUP):
                self._in_command.discard(key)
            return
        self._steps.setdefault(key, _Step()).add(body[:MAX_LINE_CHARS])

    def result(self) -> dict[StepKey, StepLines]:
        return {key: step.lines() for key, step in self._steps.items()}


def parse_combined_log(text: str) -> Mapping[StepKey, StepLines]:
    """Printed output lines per (job, step); the echoed command block of each step is dropped."""
    printed = _Printed()
    for raw in text.splitlines():
        parts = raw.split("\t", 2)
        if len(parts) != 3:
            continue
        job, step, rest = parts
        if step == UNKNOWN_STEP or not job or not step:
            continue
        printed.add((job, step), rest)
    return printed.result()


def parse_step_logs(texts: Mapping[StepKey, str]) -> Mapping[StepKey, StepLines]:
    """Printed output lines per (job, step) from one log text per step (FU-012).

    ``texts`` maps (job, step) to that step's own log file; each line is ``<timestamp> <text>``
    (the first may start with a byte order mark). The rule and bounds are those of
    :func:`parse_combined_log`, so the same output gives the same lines. Keys with an empty job
    or step name, or the ``UNKNOWN STEP`` name, are skipped as there.
    """
    printed = _Printed()
    for (job, step), text in texts.items():
        if step == UNKNOWN_STEP or not job or not step:
            continue
        for raw in text.splitlines():
            printed.add((job, step), raw)
    return printed.result()
