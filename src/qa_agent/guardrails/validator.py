"""Output guardrail: the Validator for LLM answers (REQ-008, PRIV-003, T-110).

The answer is untrusted data. :func:`validate_output` decides, in this order
(ARCHITECTURE "output guardrail"), and stops at the first failure:

1. JSON: the text is one JSON object of the output schema, optionally wrapped in one
   whole Markdown code fence (:func:`parse_triage_output`)       -> PROVIDER_INVALID
2. schema with strict JSON types (``"false"`` or ``0`` is not a bool) and all 7 fields
   present (a missing ``suspected_files`` is not defaulted)              -> PROVIDER_INVALID
3. value sets: category in the pack's ``allowed_categories`` and never ``NOT_RUN``
   (a rule category); ``insufficient_evidence`` implies ``TO_INVESTIGATE`` and ``LOW``;
   ``hypothesis`` and ``next_check`` are not blank                       -> PROVIDER_INVALID
4. grounding: every ``evidence_refs`` entry is a ref of the pack, every
   ``suspected_files`` entry is a path token that appears in an evidence ``source`` or
   ``text`` of the pack (AC-023)                                     -> REJECTED_UNGROUNDED
5. PII re-scan with the same detectors as the input guardrail (PRIV-003, AC-036):
   findings are masked with ``[MASKED:<KIND>]`` and counted (the flag); if anything is
   left after masking, or the masked output no longer fits the schema   -> PROVIDER_INVALID
6. ACCEPTED, with the (masked) output.

The pack passed in should be the pack that was actually transmitted (sanitized), so
grounding is checked against what the model saw. Reasons are short codes and never
contain answer content. Nothing here reads or writes check statuses or run verdicts:
the output contract has no verdict field and this module only returns analysis data
(AC-024).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from qa_agent.domain.models import (
    AnalysisOutcome,
    Category,
    Confidence,
    EvidencePack,
    TriageOutput,
)
from qa_agent.guardrails.detectors import MARKER_RE, Detector, detect
from qa_agent.guardrails.sanitizer import Sanitizer

# Reason codes (short, content-free).
NOT_TRIAGE_JSON = "NOT_TRIAGE_JSON"
SCHEMA_STRICT = "SCHEMA_STRICT"
CATEGORY_NOT_ALLOWED = "CATEGORY_NOT_ALLOWED"
INSUFFICIENT_NOT_LOW = "INSUFFICIENT_NOT_LOW"
BLANK_TEXT = "BLANK_TEXT"
REF_NOT_IN_PACK = "REF_NOT_IN_PACK"
FILE_NOT_IN_PACK = "FILE_NOT_IN_PACK"
OUTPUT_PII_RESIDUAL = "OUTPUT_PII_RESIDUAL"
OUTPUT_PII_UNMASKABLE = "OUTPUT_PII_UNMASKABLE"

_VALIDATION_OUTCOMES = frozenset(
    {
        AnalysisOutcome.ACCEPTED,
        AnalysisOutcome.PROVIDER_INVALID,
        AnalysisOutcome.REJECTED_UNGROUNDED,
    }
)


@dataclass(frozen=True)
class Validation:
    """Validator verdict on one answer: ACCEPTED (with output), PROVIDER_INVALID or
    REJECTED_UNGROUNDED. ``reason`` is a short code, never answer content.
    ``mask_counts`` (PRIV-003 flag) counts PII masked in an ACCEPTED output, per kind."""

    outcome: AnalysisOutcome
    output: TriageOutput | None = None
    reason: str | None = None
    mask_counts: Mapping[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.outcome not in _VALIDATION_OUTCOMES:
            raise ValueError(f"not a validation outcome: {self.outcome}")
        if (self.outcome is AnalysisOutcome.ACCEPTED) != (self.output is not None):
            raise ValueError("output is set exactly when the outcome is ACCEPTED")
        if self.mask_counts and self.outcome is not AnalysisOutcome.ACCEPTED:
            raise ValueError("mask_counts are set only for an ACCEPTED output")

    @property
    def masked(self) -> bool:
        """PRIV-003 flag: the stored output had PII masked."""
        return bool(self.mask_counts)


Validator = Callable[[str, EvidencePack], Validation]

# A whole answer wrapped in one Markdown code fence (the Playground showed the
# Stringify output as a JSON code block; whether the API text has the fence is open,
# DEPLOYMENT SP-1). Only a fence around the entire text is removed.
_WHOLE_FENCE = re.compile(r"\A\s*```(?:json)?[ \t]*\r?\n(.*?)\r?\n[ \t]*```\s*\Z", re.DOTALL)


def _answer_body(text: str) -> str:
    m = _WHOLE_FENCE.match(text)
    return m.group(1) if m else text


def parse_triage_output(text: str) -> TriageOutput | None:
    """The answer as a TriageOutput, or None if it is not one JSON object of that schema."""
    body = _answer_body(text)
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):  # RecursionError: deeply nested text
        return None
    if not isinstance(data, dict):
        return None
    try:
        return TriageOutput.model_validate(data)
    except ValidationError:
        return None


def _strict_output(text: str) -> TriageOutput | None:
    """Same schema with strict JSON types (no "false" -> False, 0 -> False coercion) and
    every field given explicitly (the contract has exactly 7 fields, none optional)."""
    try:
        output = TriageOutput.model_validate_json(_answer_body(text), strict=True)
    except (ValueError, RecursionError):  # ValidationError is a ValueError
        return None
    if output.model_fields_set != set(TriageOutput.model_fields):
        return None
    return output


# --------------------------------------------------------------------- pack paths
# A path token is a maximal run of characters that are not delimiters. Backslash is a
# delimiter (Windows-style paths are not accepted as suspected files). Tokens touching a
# masking marker are dropped: they were cut by masking and are not verbatim pack paths.
_TOKEN = re.compile(r"[^\s\"'`:#,;()\[\]{}<>=|*?!&\\^]+")
_EXTENSION = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,9}\Z")
_CUT = "\x00"


def _path_shaped(token: str) -> bool:
    return bool(token) and ("/" in token or _EXTENSION.search(token) is not None)


def pack_paths(pack: EvidencePack) -> frozenset[str]:
    """Path tokens that appear verbatim in an evidence ``source`` or ``text``.

    A token with a leading diff sign (``+``/``-``) or a trailing ``.`` also counts
    without it. Only tokens that contain ``/`` or end in a file extension are paths.
    """
    paths: set[str] = set()
    for item in pack.evidence:
        for text in (item.source, item.text):
            for m in _TOKEN.finditer(MARKER_RE.sub(_CUT, text)):
                token = m.group()
                if _CUT in token:
                    continue
                for candidate in {token, token.rstrip("."), token.lstrip("+-")}:
                    if _path_shaped(candidate):
                        paths.add(candidate)
    return frozenset(paths)


# ----------------------------------------------------------------- PII re-scan
def _strings(node: Any) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, list):
        return [s for item in node for s in _strings(item)]
    if isinstance(node, dict):
        return [s for v in node.values() for s in _strings(v)]
    return []


def _mask_output(
    output: TriageOutput, detectors: Sequence[Detector]
) -> tuple[TriageOutput | None, Mapping[str, int], str | None]:
    """Mask every string of the output. Returns (output, mask counts, failure reason)."""
    sanitizer = Sanitizer(detectors)
    counts: dict[str, int] = {}

    def walk(node: Any) -> Any:
        if isinstance(node, str):
            masked, report = sanitizer.sanitize_text(node)
            for kind, n in report.mask_counts.items():
                counts[kind] = counts.get(kind, 0) + n
            return masked
        if isinstance(node, list):
            return [walk(item) for item in node]
        if isinstance(node, dict):
            return {key: walk(value) for key, value in node.items()}
        return node

    data = walk(output.model_dump(mode="json"))
    if any(detect(s, detectors) for s in _strings(data)):
        return None, {}, OUTPUT_PII_RESIDUAL
    try:
        masked_output = TriageOutput.model_validate(data)
    except ValidationError:  # e.g. markers pushed a text over its length limit
        return None, {}, OUTPUT_PII_UNMASKABLE
    return masked_output, dict(sorted(counts.items())), None


# ----------------------------------------------------------------- the Validator
def _invalid(reason: str) -> Validation:
    return Validation(AnalysisOutcome.PROVIDER_INVALID, reason=reason)


def _ungrounded(reason: str) -> Validation:
    return Validation(AnalysisOutcome.REJECTED_UNGROUNDED, reason=reason)


def validate_output(text: str, pack: EvidencePack, *, detectors: Sequence[Detector]) -> Validation:
    """Run the output guardrail on one answer ``text`` for ``pack`` (see module doc).

    ``detectors`` must be the input guardrail's detectors (built-in set plus the
    configured secret-env detector, ``detectors_from_config``); an empty set is refused.
    """
    if not detectors:
        raise ValueError("the output PII re-scan needs the input guardrail detectors")

    # 1-2. JSON and schema.
    if parse_triage_output(text) is None:
        return _invalid(NOT_TRIAGE_JSON)
    output = _strict_output(text)
    if output is None:
        return _invalid(SCHEMA_STRICT)

    # 3. Value sets.
    if output.category is Category.NOT_RUN or output.category not in pack.allowed_categories:
        return _invalid(CATEGORY_NOT_ALLOWED)
    if output.insufficient_evidence and (
        output.category is not Category.TO_INVESTIGATE or output.confidence is not Confidence.LOW
    ):
        return _invalid(INSUFFICIENT_NOT_LOW)
    if not output.hypothesis.strip() or not output.next_check.strip():
        return _invalid(BLANK_TEXT)

    # 4. Grounding (AC-023).
    refs = {item.ref for item in pack.evidence}
    if any(ref not in refs for ref in output.evidence_refs):
        return _ungrounded(REF_NOT_IN_PACK)
    if output.suspected_files:
        paths = pack_paths(pack)
        if any(path not in paths for path in output.suspected_files):
            return _ungrounded(FILE_NOT_IN_PACK)

    # 5. PII re-scan (PRIV-003, AC-036).
    masked, counts, failure = _mask_output(output, detectors)
    if masked is None:
        return _invalid(failure or OUTPUT_PII_RESIDUAL)

    # 6.
    return Validation(AnalysisOutcome.ACCEPTED, masked, mask_counts=counts)


__all__ = [
    "BLANK_TEXT",
    "CATEGORY_NOT_ALLOWED",
    "FILE_NOT_IN_PACK",
    "INSUFFICIENT_NOT_LOW",
    "NOT_TRIAGE_JSON",
    "OUTPUT_PII_RESIDUAL",
    "OUTPUT_PII_UNMASKABLE",
    "REF_NOT_IN_PACK",
    "SCHEMA_STRICT",
    "Validation",
    "Validator",
    "pack_paths",
    "parse_triage_output",
    "validate_output",
]
