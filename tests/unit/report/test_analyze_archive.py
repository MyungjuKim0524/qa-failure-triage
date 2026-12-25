"""``qa-agent analyze`` on the real ``evidence-archive/`` runs, offline (T-112, AC-015, AC-024).

Local part only: the archive is outside Git and the test is skipped where it is absent. The
archive is read only (the CLI imports a run into a temporary store under the output folder
after verifying the manifest). No network: ``--llm none`` and ``--llm fake`` only, no
DiffSource. GT-REAL is the test split (EVALUATION_PLAN, DEC-037): no real LLM run here.

Expected verdicts and clusters are the hand-reviewed goldens of the rules tests; this test does
not regenerate them.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from qa_agent.collect.raw_store import MANIFEST_NAME
from qa_agent.domain.models import AnalysisOutcome
from qa_agent.llm import FakeProvider
from qa_agent.report import SECTION_TITLES
from qa_agent.report.cli import analyze_run, fake_answer

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = Path(os.environ.get("QA_EVIDENCE_ARCHIVE", r"D:\QA_agent\evidence-archive"))
GOLDEN = ROOT / "tests" / "unit" / "rules" / "golden"

pytestmark = pytest.mark.skipif(
    not (ARCHIVE / MANIFEST_NAME).is_file(),
    reason="evidence-archive/ is not present on this machine (it is outside Git)",
)

GT_REAL = [50028571454, 50083115790, 50087821169, 50130672035, 50690726798]
RERUN = 50027729111
PROBE = 46344944384
BASE = 50702947696
TARGETS = [*GT_REAL, RERUN, PROBE, BASE]


def _golden(name: str) -> dict:
    return json.loads((GOLDEN / name).read_text(encoding="utf-8"))["runs"]


VERDICTS = _golden("archive-run-verdicts.json")
CLUSTERS = _golden("archive-run-clusters.json")


def _analyze(run: int, out: Path, mode: str):
    provider = FakeProvider(fake_answer) if mode == "fake" else None
    return analyze_run(
        ARCHIVE / "runs" / str(run),
        out,
        llm=mode,
        provider=provider,
        policy_path=ROOT / "config" / "policy.academy.toml",
        sanitizer_config=ROOT / "config" / "sanitizer.toml",
        environ={},
    )


def _head(report: str) -> str:
    return report.split(f"## {SECTION_TITLES[3]}")[0]


@pytest.mark.parametrize("run", sorted(int(r) for r in VERDICTS))
def test_verdict_and_clusters_match_the_reviewed_goldens(run: int, tmp_path: Path) -> None:
    result = _analyze(run, tmp_path, "none")
    expected = VERDICTS[str(run)]
    assert result.judged.verdict.verdict.value == expected["verdict"]
    assert list(result.judged.verdict.reasons) == expected["reasons"]
    assert [c.status.value for c in result.judged.checks] == [
        c["status"] for c in expected["checks"]
    ]
    keys = [(c.test_key, c.category) for c in result.classification.clusters]
    assert [(k, c.value if c else None) for k, c in keys] == [
        (c["test_key"], c["category"]) for c in CLUSTERS[str(run)]
    ]


@pytest.mark.parametrize("run", TARGETS)
def test_offline_runs_are_deterministic_and_the_llm_changes_nothing(
    run: int, tmp_path: Path
) -> None:
    first = _analyze(run, tmp_path / "none-1", "none")
    second = _analyze(run, tmp_path / "none-2", "none")
    fake = _analyze(run, tmp_path / "fake-1", "fake")
    fake2 = _analyze(run, tmp_path / "fake-2", "fake")
    reports = [r.report_path.read_bytes() for r in (first, second, fake, fake2)]
    assert reports[0] == reports[1] and reports[2] == reports[3]  # determinism

    targets = first.classification.llm_targets
    assert fake.provider_calls == len(targets)  # AC-015: one call per unclassified cluster
    assert set(fake.analyses) == {c.cluster_key for c in targets}
    assert all(a.outcome is AnalysisOutcome.ACCEPTED for a in fake.analyses.values())
    assert fake.judged == first.judged  # AC-024 on the real Judge
    assert fake.classification == first.classification
    assert _head(reports[0].decode()) == _head(reports[2].decode())

    log = tmp_path / "fake-1" / "logs"
    records = [json.loads(x) for x in (log / "pack-build.jsonl").read_text().splitlines()]
    assert len(records) == len(fake.packs)
    assert all(r["sanitizer_fixed_point"] is True for r in records)  # T-107 handoff ⑦
    if records:  # T-107 handoff ①: the pack log and the transmission audit share the hash
        audits = [
            json.loads(x) for x in (log / "transmission-audit.jsonl").read_text().splitlines()
        ]
        assert [a["pack_sha256"] for a in audits] == [r["pack_sha256"] for r in records]
        assert all(a["decision"] == "ALLOWED" for a in audits)


def test_gt_real_runs_each_send_one_pack_and_rerun_probe_base_send_none(tmp_path: Path) -> None:
    counts = {run: len(_analyze(run, tmp_path / str(run), "none").packs) for run in TARGETS}
    assert counts == {**dict.fromkeys(GT_REAL, 1), RERUN: 0, PROBE: 0, BASE: 0}
