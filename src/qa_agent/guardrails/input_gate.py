"""Send gate for the input guardrail (PRIV-002 / AC-035, PRIV-004 / AC-037).

Every outbound call goes through :func:`guarded_send`:

1. sanitize the Evidence Pack and serialize it to the exact payload string,
2. run every detector again on that payload (residual check),
3. write a transmission audit record (hash, size, mask counts, destination
   release, decision; never the body),
4. call ``send(payload)`` only when the residual check found nothing.

Any error before step 4 fails closed: nothing is sent and the outcome is
``BLOCKED_BY_GUARDRAIL``.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Protocol

from qa_agent.domain.models import AnalysisOutcome, EvidencePack
from qa_agent.guardrails.detectors import Finding, count_by_kind
from qa_agent.guardrails.sanitizer import SanitizeReport

Decision = Literal["ALLOWED", "BLOCKED_BY_GUARDRAIL"]

SANITIZER_ERROR = "SANITIZER_ERROR"


class PackSanitizer(Protocol):
    def sanitize_pack(self, pack: EvidencePack) -> tuple[EvidencePack, SanitizeReport]: ...

    def detect(self, text: str) -> list[Finding]: ...


@dataclass(frozen=True)
class TransmissionAudit:
    """One audit record per send attempt. Holds no pack or response body (AC-037)."""

    recorded_at: str
    destination_release: str
    decision: Decision
    pack_sha256: str | None
    pack_size_chars: int | None
    pack_size_bytes: int | None
    mask_count: int
    mask_counts: Mapping[str, int] = field(default_factory=dict)
    residual_count: int = 0
    residual_kinds: Mapping[str, int] = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)


AUDIT_FIELDS = frozenset(TransmissionAudit.__dataclass_fields__)


class AuditSink(Protocol):
    def __call__(self, record: TransmissionAudit) -> None: ...


class JsonlAuditLog:
    """Appends audit records as JSON lines (e.g. ``data/logs/transmission-audit.jsonl``)."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def __call__(self, record: TransmissionAudit) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(record.to_json() + "\n")


@dataclass(frozen=True)
class GateResult[R]:
    """``outcome`` is BLOCKED_BY_GUARDRAIL when blocked; None when sent (the output
    Validator decides the final outcome). ``response`` is whatever ``send`` returned."""

    outcome: AnalysisOutcome | None
    audit: TransmissionAudit
    response: R | None = None

    @property
    def blocked(self) -> bool:
        return self.outcome is AnalysisOutcome.BLOCKED_BY_GUARDRAIL


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def guarded_send[R](
    pack: EvidencePack,
    *,
    sanitizer: PackSanitizer,
    destination_release: str,
    send: Callable[[str], R],
    audit: AuditSink,
    clock: Callable[[], str] = _now,
) -> GateResult[R]:
    if not destination_release:
        raise ValueError("destination_release is required for the transmission audit")

    try:
        clean_pack, report = sanitizer.sanitize_pack(pack)
        payload = clean_pack.model_dump_json()
        residual = sanitizer.detect(payload)
    except Exception:  # fail closed; the exception text may quote pack content
        record = TransmissionAudit(
            recorded_at=clock(),
            destination_release=destination_release,
            decision="BLOCKED_BY_GUARDRAIL",
            pack_sha256=None,
            pack_size_chars=None,
            pack_size_bytes=None,
            mask_count=0,
            residual_count=1,
            residual_kinds={SANITIZER_ERROR: 1},
        )
        audit(record)
        return GateResult(AnalysisOutcome.BLOCKED_BY_GUARDRAIL, record)

    body = payload.encode("utf-8")
    decision: Decision = "BLOCKED_BY_GUARDRAIL" if residual else "ALLOWED"
    record = TransmissionAudit(
        recorded_at=clock(),
        destination_release=destination_release,
        decision=decision,
        pack_sha256=hashlib.sha256(body).hexdigest(),
        pack_size_chars=len(payload),
        pack_size_bytes=len(body),
        mask_count=report.mask_count,
        mask_counts=dict(report.mask_counts),
        residual_count=len(residual),
        residual_kinds=count_by_kind(residual),
    )
    audit(record)  # recorded before sending, so a failed call still leaves a record
    if residual:
        return GateResult(AnalysisOutcome.BLOCKED_BY_GUARDRAIL, record)
    return GateResult(None, record, send(payload))
