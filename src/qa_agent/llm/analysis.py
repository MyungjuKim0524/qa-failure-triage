"""Triage analysis of one failure cluster through an LLM provider.

The only path from an Evidence Pack to a provider (T-109a):

    TriageAnalyzer.analyze(pack)
      -> per attempt, under CallLimiter (concurrency 1, per-minute cap)
         -> guarded_send(pack, Sanitizer from sanitizer.toml, JsonlAuditLog)   AC-035/037
            -> provider.transmit(masked payload)                               one request
      -> output guardrail validate_output(answer, transmitted pack)            AC-021..023/036
         (always; an injected ``validator`` can only reject further)
      -> one AnalysisRecord per attempt in analysis.jsonl                       AC-025

Retries (ARCHITECTURE "failure handling", SEC-002, AC-022):

- 429 / 408 / 5xx / connection error: exponential backoff, at most 3 retries,
- timeout: 1 retry,
- HTTP 2xx that is not a valid answer (notice, non-JSON, schema violation): 1 retry,
- guardrail block, other 4xx, redirect, ungrounded answer: no retry,
- platform guardrail block (``guardrail.blocked``): PROVIDER_INVALID, no retry (MEAS-001).

When the last attempt is not ACCEPTED the cluster stays ``TO_INVESTIGATE``. Nothing here
reads or writes check statuses or run verdicts (AC-024); the result is analysis data only.

Records never contain the payload, the raw response, headers or the API key; the
validated output is kept only when ACCEPTED, and then only after the output guardrail's
PII re-scan has masked it (PRIV-003; ``output_masked`` / ``output_mask_counts`` flag it).
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from qa_agent.domain.models import AnalysisOutcome, Category, EvidencePack, TriageOutput
from qa_agent.guardrails import JsonlAuditLog, Sanitizer, guarded_send
from qa_agent.guardrails.sanitizer import detectors_from_config
from qa_agent.guardrails.validator import (
    Validation,
    Validator,
    parse_triage_output,
    validate_output,
)
from qa_agent.llm.limits import CallLimiter, backoff_delay
from qa_agent.llm.provider import LLMProvider, ProviderReply, ReplyKind

TRANSMISSION_AUDIT_FILE = "transmission-audit.jsonl"
ANALYSIS_LOG_FILE = "analysis.jsonl"
DEFAULT_LOG_DIR = Path("data/logs")
DEFAULT_MAX_CLUSTERS_PER_RUN = 20

MAX_TRANSIENT_RETRIES = 3
MAX_TIMEOUT_RETRIES = 1
MAX_INVALID_RETRIES = 1

VALIDATOR_ERROR = "VALIDATOR_ERROR"


# ----------------------------------------------------------------------- validation
# Validation, Validator and parse_triage_output live in qa_agent.guardrails.validator
# (output guardrail) and are re-exported here.
def schema_validator(text: str, pack: EvidencePack) -> Validation:
    """JSON + output schema only (AC-021, AC-022). Not a guardrail: the analyzer always
    runs :func:`validate_output` first; this can only be an additional check."""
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
    output: Mapping[str, Any] | None  # masked by the output guardrail (PRIV-003)
    output_masked: bool  # PRIV-003 flag: PII was masked in ``output``
    output_mask_counts: Mapping[str, int]  # per detector kind; no values
    created_at: str

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)


class AnalysisSink(Protocol):
    def __call__(self, record: AnalysisRecord) -> None: ...


class ReplyObserver(Protocol):
    """Read-only hook called after each attempt is recorded, with the provider reply
    (None when the input guardrail blocked the send). It cannot change the record or
    the outcome; it is for callers that keep reply metadata (``qa-agent llm call``).
    It is not guarded: an exception it raises propagates out of ``analyze`` (the
    attempt's record is already logged) and no further attempt is made."""

    def __call__(self, record: AnalysisRecord, reply: ProviderReply | None) -> None: ...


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
        validator: Validator | None = None,
        sanitizer_config: Path,
        limiter: CallLimiter,
        log_dir: Path = DEFAULT_LOG_DIR,
        environ: Mapping[str, str] | None = None,
        max_clusters_per_run: int = DEFAULT_MAX_CLUSTERS_PER_RUN,
        clock: Callable[[], str] = _now,
        new_id: Callable[[], str] = _new_id,
        reply_observer: ReplyObserver | None = None,
    ) -> None:
        if type(max_clusters_per_run) is not int or max_clusters_per_run < 1:
            raise ValueError("max_clusters_per_run must be a positive int")
        self._provider = provider
        # Optional extra check run after the output guardrail; it can only reject.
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
        self._reply_observer = reply_observer
        self._sent_payload: str | None = None  # set by _transmit, read under the lock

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
            if self._reply_observer is not None:
                self._reply_observer(record, reply)

            platform_blocked = reply is not None and reply.kind is ReplyKind.PLATFORM_BLOCKED
            if (
                record.outcome is AnalysisOutcome.PROVIDER_INVALID
                and not platform_blocked
                and invalid < MAX_INVALID_RETRIES
            ):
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
            self._sent_payload = None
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
            sent_payload, self._sent_payload = self._sent_payload, None
        audit = gate.audit
        reply: ProviderReply | None = gate.response
        validation: Validation | None = None

        if gate.blocked or reply is None:
            outcome = AnalysisOutcome.BLOCKED_BY_GUARDRAIL
            reason = ",".join(sorted(audit.residual_kinds)) or "BLOCKED"
        elif reply.kind is ReplyKind.OK:
            validation = self._validate(reply.text or "", sent_payload)
            outcome, reason = validation.outcome, validation.reason
        elif reply.kind in (ReplyKind.INVALID, ReplyKind.PLATFORM_BLOCKED):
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
            output_masked=validation.masked if validation is not None else False,
            output_mask_counts=dict(validation.mask_counts) if validation is not None else {},
            created_at=self._clock(),
        )
        return record, validation, reply

    def _transmit(self, payload: str) -> ProviderReply:
        """The ``send`` step of guarded_send: rate slot, then exactly one request. Keeps
        the transmitted payload so the answer is grounded against what was sent."""
        self._sent_payload = payload
        self._limiter.wait_for_slot()
        try:
            return self._provider.transmit(payload)
        except Exception:  # a provider bug must not leak details or skip the record
            return ProviderReply(ReplyKind.FATAL, reason="PROVIDER_EXCEPTION")

    def _validate(self, text: str, sent_payload: str | None) -> Validation:
        """Output guardrail on the answer, always, against the transmitted (sanitized)
        pack and with the input guardrail's detectors (built per call, like the gate's
        residual check). An injected validator runs only after an ACCEPTED result and
        can only turn it into a rejection; its output object is never used. Any error
        fails closed (PROVIDER_INVALID / VALIDATOR_ERROR), never ACCEPTED."""
        try:
            if sent_payload is None:
                raise ValueError("no transmitted payload to validate against")
            sent_pack = EvidencePack.model_validate_json(sent_payload)
            detectors = detectors_from_config(self._sanitizer_config, self._environ)
            validation = validate_output(text, sent_pack, detectors=detectors)
        except Exception:  # fail closed: never accept on a validator failure
            return Validation(AnalysisOutcome.PROVIDER_INVALID, reason=VALIDATOR_ERROR)
        if not isinstance(validation, Validation):
            return Validation(AnalysisOutcome.PROVIDER_INVALID, reason=VALIDATOR_ERROR)
        if validation.outcome is not AnalysisOutcome.ACCEPTED or self._validator is None:
            return validation
        try:
            extra = self._validator(text, sent_pack)
        except Exception:  # fail closed
            return Validation(AnalysisOutcome.PROVIDER_INVALID, reason=VALIDATOR_ERROR)
        if not isinstance(extra, Validation):
            return Validation(AnalysisOutcome.PROVIDER_INVALID, reason=VALIDATOR_ERROR)
        if extra.outcome is not AnalysisOutcome.ACCEPTED:
            return Validation(extra.outcome, reason=extra.reason)
        return validation
