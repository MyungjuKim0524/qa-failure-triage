"""B2 input (EVALUATION_PLAN §3): the end of the raw failure log as the single evidence E1.

B2 and B3 differ only in the evidence. The B2 pack keeps the B3 pack's skeleton (cluster,
deterministic facts, allowed categories; built by ``qa-agent analyze`` with the same base and
diff) and replaces the evidence list with one ``log_excerpt`` item ``E1``: the tail of the
printed output of the latest attempt's failed steps (``runs.RunFacts.failure_log``).

Size and masking follow the PackBuilder rules (T-107): the whole tail is masked first, then
whole lines are cut from the front of the *masked* text until the serialized, re-masked pack
fits the same limit as B3 (``PackLimits().max_chars``). The result must be a Sanitizer fixed
point, so the transmission audit's ``pack_sha256`` matches. It is sent only through
``TriageAnalyzer`` -> ``guarded_send`` (input guardrail, DEC-006).
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from qa_agent.domain.models import EvidenceItem, EvidenceKind, EvidencePack
from qa_agent.evidence.pack_builder import PackLimits
from qa_agent.guardrails.sanitizer import Sanitizer

B2_SOURCE = "log:failed-steps#tail"
B2_MAX_CHARS = PackLimits().max_chars  # the B3 limit (AC-019)
_MAX_ROUNDS = 64


class B2PackError(Exception):
    """No B2 pack fits the limit (or the failure log is empty)."""


@dataclass(frozen=True)
class B2Pack:
    pack: EvidencePack  # masked, a Sanitizer fixed point, within ``B2_MAX_CHARS``
    size_chars: int  # len(pack.model_dump_json())
    mask_count: int  # masks over the whole tail before any cut
    tail_lines: int  # lines of E1


def build_b2_pack(
    skeleton: EvidencePack,
    failure_log: str,
    sanitizer: Sanitizer,
    *,
    max_chars: int = B2_MAX_CHARS,
) -> B2Pack:
    if not failure_log.strip():
        raise B2PackError("the failed steps printed nothing")
    masked, report = sanitizer.sanitize_text(failure_log)
    lines = masked.split("\n")
    for _ in range(_MAX_ROUNDS):
        if not lines:
            break
        candidate = skeleton.model_copy(
            update={
                "evidence": [
                    EvidenceItem(
                        ref="E1",
                        kind=EvidenceKind.LOG_EXCERPT,
                        source=B2_SOURCE,
                        text="\n".join(lines),
                    )
                ]
            }
        )
        pack, _ = sanitizer.sanitize_pack(EvidencePack.model_validate(candidate.model_dump()))
        size = len(pack.model_dump_json())
        if size <= max_chars:
            again, _ = sanitizer.sanitize_pack(pack)
            if again.model_dump_json() == pack.model_dump_json():
                return B2Pack(pack, size, report.mask_count, len(lines))
            lines = pack.evidence[0].text.split("\n")  # masking changed it: measure again
            continue
        lines = _drop_front(lines, size - max_chars)
    raise B2PackError("no tail of the failure log fits the pack limit")


def _drop_front(lines: list[str], overflow: int) -> list[str]:
    """Drop whole lines from the front until their serialized size reaches ``overflow``.

    Each line is counted as it appears in the pack JSON (escapes included, plus the ``\\n``
    that joins it), so a round never cuts more than needed; the caller measures again."""
    removed = 0
    start = 0
    while start < len(lines) and removed < overflow:
        # the two quotes json.dumps adds stand for the two characters of the joining "\\n"
        removed += len(json.dumps(lines[start], ensure_ascii=False))
        start += 1
    return lines[start:]
