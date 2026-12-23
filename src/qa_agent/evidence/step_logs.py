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


def parse_combined_log(text: str) -> Mapping[StepKey, tuple[str, ...]]:
    """Printed output lines per (job, step); the echoed command block of each step is dropped."""
    lines: dict[StepKey, list[str]] = {}
    in_command: set[StepKey] = set()
    for raw in text.splitlines():
        parts = raw.split("\t", 2)
        if len(parts) != 3:
            continue
        job, step, rest = parts
        if step == UNKNOWN_STEP or not job or not step:
            continue
        key = (job, step)
        body = _ANSI.sub("", _TIMESTAMP.sub("", rest, count=1))
        if body.startswith(_GROUP_RUN):
            in_command.add(key)
            continue
        if key in in_command:
            if body.startswith(_END_GROUP):
                in_command.discard(key)
            continue
        bucket = lines.setdefault(key, [])
        if len(bucket) < MAX_LINES_PER_STEP:
            bucket.append(body[:MAX_LINE_CHARS])
    return {key: tuple(value) for key, value in lines.items()}
