"""Guardrails. Input side (T-106): detectors, Sanitizer, send gate with audit."""

from qa_agent.guardrails.detectors import DetectorKind, Finding
from qa_agent.guardrails.input_gate import (
    GateResult,
    JsonlAuditLog,
    TransmissionAudit,
    guarded_send,
)
from qa_agent.guardrails.sanitizer import Sanitizer, SanitizerConfigError, SanitizeReport

__all__ = [
    "DetectorKind",
    "Finding",
    "GateResult",
    "JsonlAuditLog",
    "SanitizeReport",
    "Sanitizer",
    "SanitizerConfigError",
    "TransmissionAudit",
    "guarded_send",
]
