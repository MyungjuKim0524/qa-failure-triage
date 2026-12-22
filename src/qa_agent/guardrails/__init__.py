"""Guardrails. Input side (T-106): detectors, Sanitizer, send gate with audit.
Output side (T-110): the Validator for LLM answers."""

from qa_agent.guardrails.detectors import DetectorKind, Finding
from qa_agent.guardrails.input_gate import (
    GateResult,
    JsonlAuditLog,
    TransmissionAudit,
    guarded_send,
)
from qa_agent.guardrails.sanitizer import Sanitizer, SanitizerConfigError, SanitizeReport
from qa_agent.guardrails.validator import (
    Validation,
    Validator,
    pack_paths,
    parse_triage_output,
    validate_output,
)

__all__ = [
    "DetectorKind",
    "Finding",
    "GateResult",
    "JsonlAuditLog",
    "SanitizeReport",
    "Sanitizer",
    "SanitizerConfigError",
    "TransmissionAudit",
    "Validation",
    "Validator",
    "guarded_send",
    "pack_paths",
    "parse_triage_output",
    "validate_output",
]
