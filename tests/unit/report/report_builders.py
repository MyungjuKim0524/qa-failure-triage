"""Synthetic inputs for the report tests (no real data, no network).

Judge and Classifier results are built directly from their public dataclasses; LLM results
come from ``TriageAnalyzer`` with a ``FakeProvider`` (the production analysis path) or, for
states the fake cannot reach cheaply, from the ``ClusterAnalysis`` dataclass itself.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from qa_agent.domain.models import (
    AttemptFact,
    Category,
    CheckResult,
    CheckStatus,
    Counts,
    EvidencePack,
    RunVerdict,
    TestStatus,
    Tool,
    Verdict,
)
from qa_agent.llm import (
    AnalysisRecord,
    CallLimiter,
    ClusterAnalysis,
    FakeProvider,
    ProviderReply,
    ReplyKind,
    TriageAnalyzer,
)
from qa_agent.llm.fake import failure, ok
from qa_agent.rules.classify import Classification, ClusterKind, DecidedBy, FailureCluster
from qa_agent.rules.judge import FlakyCandidate, JudgeResult

ROOT = Path(__file__).resolve().parents[3]
PACK_DIR = ROOT / "tests" / "fixtures" / "packs"
SANITIZER_CONFIG = ROOT / "config" / "sanitizer.toml"
SYNTH_ENV = {
    "QA_BEMYAGENT_URL": "https://qa-failure-triage-0000.agent.example/agent/v1/run",
    "QA_BEMYAGENT_API_KEY": "SYNTHkey-report-0000-0001",
}

VALID_ANSWER = {
    "category": "PRODUCT_DEFECT",
    "hypothesis": "E3 stops after the first placeholder, so {course} stays unreplaced (E1).",
    "evidence_refs": ["E1", "E3"],
    "suspected_files": ["backend/app/services/template_render.py"],
    "confidence": "HIGH",
    "next_check": "Remove the break in E3 and rerun the template test.",
    "insufficient_evidence": False,
}


def load_pack(name: str) -> EvidencePack:
    return EvidencePack.model_validate_json((PACK_DIR / name).read_text(encoding="utf-8"))


class _FakeTime:
    def __init__(self) -> None:
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def analyze(
    pack: EvidencePack,
    replies: list[ProviderReply] | Callable[[str], ProviderReply],
    tmp_path: Path,
    *,
    max_clusters_per_run: int = 20,
    analyzer: TriageAnalyzer | None = None,
) -> ClusterAnalysis:
    """One production analysis with a FakeProvider (``analyzer`` reuses a run's analyzer)."""
    if analyzer is None:
        clock = _FakeTime()
        analyzer = TriageAnalyzer(
            FakeProvider(replies),
            sanitizer_config=SANITIZER_CONFIG,
            limiter=CallLimiter(monotonic=clock.monotonic, sleep=clock.sleep),
            log_dir=tmp_path / "logs",
            environ=dict(SYNTH_ENV),
            clock=lambda: "2026-12-26T00:00:00+00:00",
            max_clusters_per_run=max_clusters_per_run,
        )
    return analyzer.analyze(pack)


def answer(**changes: object) -> ProviderReply:
    return ok({**VALID_ANSWER, **changes})


def record(outcome, reason: str | None = None, attempt: int = 1) -> AnalysisRecord:
    """A hand-built provider attempt, for outcomes that are costly to provoke."""
    return AnalysisRecord(
        analysis_id=f"a{attempt}",
        run_id=None,
        cluster_ref=None,
        attempt=attempt,
        provider="fake",
        release_version="fake-release",
        prompt_version="triage-v1",
        input_hash=None,
        pack_size=None,
        masked_count=0,
        http_status=None,
        latency_ms=None,
        outcome=outcome,
        reason=reason,
        output=None,
        output_masked=False,
        output_mask_counts={},
        created_at="2026-12-26T00:00:00+00:00",
    )


# ------------------------------------------------------------------ Judge / Classifier
def check(
    check_id: str,
    status: CheckStatus,
    *,
    required: bool = True,
    reason: str | None = None,
    counts: Counts | None = None,
) -> CheckResult:
    return CheckResult(
        check_id=check_id, required=required, status=status, counts=counts, reason=reason
    )


def judged(
    verdict: Verdict,
    checks: tuple[CheckResult, ...],
    reasons: list[str],
    flaky: tuple[FlakyCandidate, ...] = (),
) -> JudgeResult:
    return JudgeResult(
        checks=checks,
        flaky=flaky,
        verdict=RunVerdict(
            verdict=verdict,
            reasons=reasons,
            policy_version="policy-synthetic-1",
            rule_version="judge-synthetic-1",
        ),
    )


def cluster(
    key: str,
    *,
    tool: Tool = Tool.PYTEST,
    category: Category | None = None,
    rule: str | None = None,
    occurrences: int = 1,
    kind: ClusterKind = ClusterKind.TEST,
    check_id: str | None = "backend-unit",
) -> FailureCluster:
    return FailureCluster(
        cluster_key=f"key-{key}",
        kind=kind,
        check_id=check_id,
        tool=tool,
        test_key=key,
        message_hash="h",
        occurrences=occurrences,
        category=category,
        decided_by=DecidedBy.RULE if category else DecidedBy.NONE,
        rule=rule,
    )


def classification(*clusters: FailureCluster) -> Classification:
    return Classification(clusters=tuple(clusters))


def flaky(test_key: str, check_id: str = "backend-unit") -> FlakyCandidate:
    return FlakyCandidate(
        check_id=check_id,
        test_key=test_key,
        tool=Tool.PYTEST,
        attempts=(
            AttemptFact(n=1, status=TestStatus.FAILED),
            AttemptFact(n=2, status=TestStatus.PASSED),
        ),
        message_hash="h",
    )


def pack_json(name: str) -> dict:
    return json.loads((PACK_DIR / name).read_text(encoding="utf-8"))


# ----------------------------------------------------------------------- scenarios
def _mapped(*pairs: tuple[FailureCluster, EvidencePack | None]) -> dict[str, EvidencePack]:
    return {c.cluster_key: p for c, p in pairs if p is not None}


def run_failed_with_candidate(tmp_path: Path):
    """FAIL run: one test cluster the LLM explained (accepted) and one the rules decided."""
    pack = load_pack("pack-01-product-defect.json")
    c1 = cluster(pack.cluster.test_key)
    c2 = cluster(
        "tests.integration.test_repo.TestRepo.test_insert",
        category=Category.ENVIRONMENT,
        rule="env:connection_refused",
        occurrences=2,
        check_id="backend-postgres",
    )
    checks = (
        check(
            "backend-unit",
            CheckStatus.FAIL,
            reason="failed_cases",
            counts=Counts(total=40, passed=39, failed=1, errors=0, skipped=0),
        ),
        check(
            "backend-postgres",
            CheckStatus.FAIL,
            reason="failed_cases",
            counts=Counts(total=12, passed=10, failed=2, errors=0, skipped=0),
        ),
        check(
            "frontend-vitest",
            CheckStatus.PASS,
            counts=Counts(total=25, passed=24, failed=0, errors=0, skipped=1),
        ),
    )
    judged_run = judged(
        Verdict.FAIL,
        checks,
        ["check:backend-unit:failed_cases", "check:backend-postgres:failed_cases"],
    )
    analysis = analyze(pack, [answer()], tmp_path)
    return (
        judged_run,
        classification(c1, c2),
        _mapped((c1, pack)),
        {c1.cluster_key: analysis},
    )


def run_llm_not_accepted(tmp_path: Path):
    """FAIL run where the LLM gave no usable candidate: rejected, call error, insufficient
    evidence, skipped by the per-run cluster limit, and not called at all."""
    packs_by_name = {
        n: load_pack(f"pack-0{n}-{s}.json")
        for n, s in ((2, "test-defect"), (3, "environment"), (4, "insufficient"))
    }
    clusters = [
        cluster(packs_by_name[2].cluster.test_key, tool=Tool.VITEST),
        cluster(packs_by_name[3].cluster.test_key, check_id="backend-postgres"),
        cluster(packs_by_name[4].cluster.test_key, tool=Tool.PLAYWRIGHT),
        cluster("tests.test_limit.TestLimit.test_fourth"),
        cluster("uncalled::tests.test_none.TestNone.test_fifth"),
    ]
    packs = {
        clusters[0].cluster_key: packs_by_name[2],
        clusters[1].cluster_key: packs_by_name[3],
        clusters[2].cluster_key: packs_by_name[4],
        clusters[3].cluster_key: load_pack("pack-01-product-defect.json"),
    }
    clock = _FakeTime()
    analyzer = TriageAnalyzer(
        FakeProvider(
            [
                answer(evidence_refs=["E9"]),
                failure(ReplyKind.FATAL, 400, reason="HTTP_400"),
                ok(
                    {
                        **VALID_ANSWER,
                        "category": "TO_INVESTIGATE",
                        "confidence": "LOW",
                        # C3's pack holds only E1 (a Playwright failure message): the text
                        # must not talk about evidence or files that pack does not have
                        "hypothesis": "E1 shows the weekly class was not created; the pack"
                        " has nothing else to tell why.",
                        "next_check": "Collect the Playwright trace and rerun the schedule spec.",
                        "evidence_refs": ["E1"],
                        "suspected_files": [],
                        "insufficient_evidence": True,
                    }
                ),
            ]
        ),
        sanitizer_config=SANITIZER_CONFIG,
        limiter=CallLimiter(monotonic=clock.monotonic, sleep=clock.sleep),
        log_dir=tmp_path / "logs",
        environ=dict(SYNTH_ENV),
        clock=lambda: "2026-12-26T00:00:00+00:00",
        max_clusters_per_run=3,
    )
    analyses = {
        c.cluster_key: analyzer.analyze(packs[c.cluster_key]) for c in clusters[:4]
    }  # the fourth call is skipped by the limit and sends nothing
    checks = (
        check(
            "backend-unit",
            CheckStatus.FAIL,
            reason="failed_cases",
            counts=Counts(total=10, passed=5, failed=3, errors=2, skipped=0),
        ),
    )
    judged_run = judged(Verdict.FAIL, checks, ["check:backend-unit:failed_cases"])
    return judged_run, classification(*clusters), packs, analyses


def run_unstable_not_run():
    """UNSTABLE run: a retry that passed, an unreadable history, an expired optional check,
    a skipped optional job; the only cluster is decided by a rule (no LLM)."""
    key = "tests.test_flaky.TestFlaky.test_sometimes"
    candidate = flaky(key)
    checks = (
        check(
            "backend-unit",
            CheckStatus.PASS,
            counts=Counts(total=40, passed=40, failed=0, errors=0, skipped=0),
        ),
        check(
            "frontend-vitest",
            CheckStatus.PASS,
            counts=Counts(total=25, passed=25, failed=0, errors=0, skipped=0),
        ),
        check("e2e-smoke", CheckStatus.NOT_RUN, required=False, reason="evidence_expired"),
        check("lint", CheckStatus.NA, required=False, reason="job_skipped"),
    )
    judged_run = judged(
        Verdict.UNSTABLE,
        checks,
        [
            f"check:backend-unit:flaky_candidate:{key}",
            "check:frontend-vitest:attempt_history_unavailable:1",
            "check:e2e-smoke:evidence_expired",
            "check:lint:job_skipped",
        ],
        flaky=(candidate,),
    )
    c1 = cluster(key, category=Category.FLAKY, rule="flaky_attempt_history", occurrences=1)
    return judged_run, classification(c1), {}, {}
