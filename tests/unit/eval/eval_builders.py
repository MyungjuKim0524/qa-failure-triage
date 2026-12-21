"""Synthetic labels, splits and predictions for the eval tests (no real data)."""

import json
from pathlib import Path
from typing import Any

from qa_agent.eval.records import Prediction, render_predictions

# case_id, source, authored_by, category, root_cause_files, expected_verdict, split
_CASES: list[tuple[str, str, str, str, list[str], str, str]] = [
    ("p1", "INJ", "OWNER", "PRODUCT_DEFECT", ["src/a.py"], "FAIL", "dev"),
    ("f1", "INJ", "OWNER", "FLAKY", [], "UNSTABLE", "dev"),
    ("p2", "INJ", "INDEPENDENT", "PRODUCT_DEFECT", ["src/b.py"], "FAIL", "test"),
    ("p3", "INJ", "OWNER", "PRODUCT_DEFECT", ["src/c.py"], "FAIL", "test"),
    ("t1", "INJ", "OWNER", "TEST_DEFECT", ["tests/x.py"], "FAIL", "test"),
    ("e1", "INJ", "OWNER", "ENVIRONMENT", [], "BLOCKED", "test"),
    ("n1", "INJ", "INDEPENDENT", "NOT_RUN", [], "BLOCKED", "test"),
    ("r1", "REAL", "NA", "PRODUCT_DEFECT", ["src/d.py"], "FAIL", "test"),
]
TEST_IDS = ["e1", "n1", "p2", "p3", "r1", "t1"]
DEV_IDS = ["f1", "p1"]


def label_rows() -> list[dict[str, Any]]:
    rows = []
    for case_id, source, author, category, files, verdict, _ in _CASES:
        rows.append(
            {
                "case_id": case_id,
                "source": source,
                "authored_by": author,
                "run_ref": f"synthetic/{case_id}",
                "test_key": f"suite::{case_id}",
                "category": category,
                "root_cause_files": files,
                "expected_verdict": verdict,
                "evidence_links": ["https://example.invalid/evidence"] if source == "REAL" else [],
                "labeled_by": "owner",
                "labeled_at": "2026-12-21T09:00:00+09:00",
            }
        )
    return rows


def split_obj() -> dict[str, list[str]]:
    return {
        "dev": [c[0] for c in _CASES if c[6] == "dev"],
        "test": [c[0] for c in _CASES if c[6] == "test"],
    }


def write_dataset(root: Path, rows: list[dict[str, Any]] | None = None) -> tuple[Path, Path]:
    root.mkdir(parents=True, exist_ok=True)
    labels = root / "gt-v1.jsonl"
    splits = root / "splits-v1.json"
    body = "".join(json.dumps(r, sort_keys=True) + "\n" for r in (rows or label_rows()))
    labels.write_text(body, encoding="utf-8", newline="\n")
    splits.write_text(json.dumps(split_obj(), indent=2) + "\n", encoding="utf-8", newline="\n")
    return labels, splits


def pred(case_id: str, condition: str = "B3", repeat: int = 1, **fields: Any) -> Prediction:
    return Prediction(case_id=case_id, condition=condition, repeat=repeat, **fields)


def b3_repeat(repeat: int = 1, *, p3_category: str = "TEST_DEFECT") -> list[Prediction]:
    """B3 on the 6 test cases. Hand-computed expectations live in test_scorer.py."""
    common = {"reported_verdict": "FAIL"}
    return [
        pred(
            "p2",
            repeat=repeat,
            category="PRODUCT_DEFECT",
            suspected_files=["src/b.py"],
            outcome="ACCEPTED",
            handled_by="LLM",
            latency_ms=100,
            tokens_estimated=10,
            raw_log_chars=1000,
            pack_chars=100,
            **common,
        ),
        pred(
            "p3",
            repeat=repeat,
            category=p3_category,
            suspected_files=["docs/x.md", "src/c.py"],
            outcome="ACCEPTED",
            handled_by="LLM",
            latency_ms=200,
            tokens_estimated=20,
            raw_log_chars=2000,
            pack_chars=200,
            **common,
        ),
        pred(
            "t1",
            repeat=repeat,
            category="TEST_DEFECT",
            suspected_files=["tests/x.py"],
            outcome="REJECTED_UNGROUNDED",
            handled_by="LLM",
            latency_ms=300,
            tokens_estimated=30,
            raw_log_chars=3000,
            pack_chars=300,
            **common,
        ),
        pred(
            "e1",
            repeat=repeat,
            category="ENVIRONMENT",
            suspected_files=[],
            handled_by="RULE",
            raw_log_chars=400,
            pack_chars=40,
            reported_verdict="BLOCKED",
        ),
        pred(
            "n1",
            repeat=repeat,
            category="NOT_RUN",
            suspected_files=[],
            handled_by="RULE",
            raw_log_chars=500,
            pack_chars=50,
            reported_verdict="BLOCKED",
        ),
        pred(
            "r1",
            repeat=repeat,
            category="TO_INVESTIGATE",
            suspected_files=[],
            outcome="PROVIDER_INVALID",
            handled_by="LLM",
            latency_ms=400,
            tokens_estimated=40,
            raw_log_chars=4000,
            pack_chars=400,
            **common,
        ),
    ]


def ci_baseline() -> list[Prediction]:
    """B-CI: green CI for the NOT_RUN case (the classic False PASS), red elsewhere."""
    verdicts = {"n1": "PASS", "e1": "BLOCKED"}
    return [pred(c, "B-CI", reported_verdict=verdicts.get(c, "FAIL")) for c in TEST_IDS]


def write_predictions(path: Path, predictions: list[Prediction]) -> Path:
    path.write_text(render_predictions(predictions), encoding="utf-8", newline="\n")
    return path
