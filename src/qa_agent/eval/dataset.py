"""Evaluation dataset: label file, split file and the freeze check (AC-031).

Label format (EVALUATION_PLAN §2): one JSON object per line in ``gt-v1.jsonl``. The plan does
not put the dev/test split into the label rows, so it lives in a separate ``splits-v1.json``
(``{"dev": [case_id, ...], "test": [case_id, ...]}``). Both files are frozen by sha256.

Hashing: sha256 over the file bytes with ``CRLF`` normalised to ``LF``. A Windows checkout
with ``autocrlf`` would otherwise produce a different hash than the committed text. The hash is
computed from the very bytes that are then parsed, so there is no check-then-read gap.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from qa_agent.domain.models import Category, Verdict

SPLITS = ("dev", "test")
FREEZE_SCHEMA_VERSION = 1
_CASE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class DatasetError(Exception):
    """Label or split file is unreadable or violates the format."""


class LabelFreezeError(DatasetError):
    """The label/split files differ from their frozen hashes, or were never frozen (AC-031)."""


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# ------------------------------------------------------------------------------ hashing
def read_text_and_sha256(path: Path) -> tuple[str, str]:
    """Return (text, sha256 hex) for a UTF-8 text file, hashing LF-normalised bytes."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise DatasetError(f"cannot read {path.name}: {exc.strerror or exc}") from exc
    if data.startswith(b"\xef\xbb\xbf"):  # e.g. Windows PowerShell 5.1 Out-File -Encoding utf8
        raise DatasetError(f"{path.name} starts with a UTF-8 BOM; save it as UTF-8 without BOM")
    normalised = data.replace(b"\r\n", b"\n")
    try:
        text = normalised.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DatasetError(f"{path.name} is not valid UTF-8") from exc
    return text, hashlib.sha256(normalised).hexdigest()


def file_sha256(path: Path) -> str:
    return read_text_and_sha256(path)[1]


# ------------------------------------------------------------------------------- labels
class LabelRecord(_Strict):
    """One ground-truth row (EVALUATION_PLAN §2 label format)."""

    case_id: str
    source: Literal["REAL", "INJ"]
    authored_by: Literal["OWNER", "INDEPENDENT", "NA"]
    run_ref: str = Field(min_length=1)
    test_key: str = Field(min_length=1)
    category: Category
    root_cause_files: list[str] = Field(default_factory=list)
    expected_verdict: Verdict
    evidence_links: list[str] = Field(default_factory=list)
    labeled_by: str = Field(min_length=1)
    labeled_at: datetime

    @model_validator(mode="after")
    def _rules(self) -> LabelRecord:
        if not _CASE_ID.match(self.case_id):
            raise ValueError("case_id must match [A-Za-z0-9][A-Za-z0-9._-]{0,63}")
        if self.category is Category.TO_INVESTIGATE:
            raise ValueError("a ground-truth label cannot be TO_INVESTIGATE")
        if self.source == "REAL":
            if self.authored_by != "NA":
                raise ValueError("REAL cases have authored_by NA")
            if not self.evidence_links:
                raise ValueError("REAL cases need evidence_links")
        elif self.authored_by == "NA":
            raise ValueError("INJ cases need authored_by OWNER or INDEPENDENT")
        return self


def parse_labels(text: str) -> list[LabelRecord]:
    records: list[LabelRecord] = []
    seen: set[str] = set()
    for lineno, line in enumerate(text.split("\n"), start=1):
        if not line.strip():
            continue
        try:
            record = LabelRecord.model_validate(json.loads(line))
        except json.JSONDecodeError as exc:
            raise DatasetError(f"labels line {lineno}: not valid JSON") from exc
        except ValidationError as exc:
            where = ", ".join(".".join(map(str, e["loc"])) or "row" for e in exc.errors())
            raise DatasetError(f"labels line {lineno}: invalid ({where})") from exc
        if record.case_id in seen:
            raise DatasetError(f"labels line {lineno}: duplicate case_id {record.case_id!r}")
        seen.add(record.case_id)
        records.append(record)
    if not records:
        raise DatasetError("label file has no rows")
    return records


def parse_splits(text: str, labels: list[LabelRecord]) -> dict[str, str]:
    """Return ``case_id -> "dev"|"test"``. Every label must be assigned exactly once."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DatasetError("splits file is not valid JSON") from exc
    if not isinstance(raw, dict) or set(raw) != set(SPLITS):
        raise DatasetError('splits file must be an object with exactly "dev" and "test"')
    by_id = {r.case_id: r for r in labels}
    assignment: dict[str, str] = {}
    for split in SPLITS:
        ids = raw[split]
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            raise DatasetError(f"splits[{split!r}] must be a list of case_id strings")
        for case_id in ids:
            if case_id not in by_id:
                raise DatasetError(f"splits[{split!r}] names unknown case_id {case_id!r}")
            if case_id in assignment:
                raise DatasetError(f"case_id {case_id!r} is assigned to more than one split")
            assignment[case_id] = split
    missing = sorted(set(by_id) - set(assignment))
    if missing:
        raise DatasetError(f"labels without a split: {missing}")
    leaked = sorted(i for i, s in assignment.items() if by_id[i].source == "REAL" and s != "test")
    if leaked:  # EVALUATION_PLAN §2: GT-REAL is all test split
        raise DatasetError(f"REAL cases must be in the test split: {leaked}")
    return assignment


@dataclass(frozen=True)
class Dataset:
    labels: tuple[LabelRecord, ...]
    split_of: dict[str, str]
    labels_sha256: str
    splits_sha256: str

    def cases(self, split: str) -> list[LabelRecord]:
        """Labels of one split, ordered by case_id (input order never matters)."""
        if split not in SPLITS:
            raise DatasetError(f"unknown split {split!r}")
        return sorted(
            (r for r in self.labels if self.split_of[r.case_id] == split), key=lambda r: r.case_id
        )


# ---------------------------------------------------------------------------- freeze file
class FreezeRecord(_Strict):
    """What ``eval freeze`` writes. The authoritative copy of the hashes is VERIFICATION.md."""

    schema_version: Literal[1] = FREEZE_SCHEMA_VERSION
    labels_file: str
    labels_sha256: str
    splits_file: str
    splits_sha256: str
    case_count: int = Field(ge=1)

    @model_validator(mode="after")
    def _hex(self) -> FreezeRecord:
        if not (_SHA256.match(self.labels_sha256) and _SHA256.match(self.splits_sha256)):
            raise ValueError("hashes must be 64 lowercase hex characters")
        return self


def default_freeze_path(labels_path: Path) -> Path:
    return labels_path.with_suffix(".freeze.json")


def render_freeze(record: FreezeRecord) -> str:
    return json.dumps(record.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"


def read_freeze(path: Path) -> FreezeRecord:
    try:
        text = path.read_text(encoding="utf-8")
        return FreezeRecord.model_validate(json.loads(text))
    except FileNotFoundError:
        raise
    except (OSError, ValueError) as exc:  # JSONDecodeError and ValidationError are ValueErrors
        raise LabelFreezeError(f"unreadable freeze record {path.name}") from exc


def freeze(
    labels_path: Path, splits_path: Path, *, freeze_path: Path | None = None, force: bool = False
) -> FreezeRecord:
    """Validate the dataset and record both hashes. An existing, different record is kept."""
    labels_text, labels_sha = read_text_and_sha256(labels_path)
    splits_text, splits_sha = read_text_and_sha256(splits_path)
    labels = parse_labels(labels_text)
    parse_splits(splits_text, labels)
    record = FreezeRecord(
        labels_file=labels_path.name,
        labels_sha256=labels_sha,
        splits_file=splits_path.name,
        splits_sha256=splits_sha,
        case_count=len(labels),
    )
    target = freeze_path or default_freeze_path(labels_path)
    rendered = render_freeze(record)
    if target.exists():
        if target.read_text(encoding="utf-8") == rendered:
            return record
        if not force:
            raise LabelFreezeError(
                f"{target.name} already records different hashes; the dataset is frozen "
                "(re-freezing needs --force and a documented reason)"
            )
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(rendered, encoding="utf-8", newline="\n")
    os.replace(tmp, target)
    return record


def load_dataset(
    labels_path: Path,
    splits_path: Path,
    *,
    expected_labels_sha256: str | None = None,
    expected_splits_sha256: str | None = None,
    freeze_path: Path | None = None,
) -> Dataset:
    """Load the dataset only if it matches its frozen hashes; otherwise refuse (AC-031).

    Expected hashes come from the arguments (e.g. the value recorded in VERIFICATION.md) or,
    failing that, from the freeze record. If both exist they must agree. No hash at all means
    the dataset was never frozen, which is also a refusal.
    """
    labels_text, labels_sha = read_text_and_sha256(labels_path)
    splits_text, splits_sha = read_text_and_sha256(splits_path)

    record_path = freeze_path or default_freeze_path(labels_path)
    try:
        record: FreezeRecord | None = read_freeze(record_path)
    except FileNotFoundError:
        record = None
    exp_labels = _reconcile("labels", expected_labels_sha256, record and record.labels_sha256)
    exp_splits = _reconcile("splits", expected_splits_sha256, record and record.splits_sha256)
    for name, expected, actual in (
        ("labels", exp_labels, labels_sha),
        ("splits", exp_splits, splits_sha),
    ):
        if expected != actual:
            raise LabelFreezeError(
                f"{name} file changed since freeze: expected sha256 {expected}, got {actual}"
            )
    labels = parse_labels(labels_text)
    return Dataset(
        labels=tuple(labels),
        split_of=parse_splits(splits_text, labels),
        labels_sha256=labels_sha,
        splits_sha256=splits_sha,
    )


def _reconcile(name: str, explicit: str | None, recorded: str | None) -> str:
    for value in (explicit, recorded):
        if value is not None and not _SHA256.match(value):
            raise LabelFreezeError(f"{name} hash must be 64 lowercase hex characters")
    if explicit is not None and recorded is not None and explicit != recorded:
        raise LabelFreezeError(f"explicit {name} hash disagrees with the freeze record")
    chosen = explicit if explicit is not None else recorded
    if chosen is None:
        raise LabelFreezeError(f"{name} file is not frozen (no expected hash and no freeze record)")
    return chosen
