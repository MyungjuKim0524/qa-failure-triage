"""Triage analysis of one failure cluster through an LLM provider.

The only path from an Evidence Pack to a provider (T-109a):

    TriageAnalyzer.analyze(pack)
      -> per attempt, under CallLimiter (concurrency 1, per-minute cap)
         -> guarded_send(pack, Sanitizer from sanitizer.toml, JsonlAuditLog)   AC-035/037
            -> provider.transmit(masked payload)                               one request
      -> validator(answer text)                                                 AC-021/022
      -> one AnalysisRecord per attempt in analysis.jsonl                       AC-025

Retries (ARCHITECTURE "failure handling", SEC-002, AC-022):

- 429 / 408 / 5xx / connection error: exponential backoff, at most 3 retries,
- timeout: 1 retry,
- HTTP 2xx that is not a valid answer (notice, non-JSON, schema violation): 1 retry,
- guardrail block, other 4xx, redirect, ungrounded answer: no retry.

When the last attempt is not ACCEPTED the cluster stays ``TO_INVESTIGATE``. Nothing here
reads or writes check statuses or run verdicts (AC-024); the result is analysis data only.

Records never contain the payload, the raw response, headers or the API key; the
validated output is kept only when ACCEPTED.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from pydantic import ValidationError

from qa_agent.domain.models import AnalysisOutcome, Category, EvidencePack, TriageOutput
from qa_agent.guardrails import JsonlAuditLog, Sanitizer, guarded_send
from qa_agent.llm.limits import CallLimiter, backoff_delay
from qa_agent.llm.provider import LLMProvider, ProviderReply, ReplyKind

TRANSMISSION_AUDIT_FILE = "transmission-audit.jsonl"
ANALYSIS_LOG_FILE = "analysis.jsonl"
DEFAULT_LOG_DIR = Path("data/logs")
DEFAULT_MAX_CLUSTERS_PER_RUN = 20

MAX_TRANSIENT_RETRIES = 3
MAX_TIMEOUT_RETRIES = 1
MAX_INVALID_RETRIES = 1

_VALIDATION_OUTCOMES = frozenset(
    {
        AnalysisOutcome.ACCEPTED,
        AnalysisOutcome.PROVIDER_INVALID,
        AnalysisOutcome.REJECTED_UNGROUNDED,
    }
)


# ----------------------------------------------------------------------- validation
@dataclass(frozen=True)
class Validation:
    """Validator verdict on one answer: ACCEPTED (with output), PROVIDER_INVALID or
    REJECTED_UNGROUNDED. ``reason`` is a short code, never answer content."""

    outcome: AnalysisOutcome
    output: TriageOutput | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.outcome not in _VALIDATION_OUTCOMES:
            raise ValueError(f"not a validation outcome: {self.outcome}")
        if (self.outcome is AnalysisOutcome.ACCEPTED) != (self.output is not None):
            raise ValueError("output is set exactly when the outcome is ACCEPTED")


Validator = Callable[[str, EvidencePack], Validation]

# A whole answer wrapped in one Markdown code fence (the Playground showed the
# Stringify output as a JSON code block; whether the API text has the fence is open,
# DEPLOYMENT SP-1). Only a fence around the entire text is removed.
_WHOLE_FENCE = re.compile(r"\A\s*```(?:json)?[ \t]*\r?\n(.*?)\r?\n[ \t]*```\s*\Z", re.DOTALL)


def parse_triage_output(text: str) -> TriageOutput | None:
    """The answer as a TriageOutput, or None if it is not one JSON object of that schema."""
    m = _WHOLE_FENCE.match(text)
    body = m.group(1) if m else text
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


def schema_validator(text: str, pack: EvidencePack) -> Validation:
    """JSON + output schema only (AC-021, AC-022). The output guardrail (T-110) adds the
    pack-dependent checks: allowed categories, grounding, paths, PII re-scan."""
    output = parse_triage_output(text)
    if output is None:
        return Validation(AnalysisOutcome.PROVIDER_INVALID, reason="NOT_TRIAGE_JSON")
    return Validation(AnalysisOutcome.ACCEPTED, output)


# ---------------------------------------------------------------------- records
@dataclass(frozen=True)
class AnalysisRecord:
    """One provider attempt (ARCHITECTURE ``analysis`` table, AC-025, NFR-005)."""

    analysis_id: str
    run_id: str | None
    cluster_ref: str | None
    attempt: int
    provider: str
    release_version: str
    prompt_version: str
    input_hash: str | None  # sha256 of the transmitted payload (= transmission audit)
    pack_size: int | None
    masked_count: int
    http_status: int | None
    latency_ms: int | None
    outcome: AnalysisOutcome
    reason: str | None
    output: Mapping[str, Any] | None
    created_at: str

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)


class AnalysisSink(Protocol):
    def __call__(self, record: AnalysisRecord) -> None: ...


class JsonlAnalysisLog:
    """Appends analysis records as JSON lines (``data/logs/analysis.jsonl``)."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def __call__(self, record: AnalysisRecord) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(record.to_json() + "\n")


@dataclass(frozen=True)
class ClusterAnalysis:
    """Result for one cluster. ``outcome`` is the last attempt's outcome, or None when
    the cluster was not analysed (``skipped_reason``)."""

    outcome: AnalysisOutcome | None
    output: TriageOutput | None
    attempts: tuple[AnalysisRecord, ...]
    skipped_reason: str | None = None

    @property
    def category(self) -> Category:
        """Category shown for the cluster: the accepted candidate, else TO_INVESTIGATE."""
        if self.outcome is AnalysisOutcome.ACCEPTED and self.output is not None:
            return self.output.category
        return Category.TO_INVESTIGATE


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _new_id() -> str:
    return uuid.uuid4().hex


# ---------------------------------------------------------------------- analyzer
class TriageAnalyzer:
    """Analyses clusters of one run. Create one per run: ``max_clusters_per_run`` counts
    the clusters this instance has analysed (SEC-002)."""

    def __init__(
        self,
        provider: LLMProvider,
        *,
        validator: Validator,
        sanitizer_config: Path,
        limiter: CallLimiter,
        log_dir: Path = DEFAULT_LOG_DIR,
        environ: Mapping[str, str] | None = None,
        max_clusters_per_run: int = DEFAULT_MAX_CLUSTERS_PER_RUN,
        clock: Callable[[], str] = _now,
        new_id: Callable[[], str] = _new_id,
    ) -> None:
        if type(max_clusters_per_run) is not int or max_clusters_per_run < 1:
            raise ValueError("max_clusters_per_run must be a positive int")
        self._provider = provider
        self._validator = validator
        self._sanitizer_config = sanitizer_config
        self._environ = environ
        # Built here and not injectable: every send is masked by the configured
        # Sanitizer and audited to the JSONL transmission log (AC-035, AC-037).
        self._sanitizer = Sanitizer.from_config(sanitizer_config, environ)
        self._transmission_audit = JsonlAuditLog(log_dir / TRANSMISSION_AUDIT_FILE)
        self._analysis_log = JsonlAnalysisLog(log_dir / ANALYSIS_LOG_FILE)
        self._limiter = limiter
        self._max_clusters = max_clusters_per_run
        self._clusters = 0
        self._clock = clock
        self._new_id = new_id

    @property
    def transmission_audit_path(self) -> Path:
        return self._transmission_audit.path

    @property
    def analysis_log_path(self) -> Path:
        return self._analysis_log.path

    def analyze(
        self, pack: EvidencePack, *, run_id: str | None = None, cluster_ref: str | None = None
    ) -> ClusterAnalysis:
        if self._clusters >= self._max_clusters:
            return ClusterAnalysis(None, None, (), skipped_reason="RUN_CLUSTER_LIMIT")
        self._clusters += 1

        records: list[AnalysisRecord] = []
        transient = timeout = invalid = 0
        while True:
            record, validation, reply = self._attempt(pack, run_id, cluster_ref, len(records) + 1)
            records.append(record)
            self._analysis_log(record)

            if record.outcome is AnalysisOutcome.PROVIDER_INVALID and invalid < MAX_INVALID_RETRIES:
                invalid += 1
                continue
            if reply is not None and reply.kind is ReplyKind.TRANSIENT:
                if transient < MAX_TRANSIENT_RETRIES:
                    self._limiter.pause(backoff_delay(transient, reply.retry_after_s))
                    transient += 1
                    continue
            if reply is not None and reply.kind is ReplyKind.TIMEOUT:
                if timeout < MAX_TIMEOUT_RETRIES:
                    self._limiter.pause(backoff_delay(timeout))
                    timeout += 1
                    continue
            output = validation.output if validation is not None else None
            return ClusterAnalysis(record.outcome, output, tuple(records))

    # One attempt: guard + (maybe) one request + validation, under the limiter.
    def _attempt(
        self, pack: EvidencePack, run_id: str | None, cluster_ref: str | None, n: int
    ) -> tuple[AnalysisRecord, Validation | None, ProviderReply | None]:
        with self._limiter.exclusive():
            gate = guarded_send(
                pack,
                sanitizer=self._sanitizer,
                sanitizer_config=self._sanitizer_config,
                environ=self._environ,
                destination_release=self._provider.release_version,
                send=self._transmit,
                audit=self._transmission_audit,
                clock=self._clock,
            )
        audit = gate.audit
        reply: ProviderReply | None = gate.response
        validation: Validation | None = None

        if gate.blocked or reply is None:
            outcome = AnalysisOutcome.BLOCKED_BY_GUARDRAIL
            reason = ",".join(sorted(audit.residual_kinds)) or "BLOCKED"
        elif reply.kind is ReplyKind.OK:
            validation = self._validate(reply.text or "", pack)
            outcome, reason = validation.outcome, validation.reason
        elif reply.kind is ReplyKind.INVALID:
            outcome, reason = AnalysisOutcome.PROVIDER_INVALID, reply.reason
        else:
            outcome, reason = AnalysisOutcome.PROVIDER_ERROR, reply.reason

        output = validation.output if validation is not None else None
        record = AnalysisRecord(
            analysis_id=self._new_id(),
            run_id=run_id,
            cluster_ref=cluster_ref,
            attempt=n,
            provider=self._provider.name,
            release_version=self._provider.release_version,
            prompt_version=self._provider.prompt_version,
            input_hash=audit.pack_sha256,
            pack_size=audit.pack_size_chars,
            masked_count=audit.mask_count,
            http_status=reply.http_status if reply is not None else None,
            latency_ms=reply.latency_ms if reply is not None else None,
            outcome=outcome,
            reason=reason,
            output=output.model_dump(mode="json") if output is not None else None,
            created_at=self._clock(),
        )
        return record, validation, reply

    def _transmit(self, payload: str) -> ProviderReply:
        """The ``send`` step of guarded_send: rate slot, then exactly one request."""
        self._limiter.wait_for_slot()
        try:
            return self._provider.transmit(payload)
        except Exception:  # a provider bug must not leak details or skip the record
            return ProviderReply(ReplyKind.FATAL, reason="PROVIDER_EXCEPTION")

    def _validate(self, text: str, pack: EvidencePack) -> Validation:
        try:
            validation = self._validator(text, pack)
        except Exception:  # fail closed: never accept on a validator failure
            return Validation(AnalysisOutcome.PROVIDER_INVALID, reason="VALIDATOR_ERROR")
        if not isinstance(validation, Validation):
            return Validation(AnalysisOutcome.PROVIDER_INVALID, reason="VALIDATOR_ERROR")
        return validation
