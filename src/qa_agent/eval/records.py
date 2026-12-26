"""Stored experiment output: one JSON object per line (``Prediction``).

This is the hand-over format between the runner (T-207b) and the scorer. Fields a condition
cannot produce are simply left out (``null``): B-CI has only ``reported_verdict``, B1 has no
``outcome``/``suspected_files``. The scorer treats "all null" as "metric not applicable" and
"some null" as an error, so a half-filled run cannot silently shrink a denominator.

Contract for the runner:
- ``handled_by="LLM"`` rows carry an ``outcome`` (every attempt, including PROVIDER_ERROR and
  BLOCKED_BY_GUARDRAIL); ``handled_by="RULE"`` rows carry none and must leave ``suspected_files``
  and ``pack_chars`` empty (no pack, no files), because rules make no LLM call. The scorer
  refuses a rule row that sets ``outcome``, ``pack_chars`` or a non-empty ``suspected_files``.
- ``pack_chars`` comes with ``raw_log_chars`` on the same row.
- ``clusters_total``/``clusters_by_rule`` are the cluster counts of the case's whole run. Every
  case of the same ``run_ref`` reports the same pair; the scorer counts each run once. A run
  with no failure cluster reports ``0``/``0`` (DEC-041 4).
- ``not_sent`` marks a case whose pack was not sent (DEC-041). ``NO_BASE_DIFF``: the run has no
  base or no diff (DEC-038 B); the runner marks the case's rows of every condition and the scorer
  leaves the case out of the n of every condition. ``RUN_CLUSTER_LIMIT``: the per-run cluster
  limit (AC-040) skipped the cluster; the case stays in n as an abstention (``TO_INVESTIGATE``).
  A not-sent row carries no ``outcome``, ``pack_chars`` or files and is never ``handled_by="RULE"``
  (an LLM-routed case left unsent is not a rule decision).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from qa_agent.domain.models import AnalysisOutcome, Category, Verdict
from qa_agent.eval.dataset import DatasetError, read_text_and_sha256

Condition = Literal["B-CI", "B0", "B1", "B2", "B3"]
CONDITIONS: tuple[Condition, ...] = ("B-CI", "B0", "B1", "B2", "B3")
NotSent = Literal["NO_BASE_DIFF", "RUN_CLUSTER_LIMIT"]
NO_BASE_DIFF: NotSent = "NO_BASE_DIFF"
RUN_CLUSTER_LIMIT: NotSent = "RUN_CLUSTER_LIMIT"


class Prediction(BaseModel):
    """What one condition produced for one case in one repetition."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str = Field(min_length=1)
    condition: Condition
    repeat: int = Field(ge=1)
    reported_verdict: Verdict | None = None
    category: Category | None = None
    suspected_files: list[str] | None = None
    outcome: AnalysisOutcome | None = None  # LLM attempts only
    handled_by: Literal["RULE", "LLM"] | None = None
    latency_ms: int | None = Field(default=None, ge=0)
    tokens_estimated: int | None = Field(default=None, ge=0)
    raw_log_chars: int | None = Field(default=None, ge=0)
    pack_chars: int | None = Field(default=None, ge=0)
    clusters_total: int | None = Field(default=None, ge=0)  # failure clusters in the run
    clusters_by_rule: int | None = Field(default=None, ge=0)  # of those, decided by rules
    not_sent: NotSent | None = None  # DEC-041: the case's pack was not sent, and why

    @model_validator(mode="after")
    def _clusters(self) -> Prediction:
        if (self.clusters_total is None) != (self.clusters_by_rule is None):
            raise ValueError("clusters_total and clusters_by_rule go together")
        if self.clusters_total is not None and (self.clusters_by_rule or 0) > self.clusters_total:
            raise ValueError("clusters_by_rule cannot exceed clusters_total")
        return self

    @model_validator(mode="after")
    def _not_sent(self) -> Prediction:
        if self.not_sent is None:
            return self
        if self.outcome is not None or self.pack_chars is not None or self.suspected_files:
            raise ValueError("a not-sent row has no outcome, pack_chars or suspected_files")
        if self.handled_by == "RULE":
            raise ValueError("a not-sent row is not a rule decision")
        if self.not_sent == RUN_CLUSTER_LIMIT and self.category not in (
            None,
            Category.TO_INVESTIGATE,
        ):
            raise ValueError("a RUN_CLUSTER_LIMIT row abstains (TO_INVESTIGATE)")
        return self


def load_predictions(path: Path) -> tuple[list[Prediction], str]:
    """Return (predictions in file order, sha256 of the LF-normalised file)."""
    text, digest = read_text_and_sha256(path)
    predictions: list[Prediction] = []
    for lineno, line in enumerate(text.split("\n"), start=1):
        if not line.strip():
            continue
        try:
            predictions.append(Prediction.model_validate(json.loads(line)))
        except json.JSONDecodeError as exc:
            raise DatasetError(f"predictions line {lineno}: not valid JSON") from exc
        except ValidationError as exc:
            where = ", ".join(".".join(map(str, e["loc"])) or "row" for e in exc.errors())
            raise DatasetError(f"predictions line {lineno}: invalid ({where})") from exc
    if not predictions:
        raise DatasetError("prediction file has no rows")
    return predictions, digest


def render_predictions(predictions: list[Prediction]) -> str:
    """Canonical JSONL (used by tests and by the runner to store raw output)."""
    return "".join(
        json.dumps(p.model_dump(mode="json"), sort_keys=True, ensure_ascii=False) + "\n"
        for p in predictions
    )
