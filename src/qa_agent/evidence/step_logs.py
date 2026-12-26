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

A collected run (GitHub's log zip) has no combined log but one file per step, whose lines are
``<timestamp> <text>`` (FU-012). :func:`parse_step_logs` reads those texts with the same rule:
timestamps and ANSI codes removed, the echoed command block dropped, the same bounds.

Pure: it takes text and returns data.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

UNKNOWN_STEP = "UNKNOWN STEP"
MAX_LINES_PER_STEP = 400
MAX_LINE_CHARS = 400

_TIMESTAMP = re.compile(r"^\ufeff?\d{4}-\d{2}-\d{2}T[\d:.]+Z ?")
_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_GROUP_RUN = "##[group]Run "
_END_GROUP = "##[endgroup]"

StepKey = tuple[str, str]  # (job name, step name)


class _Printed:
    """What each step printed, under the one rule both log formats share."""

    def __init__(self) -> None:
        self._lines: dict[StepKey, list[str]] = {}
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
        bucket = self._lines.setdefault(key, [])
        if len(bucket) < MAX_LINES_PER_STEP:
            bucket.append(body[:MAX_LINE_CHARS])

    def result(self) -> dict[StepKey, tuple[str, ...]]:
        return {key: tuple(value) for key, value in self._lines.items()}


def parse_combined_log(text: str) -> Mapping[StepKey, tuple[str, ...]]:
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


def parse_step_logs(texts: Mapping[StepKey, str]) -> Mapping[StepKey, tuple[str, ...]]:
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
