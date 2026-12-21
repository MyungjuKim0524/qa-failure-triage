"""Input guardrail Sanitizer (PRIV-001, AC-034).

Masks every detector finding with ``[MASKED:<KIND>]`` and reports how many
values of each kind were masked. Counts are the only thing reported about the
masked content; values are never returned, logged or stored.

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
    Finding,
    build_detectors,
    count_by_kind,
    detect,
    marker,
)

CONFIG_VERSION = 1
_ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")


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
    def __init__(self, detectors: Sequence[Detector]) -> None:
        if not detectors:
            raise SanitizerConfigError("sanitizer needs at least one detector")
        self._detectors = tuple(detectors)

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
        findings: list[Finding] = []
        for detector in self._detectors:
            hits = detector.find(text)
            if not hits:
                continue
            findings.extend(hits)
            parts: list[str] = []
            last = 0
            for hit in hits:  # non-overlapping, in order
                parts.append(text[last : hit.start])
                parts.append(marker(hit.kind))
                last = hit.end
            parts.append(text[last:])
            text = "".join(parts)
        return text, SanitizeReport(count_by_kind(findings))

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
