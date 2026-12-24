"""Input guardrail Sanitizer (PRIV-001, AC-034).

Masks every detector finding with ``[MASKED:<KIND>]`` and reports how many
values of each kind were masked. In each pass all detectors scan the same text and
the union of their spans is masked in one step (FU-006), so one detector's marker never
hides a value from another. Counts are the only thing reported about the masked
content; values are never returned, logged or stored.

Configuration (``config/sanitizer.toml``) can only *add* protection: it names the
environment variables whose values are secrets. Detector patterns and reserved
email domains are fixed in code so a config edit cannot weaken the guardrail.
"""

from __future__ import annotations

import os
import re
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from qa_agent.domain.models import EvidencePack
from qa_agent.guardrails.detectors import (
    Detector,
    DetectorKind,
    Finding,
    build_detectors,
    count_by_kind,
    detect,
    marker,
    marker_spans,
)

CONFIG_VERSION = 1
_ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")

# Masking passes per text for the input Sanitizer (FU-006). On the FU-005 review fuzz
# set (20,000 synthetic texts) no text needed more than 3; anything still found after
# the last pass is a residual finding and blocks the send (fail closed).
MAX_PASSES = 3


class SanitizerConfigError(ValueError):
    """Invalid sanitizer configuration. Callers must not fall back to sending."""


@dataclass(frozen=True)
class SanitizeReport:
    """Mask counts per detector kind. Contains no masked values."""

    mask_counts: Mapping[str, int] = field(default_factory=dict)

    @property
    def mask_count(self) -> int:
        return sum(self.mask_counts.values())

    def merged(self, other: SanitizeReport) -> SanitizeReport:
        counts = dict(self.mask_counts)
        for kind, n in other.mask_counts.items():
            counts[kind] = counts.get(kind, 0) + n
        return SanitizeReport(dict(sorted(counts.items())))


class Sanitizer:
    def __init__(self, detectors: Sequence[Detector], *, max_passes: int = MAX_PASSES) -> None:
        if not detectors:
            raise SanitizerConfigError("sanitizer needs at least one detector")
        if type(max_passes) is not int or max_passes < 1:
            raise SanitizerConfigError("max_passes must be a positive integer")
        self._detectors = tuple(detectors)
        self._max_passes = max_passes

    @classmethod
    def from_secret_values(cls, secret_values: Sequence[str] = ()) -> Sanitizer:
        return cls(build_detectors(secret_values))

    @classmethod
    def from_config(cls, path: Path, environ: Mapping[str, str] | None = None) -> Sanitizer:
        """Load ``sanitizer.toml``; secret values are read from ``environ`` (default os.environ)."""
        return cls(detectors_from_config(path, environ))

    @property
    def detectors(self) -> tuple[Detector, ...]:
        return self._detectors

    def detect(self, text: str) -> list[Finding]:
        """Residual check: every unmasked finding of every detector."""
        return detect(text, self._detectors)

    def sanitize_text(self, text: str) -> tuple[str, SanitizeReport]:
        """Mask the union of every detector's findings, pass by pass (FU-006).

        In each pass every detector scans the same text, so no detector's marker can
        hide text from another one (a user name that runs over "token" in
        ``/c/Users/<name> token=<value>`` no longer stops the key=value rule from seeing
        the value). Overlapping spans are merged and masked once; spans that only touch
        stay separate. A merged span is named after its longest finding, and on equal
        length after the earlier detector in :attr:`detectors` order.

        A marker can make new text detectable (a ']' before "/c/Users/<name>", the
        label "SECRET_KV" read as a key in "...=[MASKED:SECRET_KV] :: x"), so the
        masked text is scanned again, up to ``max_passes`` passes (default
        :data:`MAX_PASSES`). Whatever is still found after that is left to the caller's
        residual check: the input gate blocks the send, the output Validator (one pass)
        rejects the answer.

        Counts: each marker this call wrote and that is still in the result counts once,
        under its kind (a marker absorbed into a later pass's span is not counted).
        """
        written: list[Finding] = []
        for _ in range(self._max_passes):
            merged = merge_findings(text, self._detectors)
            if not merged:
                break
            text, written = _apply_markers(text, merged, written)
        return text, SanitizeReport(count_by_kind(written))

    def sanitize_pack(self, pack: EvidencePack) -> tuple[EvidencePack, SanitizeReport]:
        """Mask every string in the pack and re-validate it against the contract."""
        report = SanitizeReport()

        def walk(node: Any) -> Any:
            nonlocal report
            if isinstance(node, str):
                masked, part = self.sanitize_text(node)
                report = report.merged(part)
                return masked
            if isinstance(node, list):
                return [walk(item) for item in node]
            if isinstance(node, dict):
                return {key: walk(value) for key, value in node.items()}
            return node

        data = walk(pack.model_dump(mode="json"))
        return EvidencePack.model_validate(data), report


def merge_findings(text: str, detectors: Sequence[Detector]) -> list[Finding]:
    """Findings of all ``detectors`` on ``text``, overlapping spans merged (sorted, disjoint).

    The kind of a merged span is that of its longest member finding; ties go to the
    detector that comes first in ``detectors``. A marker already in ``text`` that a
    finding overlaps is taken into the span whole, so a marker is never cut in two;
    markers extend a span but never name it.
    """
    entries: list[tuple[int, int, int, DetectorKind | None]] = [
        (f.start, f.end, rank, f.kind)
        for rank, detector in enumerate(detectors)
        for f in detector.find(text)
    ]
    if not entries:
        return []
    entries.extend((start, end, len(detectors), None) for start, end in marker_spans(text))
    entries.sort(key=lambda e: (e[0], e[1]))

    merged: list[Finding] = []
    start = end = -1
    best: tuple[int, int, DetectorKind] | None = None
    for s, e, rank, kind in entries:
        if s < end:  # overlaps the current span
            end = max(end, e)
        else:
            if best is not None:
                merged.append(Finding(best[2], start, end))
            start, end, best = s, e, None
        if kind is not None:
            candidate = (-(e - s), rank, kind)
            best = candidate if best is None else min(best, candidate)
    if best is not None:
        merged.append(Finding(best[2], start, end))
    return merged


def _apply_markers(
    text: str, merged: Sequence[Finding], written: Sequence[Finding]
) -> tuple[str, list[Finding]]:
    """Replace each merged span with its marker.

    ``written`` holds the markers written by earlier passes, as spans of ``text``.
    Returns the new text and the written markers as spans of it: earlier markers that
    a new span overlaps are dropped (absorbed), the rest are shifted."""
    parts: list[str] = []
    out: list[Finding] = []
    last = shift = i = 0
    for f in merged:
        while i < len(written) and written[i].end <= f.start:
            w = written[i]
            out.append(Finding(w.kind, w.start + shift, w.end + shift))
            i += 1
        while i < len(written) and written[i].start < f.end:  # absorbed by f
            i += 1
        label = marker(f.kind)
        parts.append(text[last : f.start])
        parts.append(label)
        out.append(Finding(f.kind, f.start + shift, f.start + shift + len(label)))
        shift += len(label) - (f.end - f.start)
        last = f.end
    out.extend(Finding(w.kind, w.start + shift, w.end + shift) for w in written[i:])
    parts.append(text[last:])
    return "".join(parts), out


def detectors_from_config(
    path: Path, environ: Mapping[str, str] | None = None
) -> tuple[Detector, ...]:
    """Built-in detectors plus the exact-value detector for configured secret env vars."""
    names = load_secret_env_names(path)
    env = os.environ if environ is None else environ
    values = [env[name] for name in names if env.get(name)]
    try:
        return build_detectors(values)
    except ValueError as exc:  # message names no value
        raise SanitizerConfigError(str(exc)) from None


def load_secret_env_names(path: Path) -> list[str]:
    try:
        with path.open("rb") as fh:
            raw = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise SanitizerConfigError(f"cannot read sanitizer config {path.name}: {exc}") from None

    unknown = set(raw) - {"version", "secret_env"}
    if unknown:
        raise SanitizerConfigError(f"unknown sanitizer config keys: {sorted(unknown)}")
    version = raw.get("version")
    if type(version) is not int or version != CONFIG_VERSION:  # bool is an int subclass
        raise SanitizerConfigError(f"sanitizer config version must be {CONFIG_VERSION}")
    section = raw.get("secret_env", {})
    if not isinstance(section, dict) or set(section) - {"names"}:
        raise SanitizerConfigError("[secret_env] accepts only 'names'")
    names = section.get("names", [])
    if not isinstance(names, list) or not all(
        isinstance(n, str) and _ENV_NAME.match(n) for n in names
    ):
        raise SanitizerConfigError("[secret_env].names must be a list of env var names")
    return list(dict.fromkeys(names))
