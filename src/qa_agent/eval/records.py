"""Stored experiment output: one JSON object per line (``Prediction``).

This is the hand-over format between the runner (T-207b) and the scorer. Fields a condition
cannot produce are simply left out (``null``): B-CI has only ``reported_verdict``, B1 has no
``outcome``/``suspected_files``. The scorer treats "all null" as "metric not applicable" and
"some null" as an error, so a half-filled run cannot silently shrink a denominator.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from qa_agent.domain.models import AnalysisOutcome, Category, Verdict
from qa_agent.eval.dataset import DatasetError, read_text_and_sha256

Condition = Literal["B-CI", "B0", "B1", "B2", "B3"]
CONDITIONS: tuple[Condition, ...] = ("B-CI", "B0", "B1", "B2", "B3")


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
