"""Classifier on real archived JUnit files (T-105, AC-013..AC-015).

CI-safe part: byte-identical fixtures in ``tests/fixtures/junit`` (the two Vitest files of run
50027729111 and the real failing files of two other runs).
Local part: the real ``evidence-archive/`` (20 runs, outside Git), skipped where it is absent.
``golden/archive-run-clusters.json`` was reviewed by hand against the failure index in
``evidence-archive/README.md``; the tests never regenerate it.
"""

import json
import os
from pathlib import Path

import pytest
from judge_builders import GOOD_JOBS, evidence

from qa_agent.collect.collector import run_prefix
from qa_agent.collect.importer import import_backup
from qa_agent.collect.raw_store import MANIFEST_NAME, RawStore
from qa_agent.domain.models import Category, TestStatus, Verdict
from qa_agent.evidence.run_loader import load_run_evidence
from qa_agent.evidence.step_logs import parse_combined_log
from qa_agent.rules.classify import RULE_FLAKY, DecidedBy, classify
from qa_agent.rules.judge import JobFact, judge
from qa_agent.rules.normalize import normalize_message
from qa_agent.rules.policy import load_policy

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "fixtures" / "junit"
GOLDEN = Path(__file__).parent / "golden"
POLICY = load_policy(ROOT / "config" / "policy.academy.toml")
REAL_ARCHIVE = Path(os.environ.get("QA_EVIDENCE_ARCHIVE", r"D:\QA_agent\evidence-archive"))

FLAKY_KEY = (
    "src/features/message-operations/MessageOperationsPage.test.tsx::"
    "MessageOperationsPage > opens the class being worked on in another screen"
)
# The failure of that test in attempt 1 and in run 50028571454, normalized and hashed.
FLAKY_NORMALIZED = (
    'AssertionError expected "vi.fn()" to be called with arguments: '
    "[ <n>, Any<String>, Any<String>, …(<n>) ] Number of calls: <n>"
)
FLAKY_HASH = "9319a4044eb3847f7ec7c2f280d9ce3d7bb5850fea80536bd279b09661b2f364"


def _fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def _base_files() -> dict[tuple[str, str], bytes]:
    base = "run-50702947696"
    return {
        ("junit-backend-1", "pytest-unit.xml"): _fixture(f"{base}/pytest-unit.xml"),
        ("junit-backend-1", "pytest-postgres.xml"): _fixture(f"{base}/pytest-postgres.xml"),
        ("junit-frontend-1", "vitest.xml"): _fixture(f"{base}/vitest.xml"),
        ("junit-e2e-1", "playwright.xml"): _fixture(f"{base}/playwright.xml"),
    }


def _rerun_files() -> dict[tuple[str, str], bytes]:
    """Run 50027729111 as far as the fixtures go: Vitest attempt 1 failed, attempt 2 passed."""
    files = _base_files()
    files[("junit-frontend-1", "vitest.xml")] = _fixture("run-50027729111/vitest-attempt1.xml")
    files[("junit-frontend-2", "vitest.xml")] = _fixture("run-50027729111/vitest-attempt2.xml")
    return files


def _rerun_evidence():
    jobs = {n: JobFact(name=n, attempt=1, conclusion=c) for n, c in GOOD_JOBS.items()}
    jobs["Frontend"] = JobFact(name="Frontend", attempt=2, conclusion="success")
    return evidence(_rerun_files(), job_map=jobs, latest_attempt=2)


# --------------------------------------------------------------- AC-013 on the real files
def test_ac013_real_rerun_files_make_the_run_unstable() -> None:
    result = judge(POLICY, _rerun_evidence())
    assert result.verdict.verdict is Verdict.UNSTABLE
    assert f"check:vitest:flaky_candidate:{FLAKY_KEY}" in result.verdict.reasons
    vitest = next(c for c in result.checks if c.check_id == "vitest")
    assert vitest.status.value == "PASS"
    assert vitest.counts is not None and (vitest.counts.passed, vitest.counts.failed) == (121, 0)


def test_ac013_real_rerun_candidate_has_both_attempts() -> None:
    (candidate,) = judge(POLICY, _rerun_evidence()).flaky
    assert candidate.test_key == FLAKY_KEY
    assert [(a.n, a.status) for a in candidate.attempts] == [
        (1, TestStatus.FAILED),
        (2, TestStatus.PASSED),
    ]
    assert candidate.message_hash == FLAKY_HASH


def test_ac013_real_rerun_is_a_flaky_cluster_the_llm_never_sees() -> None:
    ev = _rerun_evidence()
    result = classify(POLICY, ev, judge(POLICY, ev))
    (cluster,) = result.clusters
    assert (cluster.category, cluster.decided_by, cluster.rule) == (
        Category.FLAKY,
        DecidedBy.RULE,
        RULE_FLAKY,
    )
    assert result.llm_targets == ()


def test_the_real_vitest_failure_normalizes_to_the_pinned_text_and_hash() -> None:
    """Pins the normalization: a change here changes every stored cluster hash."""
    (candidate,) = judge(POLICY, _rerun_evidence()).flaky
    assert candidate.message_hash == FLAKY_HASH
    from qa_agent.parsers import junit_vitest
    from qa_agent.rules.normalize import failure_text

    parsed = junit_vitest.parse_bytes(_fixture("run-50027729111/vitest-attempt1.xml"))
    (case,) = [c for c in parsed.cases if c.result.status is TestStatus.FAILED]
    text = failure_text(case.failure_type, case.failure_message, case.failure_text)
    assert normalize_message(text) == FLAKY_NORMALIZED


def test_the_first_attempt_file_alone_is_a_plain_failure_cluster_for_the_llm() -> None:
    """Counter-case: one artifact, no history: a real failure, not a flaky candidate."""
    files = _base_files()
    files[("junit-frontend-1", "vitest.xml")] = _fixture("run-50027729111/vitest-attempt1.xml")
    ev = evidence(files, run_conclusion="failure")
    jobs = dict(ev.jobs) | {"Frontend": JobFact("Frontend", 1, "failure")}
    ev = evidence(files, job_map=jobs, run_conclusion="failure")
    judged = judge(POLICY, ev)
    assert judged.verdict.verdict is Verdict.FAIL
    result = classify(POLICY, ev, judged)
    (cluster,) = result.clusters
    assert cluster.category is None
    assert cluster.message_hash == FLAKY_HASH
    assert result.llm_targets == (cluster,)


@pytest.mark.parametrize(
    ("artifact", "check_file", "fixture", "job", "expected_key_part"),
    [
        (
            "junit-backend-1",
            "pytest-postgres.xml",
            "run-50083115790/pytest-postgres.xml",
            "Backend",
            "test_status_changes_outside_the_api_leave_dated_pauses",
        ),
        (
            "junit-e2e-1",
            "playwright.xml",
            "run-50130672035/playwright.xml",
            "E2E",
            "분석 화면에서 출결·성적 원본 기록으로 이동할 수 있다",
        ),
    ],
)
def test_real_failing_files_are_one_unclassified_cluster_each(
    artifact, check_file, fixture, job, expected_key_part
) -> None:
    files = _base_files()
    files[(artifact, check_file)] = _fixture(fixture)
    jobs = {n: JobFact(name=n, attempt=1, conclusion=c) for n, c in GOOD_JOBS.items()}
    jobs[job] = JobFact(job, 1, "failure")
    ev = evidence(files, job_map=jobs, run_conclusion="failure")
    result = classify(POLICY, ev, judge(POLICY, ev))
    (cluster,) = result.clusters
    assert expected_key_part in cluster.test_key
    assert cluster.category is None  # neither flaky nor an environment signature
    assert result.llm_targets == (cluster,)


# ------------------------------------------------------------------- local: real archive
real_only = pytest.mark.skipif(
    not (REAL_ARCHIVE / MANIFEST_NAME).is_file(),
    reason="evidence-archive/ is not present on this machine (it is outside Git)",
)


def _cluster_doc(cluster) -> dict:
    return {
        "kind": cluster.kind.value,
        "check_id": cluster.check_id,
        "tool": cluster.tool.value,
        "test_key": cluster.test_key,
        "occurrences": cluster.occurrences,
        "message_hash": cluster.message_hash,
        "category": cluster.category.value if cluster.category else None,
        "decided_by": cluster.decided_by.value,
        "rule": cluster.rule,
    }


def _classify_archive(tmp_path: Path) -> dict[str, list[dict]]:
    store = RawStore(tmp_path / "store")
    imported = import_backup(REAL_ARCHIVE, store)
    out: dict[str, list[dict]] = {}
    for run in imported.runs:
        ev = load_run_evidence(store, run)
        log = f"{run_prefix(run)}/log-attempt{ev.latest_attempt}.txt"
        logs = (
            parse_combined_log(store.read_bytes(log).decode("utf-8", errors="replace"))
            if store.exists(log)
            else {}
        )
        result = classify(POLICY, ev, judge(POLICY, ev), step_logs=logs)
        out[str(run)] = [_cluster_doc(c) for c in result.clusters]
    return out


@real_only
def test_real_archive_clusters_match_the_golden_file(tmp_path: Path) -> None:
    golden = json.loads((GOLDEN / "archive-run-clusters.json").read_text(encoding="utf-8"))
    assert _classify_archive(tmp_path) == golden["runs"]
    assert golden["policy_version"] == POLICY.version


@real_only
def test_real_archive_classification_agrees_with_the_failure_index(tmp_path: Path) -> None:
    """Independent of the golden file: what the failure index says about the archived runs."""
    actual = _classify_archive(tmp_path)
    assert len(actual) == 20
    flaky_runs = {r for r, cs in actual.items() if any(c["category"] == "FLAKY" for c in cs)}
    assert flaky_runs == {"50027729111"}  # the one run with a same-SHA retry that passed
    assert not any(c["category"] == "ENVIRONMENT" for cs in actual.values() for c in cs)
    # five real failures, each one cluster the LLM would analyze
    llm = {r: cs for r, cs in actual.items() if any(c["category"] is None for c in cs)}
    assert set(llm) == {"50028571454", "50083115790", "50087821169", "50130672035", "50690726798"}
    assert all(len(cs) == 1 for cs in llm.values())
    # the same cause in different runs is the same message hash
    assert llm["50083115790"][0]["message_hash"] == llm["50087821169"][0]["message_hash"]
    flaky = actual["50027729111"][0]
    assert llm["50028571454"][0]["message_hash"] == flaky["message_hash"] == FLAKY_HASH
