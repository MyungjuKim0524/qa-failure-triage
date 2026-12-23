"""PackBuilder on the real ``evidence-archive/`` runs (T-107, AC-019, AC-020).

Local part only (the archive is outside Git; skipped where absent). The change diff is a fake
(no network): the real-diff packs are produced by the task's local script and reported in
VERIFICATION. The five failures are the runs the Classifier leaves to the LLM (T-105 golden).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from qa_agent.collect.collector import run_prefix
from qa_agent.collect.diff_source import ChangedFile
from qa_agent.collect.importer import import_backup
from qa_agent.collect.raw_store import MANIFEST_NAME, RawStore
from qa_agent.domain.models import EvidenceKind
from qa_agent.evidence.pack_builder import ChangeRange, PackBuilder, PackLimits
from qa_agent.evidence.run_loader import load_run_evidence
from qa_agent.evidence.step_logs import parse_combined_log
from qa_agent.guardrails.sanitizer import Sanitizer
from qa_agent.guardrails.validator import file_segment_of_test_key
from qa_agent.rules.classify import classify
from qa_agent.rules.judge import judge
from qa_agent.rules.policy import load_policy

ROOT = Path(__file__).resolve().parents[3]
POLICY = load_policy(ROOT / "config" / "policy.academy.toml")
ARCHIVE = Path(os.environ.get("QA_EVIDENCE_ARCHIVE", r"D:\QA_agent\evidence-archive"))
SANITIZER = Sanitizer.from_config(ROOT / "config" / "sanitizer.toml", environ={})

pytestmark = pytest.mark.skipif(
    not (ARCHIVE / MANIFEST_NAME).is_file(),
    reason="evidence-archive/ is not present on this machine (it is outside Git)",
)

# run -> (tool, file segment of the pack test_key)
FAILURES = {
    50028571454: (
        "vitest",
        "frontend/src/features/message-operations/MessageOperationsPage.test.tsx",
    ),
    50083115790: ("pytest", "backend/tests/test_phase71_stabilization_integration.py"),
    50087821169: ("pytest", "backend/tests/test_phase71_stabilization_integration.py"),
    50130672035: ("playwright", "frontend/e2e/workflows.spec.ts"),
    50690726798: ("vitest", "frontend/src/features/analytics/AnalyticsPage.test.tsx"),
}


class _Diff:
    """Stands in for GitHub: one changed file, and the test file exists at head."""

    def changed_files(self, base: str, head: str) -> list[ChangedFile]:
        patch = "@@ -1 +1 @@\n-a\n+b\n"
        return [ChangedFile("frontend/src/changed.ts", "modified", 1, 1, patch)]

    def file_text(self, ref: str, path: str) -> str | None:
        return "\n".join(f"line {n}" for n in range(1, 400))


@pytest.fixture(scope="module")
def store(tmp_path_factory) -> RawStore:
    target = RawStore(tmp_path_factory.mktemp("store"))
    import_backup(ARCHIVE, target, run_ids=FAILURES)
    return target


def _packs(store: RawStore, run: int):
    ev = load_run_evidence(store, run)
    log = f"{run_prefix(run)}/log-attempt{ev.latest_attempt}.txt"
    logs = (
        parse_combined_log(store.read_bytes(log).decode("utf-8", errors="replace"))
        if store.exists(log)
        else {}
    )
    judged = judge(POLICY, ev)
    llm = classify(POLICY, ev, judged, step_logs=logs).llm_targets
    builder = PackBuilder(POLICY, SANITIZER, diff_source=_Diff())
    change = ChangeRange("a" * 40, "b" * 40)
    return [
        builder.build(c, evidence=ev, judged=judged, change=change, step_logs=logs) for c in llm
    ]


@pytest.mark.parametrize("run", list(FAILURES))
def test_each_real_failure_gives_one_bounded_clean_pack(store: RawStore, run: int) -> None:
    (built,) = _packs(store, run)
    tool, file = FAILURES[run]
    pack = built.pack
    dumped = pack.model_dump_json()
    assert pack.cluster.tool.value == tool
    assert pack.cluster.test_key.startswith(f"{tool}::{file}::")
    assert file_segment_of_test_key(pack) == file
    assert built.size_chars == len(dumped) <= PackLimits().max_chars  # AC-019
    refs = [e.ref for e in pack.evidence]
    assert refs == [f"E{n}" for n in range(1, len(refs) + 1)]  # AC-020
    assert all(e.source and e.text.strip() for e in pack.evidence)
    assert pack.evidence[0].kind is EvidenceKind.FAILURE_MESSAGE
    assert not re.search(r"\^\[\[|\x1b|\[\d+(?:;\d+)*m", dumped)  # T-110 handoff (2)
    assert SANITIZER.detect(dumped) == []
    assert json.loads(dumped)["deterministic_facts"]["check_status"] == "FAIL"
