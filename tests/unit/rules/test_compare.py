"""Pure unit tests for CI run comparator (T-303, REQ-006, AC-016..018, DEC-051)."""

from __future__ import annotations

import copy
from collections.abc import Mapping

import pytest

from qa_agent.domain.comparison import (
    CaseChangeKind,
    CheckComparisonStatus,
    ComparisonVerdict,
    RunRef,
)
from qa_agent.domain.models import (
    CheckResult,
    CheckStatus,
    Counts,
    RunVerdict,
    TestStatus,
    Tool,
    Verdict,
)
from qa_agent.rules.compare import (
    BASE_CHECK_UNUSABLE,
    BASE_NOT_OLDER_THAN_TARGET,
    BASE_NOT_PASS,
    CHECK_NOT_RUN_IN_TARGET,
    CREATED_AT_INVALID,
    CREATED_AT_MISSING,
    INCOMPARABLE_WARNING,
    POLICY_CHECKS_MISMATCH,
    POLICY_VERSION_MISMATCH,
    REPO_MISMATCH,
    REPO_MISSING,
    RULE_VERSION,
    SAME_RUN,
    RunSnapshot,
    classify_case,
    compare_runs,
    compute_gate,
)
from qa_agent.rules.judge import JobFact, JudgeResult, RunEvidence, used_check_cases
from qa_agent.rules.policy import CheckPolicy, Policy

REPO = "example-owner/example-repo"
POLICY_VER = "academy-3"
BASE_TS = "2026-12-17T10:00:00Z"
TARGET_TS = "2026-12-17T11:00:00Z"


def _counts(statuses: Mapping[str, TestStatus]) -> Counts:
    return Counts.from_statuses(list(statuses.values()))


def _snapshot(
    *,
    run_id: int,
    created_at: str | None,
    cases_by_check: Mapping[str, Mapping[str, TestStatus]],
    check_specs: tuple[tuple[str, bool, CheckStatus, str | None], ...] | None = None,
    verdict: Verdict = Verdict.PASS,
    repo: str | None = REPO,
    policy_version: str = POLICY_VER,
    head_sha: str | None = "a" * 40,
    input_digest: str | None = "0" * 64,
) -> RunSnapshot:
    if check_specs is None:
        checks = tuple(
            CheckResult(
                check_id=cid,
                required=True,
                status=(
                    CheckStatus.FAIL
                    if any(s in (TestStatus.FAILED, TestStatus.ERROR) for s in cases.values())
                    else CheckStatus.PASS
                ),
                counts=_counts(cases),
                reason=(
                    "failed_cases"
                    if any(s in (TestStatus.FAILED, TestStatus.ERROR) for s in cases.values())
                    else None
                ),
            )
            for cid, cases in cases_by_check.items()
        )
    else:
        checks = tuple(
            CheckResult(
                check_id=cid,
                required=req,
                status=st,
                counts=_counts(cases_by_check[cid]) if cid in cases_by_check else None,
                reason=reason,
            )
            for cid, req, st, reason in check_specs
        )
    judged = JudgeResult(
        checks=checks,
        verdict=RunVerdict(
            verdict=verdict,
            reasons=[],
            policy_version=policy_version,
            rule_version="judge-2",
        ),
    )
    ref = RunRef(
        run_id=run_id,
        repo=repo,
        head_sha=head_sha,
        created_at=created_at,
        policy_version=policy_version,
        verdict=verdict,
        input_digest=input_digest,
    )
    return RunSnapshot(ref=ref, judged=judged, cases_by_check=cases_by_check)


# ------------------------------------------------------------------ classify_case matrix
@pytest.mark.parametrize(
    ("base", "target", "expected"),
    [
        (TestStatus.PASSED, TestStatus.FAILED, CaseChangeKind.NEW_FAILURE),
        (TestStatus.PASSED, TestStatus.ERROR, CaseChangeKind.NEW_FAILURE),
        (TestStatus.SKIPPED, TestStatus.FAILED, CaseChangeKind.NEW_FAILURE),
        (TestStatus.SKIPPED, TestStatus.ERROR, CaseChangeKind.NEW_FAILURE),
        (None, TestStatus.FAILED, CaseChangeKind.NEW_FAILURE),
        (None, TestStatus.ERROR, CaseChangeKind.NEW_FAILURE),
        (TestStatus.FAILED, TestStatus.FAILED, CaseChangeKind.PERSISTENT_FAILURE),
        (TestStatus.FAILED, TestStatus.ERROR, CaseChangeKind.PERSISTENT_FAILURE),
        (TestStatus.ERROR, TestStatus.FAILED, CaseChangeKind.PERSISTENT_FAILURE),
        (TestStatus.ERROR, TestStatus.ERROR, CaseChangeKind.PERSISTENT_FAILURE),
        (TestStatus.FAILED, TestStatus.PASSED, CaseChangeKind.RESOLVED),
        (TestStatus.ERROR, TestStatus.PASSED, CaseChangeKind.RESOLVED),
        (TestStatus.PASSED, None, CaseChangeKind.DISAPPEARED),
        (TestStatus.FAILED, None, CaseChangeKind.DISAPPEARED),
        (TestStatus.ERROR, None, CaseChangeKind.DISAPPEARED),
        (TestStatus.SKIPPED, None, CaseChangeKind.DISAPPEARED),
        (TestStatus.PASSED, TestStatus.SKIPPED, CaseChangeKind.NEW_SKIP),
        (TestStatus.FAILED, TestStatus.SKIPPED, CaseChangeKind.NEW_SKIP),
        (TestStatus.ERROR, TestStatus.SKIPPED, CaseChangeKind.NEW_SKIP),
        (None, TestStatus.PASSED, CaseChangeKind.ADDED),
        (None, TestStatus.SKIPPED, CaseChangeKind.ADDED),
        (TestStatus.PASSED, TestStatus.PASSED, None),
        (TestStatus.SKIPPED, TestStatus.SKIPPED, None),
        (TestStatus.SKIPPED, TestStatus.PASSED, None),
        (None, None, None),
    ],
)
def test_classify_case_full_transition_matrix(
    base: TestStatus | None, target: TestStatus | None, expected: CaseChangeKind | None
) -> None:
    assert classify_case(base, target) is expected


# ------------------------------------------------------------------ C2, C3, C9, C10
def test_c2_n03_shape_13_disappeared_blocks_gate_without_changing_judge() -> None:
    """C2 (AC-017): base 141 cases -> target missing 13 cases; Judge PASS kept, gate BLOCKED."""
    kept = {f"tests.test_keep::test_{i:03d}": TestStatus.PASSED for i in range(128)}
    dropped = {
        f"tests.test_phase10_analytics_integration::test_m_{i:02d}": TestStatus.PASSED
        for i in range(13)
    }
    base = _snapshot(
        run_id=100,
        created_at=BASE_TS,
        cases_by_check={"pytest-postgres": {**kept, **dropped}},
        verdict=Verdict.PASS,
    )
    target = _snapshot(
        run_id=101,
        created_at=TARGET_TS,
        cases_by_check={"pytest-postgres": dict(kept)},
        verdict=Verdict.PASS,
    )
    before_target = copy.deepcopy(target.judged)

    res = compare_runs(base, target)
    assert res.rule_version == RULE_VERSION
    assert res.comparison_verdict is ComparisonVerdict.REGRESSION
    assert res.counts[CaseChangeKind.DISAPPEARED] == 13
    assert res.unchanged == 128
    assert res.gate.judge_verdict is Verdict.PASS
    assert res.gate.gate_verdict is Verdict.BLOCKED
    assert "compare:pytest-postgres:DISAPPEARED:13" in res.gate.reasons
    assert target.judged == before_target  # DEC-001: Judge verdict untouched


def test_c3_new_skip_and_base_absent_new_failure() -> None:
    """C3 (AC-018): P->S becomes NEW_SKIP, None->F has base_absent=True."""
    base = _snapshot(
        run_id=100,
        created_at=BASE_TS,
        cases_by_check={
            "vitest": {
                "a.test.ts::stays_passed": TestStatus.PASSED,
                "a.test.ts::newly_skipped": TestStatus.PASSED,
                "a.test.ts::already_skipped": TestStatus.SKIPPED,
            }
        },
        verdict=Verdict.PASS,
    )
    target = _snapshot(
        run_id=101,
        created_at=TARGET_TS,
        cases_by_check={
            "vitest": {
                "a.test.ts::stays_passed": TestStatus.PASSED,
                "a.test.ts::newly_skipped": TestStatus.SKIPPED,
                "a.test.ts::already_skipped": TestStatus.SKIPPED,
                "a.test.ts::brand_new_fail": TestStatus.FAILED,
            }
        },
        verdict=Verdict.FAIL,
    )

    res = compare_runs(base, target)
    assert res.comparison_verdict is ComparisonVerdict.REGRESSION
    assert res.counts[CaseChangeKind.NEW_SKIP] == 1
    assert res.counts[CaseChangeKind.NEW_FAILURE] == 1
    assert res.unchanged == 2
    changes = {(c.kind, c.test_key): c for c in res.checks[0].changes}
    assert changes[(CaseChangeKind.NEW_FAILURE, "a.test.ts::brand_new_fail")].base_absent is True
    assert changes[(CaseChangeKind.NEW_SKIP, "a.test.ts::newly_skipped")].base_absent is False
    # Judge is FAIL -> gate stays FAIL (not downgraded to BLOCKED)
    assert res.gate.gate_verdict is Verdict.FAIL


def test_c9_renamed_test_is_disappeared_plus_added() -> None:
    """C9: no similarity matching; rename reports DISAPPEARED + ADDED."""
    base = _snapshot(
        run_id=10,
        created_at=BASE_TS,
        cases_by_check={"pytest-unit": {"tests.test_a::test_old_name": TestStatus.PASSED}},
    )
    target = _snapshot(
        run_id=11,
        created_at=TARGET_TS,
        cases_by_check={"pytest-unit": {"tests.test_a::test_new_name": TestStatus.PASSED}},
    )
    res = compare_runs(base, target)
    assert res.counts[CaseChangeKind.DISAPPEARED] == 1
    assert res.counts[CaseChangeKind.ADDED] == 1
    assert res.comparison_verdict is ComparisonVerdict.REGRESSION


def test_c10_parametrize_partial_disappearance() -> None:
    """C10: parametrize keys are compared literally; only missing parameter is DISAPPEARED."""
    base = _snapshot(
        run_id=10,
        created_at=BASE_TS,
        cases_by_check={
            "pytest-unit": {
                "tests.test_p::test_x[a]": TestStatus.PASSED,
                "tests.test_p::test_x[b]": TestStatus.PASSED,
                "tests.test_p::test_x[c]": TestStatus.PASSED,
            }
        },
    )
    target = _snapshot(
        run_id=11,
        created_at=TARGET_TS,
        cases_by_check={
            "pytest-unit": {
                "tests.test_p::test_x[a]": TestStatus.PASSED,
                "tests.test_p::test_x[c]": TestStatus.PASSED,
            }
        },
    )
    res = compare_runs(base, target)
    disappeared = [
        c.test_key for c in res.checks[0].changes if c.kind is CaseChangeKind.DISAPPEARED
    ]
    assert disappeared == ["tests.test_p::test_x[b]"]
    assert res.unchanged == 2


# ------------------------------------------------------------------ C4, C5, C6 comparability
def test_c4_same_run_is_incomparable() -> None:
    snap = _snapshot(
        run_id=500, created_at=BASE_TS, cases_by_check={"pytest-unit": {"k": TestStatus.PASSED}}
    )
    res = compare_runs(snap, snap)
    assert res.comparison_verdict is ComparisonVerdict.INCOMPARABLE
    assert SAME_RUN in res.reasons
    assert res.checks == ()
    assert res.gate.gate_verdict is Verdict.PASS
    assert res.gate.warning == INCOMPARABLE_WARNING


@pytest.mark.parametrize("bad_verdict", [Verdict.UNSTABLE, Verdict.FAIL, Verdict.BLOCKED])
def test_c5_non_pass_base_is_incomparable(bad_verdict: Verdict) -> None:
    base = _snapshot(
        run_id=10,
        created_at=BASE_TS,
        cases_by_check={"pytest-unit": {"k": TestStatus.PASSED}},
        verdict=bad_verdict,
    )
    target = _snapshot(
        run_id=11,
        created_at=TARGET_TS,
        cases_by_check={"pytest-unit": {"k": TestStatus.PASSED}},
        verdict=Verdict.PASS,
    )
    res = compare_runs(base, target)
    assert res.comparison_verdict is ComparisonVerdict.INCOMPARABLE
    assert BASE_NOT_PASS in res.reasons
    assert res.checks == ()


def test_c6_different_policy_version_or_checks_is_incomparable() -> None:
    base = _snapshot(
        run_id=10,
        created_at=BASE_TS,
        cases_by_check={"pytest-unit": {"k": TestStatus.PASSED}},
        policy_version="academy-2",
    )
    target = _snapshot(
        run_id=11,
        created_at=TARGET_TS,
        cases_by_check={"pytest-unit": {"k": TestStatus.PASSED}},
        policy_version="academy-3",
    )
    res = compare_runs(base, target)
    assert res.comparison_verdict is ComparisonVerdict.INCOMPARABLE
    assert POLICY_VERSION_MISMATCH in res.reasons

    # Same version string, different check requiredness -> fail closed
    base2 = _snapshot(
        run_id=10,
        created_at=BASE_TS,
        cases_by_check={"pytest-unit": {"k": TestStatus.PASSED}},
        check_specs=(("pytest-unit", True, CheckStatus.PASS, None),),
    )
    target2 = _snapshot(
        run_id=11,
        created_at=TARGET_TS,
        cases_by_check={"pytest-unit": {"k": TestStatus.PASSED}},
        check_specs=(("pytest-unit", False, CheckStatus.PASS, None),),
    )
    res2 = compare_runs(base2, target2)
    assert res2.comparison_verdict is ComparisonVerdict.INCOMPARABLE
    assert POLICY_CHECKS_MISMATCH in res2.reasons


def test_repo_and_timestamp_comparability_checks() -> None:
    ok_cases = {"pytest-unit": {"k": TestStatus.PASSED}}

    # Repo missing / mismatch
    res_missing = compare_runs(
        _snapshot(run_id=1, created_at=BASE_TS, cases_by_check=ok_cases, repo=None),
        _snapshot(run_id=2, created_at=TARGET_TS, cases_by_check=ok_cases, repo=REPO),
    )
    assert REPO_MISSING in res_missing.reasons

    res_mismatch = compare_runs(
        _snapshot(run_id=1, created_at=BASE_TS, cases_by_check=ok_cases, repo="a/b"),
        _snapshot(run_id=2, created_at=TARGET_TS, cases_by_check=ok_cases, repo="a/c"),
    )
    assert REPO_MISMATCH in res_mismatch.reasons

    # Timestamp missing / invalid / naive / not older (equal & newer)
    for bad_ts, expected_reason in [
        (None, CREATED_AT_MISSING),
        ("not-a-date", CREATED_AT_INVALID),
        ("2026-12-17T09:00:00", CREATED_AT_INVALID),  # naive refused
        (TARGET_TS, BASE_NOT_OLDER_THAN_TARGET),  # equal refused
        ("2026-12-17T12:00:00Z", BASE_NOT_OLDER_THAN_TARGET),  # newer refused
    ]:
        res = compare_runs(
            _snapshot(run_id=1, created_at=bad_ts, cases_by_check=ok_cases),
            _snapshot(run_id=2, created_at=TARGET_TS, cases_by_check=ok_cases),
        )
        assert res.comparison_verdict is ComparisonVerdict.INCOMPARABLE
        assert expected_reason in res.reasons


# ------------------------------------------------------------------ C7, C8 check comparability
def test_c7_optional_check_unusable_in_pass_base_suppresses_added_and_sets_partial() -> None:
    """C7 (DEC-051): PASS base + optional N/A -> base_check_unusable, INCOMPARABLE_PARTIAL."""
    base = _snapshot(
        run_id=10,
        created_at=BASE_TS,
        cases_by_check={"pytest-unit": {"u::t1": TestStatus.PASSED}},
        check_specs=(
            ("pytest-unit", True, CheckStatus.PASS, None),
            ("optional-e2e", False, CheckStatus.NA, "job_skipped"),
        ),
        verdict=Verdict.PASS,
    )
    target = _snapshot(
        run_id=11,
        created_at=TARGET_TS,
        cases_by_check={
            "pytest-unit": {"u::t1": TestStatus.PASSED},
            "optional-e2e": {f"e2e::t{i}": TestStatus.PASSED for i in range(5)},
        },
        check_specs=(
            ("pytest-unit", True, CheckStatus.PASS, None),
            ("optional-e2e", False, CheckStatus.PASS, None),
        ),
        verdict=Verdict.PASS,
    )
    res = compare_runs(base, target)
    assert res.comparison_verdict is ComparisonVerdict.INCOMPARABLE_PARTIAL
    assert res.counts[CaseChangeKind.ADDED] == 0  # noise suppressed
    opt = {c.check_id: c for c in res.checks}["optional-e2e"]
    assert opt.status is CheckComparisonStatus.BASE_CHECK_UNUSABLE
    assert opt.note == BASE_CHECK_UNUSABLE
    assert opt.changes == ()
    assert res.gate.gate_verdict is Verdict.PASS
    assert res.gate.warning == INCOMPARABLE_WARNING


def test_c7_regression_wins_over_incomparable_partial_priority() -> None:
    """DEC-051 priority: REGRESSION > INCOMPARABLE_PARTIAL (optional N/A never masks regression)."""
    base = _snapshot(
        run_id=10,
        created_at=BASE_TS,
        cases_by_check={"pytest-unit": {"u::t1": TestStatus.PASSED, "u::t2": TestStatus.PASSED}},
        check_specs=(
            ("pytest-unit", True, CheckStatus.PASS, None),
            ("optional-e2e", False, CheckStatus.NA, "job_skipped"),
        ),
        verdict=Verdict.PASS,
    )
    target = _snapshot(
        run_id=11,
        created_at=TARGET_TS,
        cases_by_check={
            "pytest-unit": {"u::t1": TestStatus.PASSED},  # u::t2 disappeared!
            "optional-e2e": {"e2e::t0": TestStatus.PASSED},
        },
        check_specs=(
            ("pytest-unit", True, CheckStatus.PASS, None),
            ("optional-e2e", False, CheckStatus.PASS, None),
        ),
        verdict=Verdict.PASS,
    )
    res = compare_runs(base, target)
    assert res.comparison_verdict is ComparisonVerdict.REGRESSION
    assert res.gate.gate_verdict is Verdict.BLOCKED
    assert f"check:optional-e2e:{BASE_CHECK_UNUSABLE}" in res.reasons
    assert "compare:pytest-unit:DISAPPEARED:1" in res.gate.reasons


def test_c8_target_not_run_does_not_expand_disappeared_cases() -> None:
    """C8: target required check NOT_RUN -> single check_not_run_in_target line, 0 DISAPPEARED."""
    base = _snapshot(
        run_id=10,
        created_at=BASE_TS,
        cases_by_check={
            "pytest-postgres": {f"pg::t{i}": TestStatus.PASSED for i in range(141)},
        },
        check_specs=(("pytest-postgres", True, CheckStatus.PASS, None),),
        verdict=Verdict.PASS,
    )
    target = _snapshot(
        run_id=11,
        created_at=TARGET_TS,
        cases_by_check={},
        check_specs=(("pytest-postgres", True, CheckStatus.NOT_RUN, "evidence_missing"),),
        verdict=Verdict.BLOCKED,
    )
    res = compare_runs(base, target)
    assert res.counts[CaseChangeKind.DISAPPEARED] == 0
    chk = res.checks[0]
    assert chk.status is CheckComparisonStatus.CHECK_NOT_RUN_IN_TARGET
    assert chk.note == CHECK_NOT_RUN_IN_TARGET
    assert chk.changes == ()
    assert chk.base_case_count == 141
    assert res.gate.gate_verdict is Verdict.BLOCKED


def test_c8_target_not_run_status_alone_blocks_case_expansion() -> None:
    """REV-041 N-3: a NOT_RUN/N/A target check is not case-compared even if cases are supplied."""
    base_cases = {f"pg::t{i}": TestStatus.PASSED for i in range(3)}
    base = _snapshot(
        run_id=10,
        created_at=BASE_TS,
        cases_by_check={"pytest-postgres": base_cases, "optional": dict(base_cases)},
        check_specs=(
            ("optional", False, CheckStatus.PASS, None),
            ("pytest-postgres", True, CheckStatus.PASS, None),
        ),
        verdict=Verdict.PASS,
    )
    target = _snapshot(
        run_id=11,
        created_at=TARGET_TS,
        # inconsistent input: cases present although Judge marked the checks NOT_RUN / N/A
        cases_by_check={"pytest-postgres": {"pg::t0": TestStatus.PASSED}, "optional": {}},
        check_specs=(
            ("optional", False, CheckStatus.NA, "job_skipped"),
            ("pytest-postgres", True, CheckStatus.NOT_RUN, "required_module_not_run"),
        ),
        verdict=Verdict.BLOCKED,
    )
    res = compare_runs(base, target)
    assert [c.status for c in res.checks] == [
        CheckComparisonStatus.CHECK_NOT_RUN_IN_TARGET,
        CheckComparisonStatus.CHECK_NOT_RUN_IN_TARGET,
    ]
    assert all(c.changes == () for c in res.checks)
    assert res.counts[CaseChangeKind.DISAPPEARED] == 0


# ------------------------------------------------------------------ SAME, CHANGED, gate matrix
def test_same_and_changed_for_added_and_optional_check() -> None:
    base = _snapshot(
        run_id=10,
        created_at=BASE_TS,
        cases_by_check={
            "req": {"r::1": TestStatus.PASSED},
            "opt": {"o::1": TestStatus.PASSED},
        },
        check_specs=(
            ("req", True, CheckStatus.PASS, None),
            ("opt", False, CheckStatus.PASS, None),
        ),
    )
    # Identical -> SAME
    same = compare_runs(
        base,
        _snapshot(
            run_id=11,
            created_at=TARGET_TS,
            cases_by_check={
                "req": {"r::1": TestStatus.PASSED},
                "opt": {"o::1": TestStatus.PASSED},
            },
            check_specs=(
                ("req", True, CheckStatus.PASS, None),
                ("opt", False, CheckStatus.PASS, None),
            ),
        ),
    )
    assert same.comparison_verdict is ComparisonVerdict.SAME
    assert same.gate.gate_verdict is Verdict.PASS
    assert same.gate.warning is None

    # ADDED only -> CHANGED, gate PASS
    added = compare_runs(
        base,
        _snapshot(
            run_id=12,
            created_at=TARGET_TS,
            cases_by_check={
                "req": {"r::1": TestStatus.PASSED, "r::2": TestStatus.PASSED},
                "opt": {"o::1": TestStatus.PASSED},
            },
            check_specs=(
                ("req", True, CheckStatus.PASS, None),
                ("opt", False, CheckStatus.PASS, None),
            ),
        ),
    )
    assert added.comparison_verdict is ComparisonVerdict.CHANGED
    assert added.counts[CaseChangeKind.ADDED] == 1
    assert added.gate.gate_verdict is Verdict.PASS

    # Optional check disappearance -> CHANGED (not REGRESSION), gate PASS
    opt_drop = compare_runs(
        base,
        _snapshot(
            run_id=13,
            created_at=TARGET_TS,
            cases_by_check={
                "req": {"r::1": TestStatus.PASSED},
                "opt": {},
            },
            check_specs=(
                ("req", True, CheckStatus.PASS, None),
                ("opt", False, CheckStatus.PASS, None),
            ),
        ),
    )
    assert opt_drop.comparison_verdict is ComparisonVerdict.CHANGED
    assert opt_drop.counts[CaseChangeKind.DISAPPEARED] == 1
    assert opt_drop.gate.gate_verdict is Verdict.PASS


@pytest.mark.parametrize(
    ("judge_v", "comp_v", "expected_gate", "has_warning"),
    [
        (Verdict.FAIL, ComparisonVerdict.REGRESSION, Verdict.FAIL, False),
        (Verdict.FAIL, ComparisonVerdict.INCOMPARABLE, Verdict.FAIL, False),
        (Verdict.FAIL, ComparisonVerdict.SAME, Verdict.FAIL, False),
        (Verdict.BLOCKED, ComparisonVerdict.REGRESSION, Verdict.BLOCKED, False),
        (Verdict.BLOCKED, ComparisonVerdict.INCOMPARABLE, Verdict.BLOCKED, False),
        (Verdict.PASS, ComparisonVerdict.REGRESSION, Verdict.BLOCKED, False),
        (Verdict.UNSTABLE, ComparisonVerdict.REGRESSION, Verdict.BLOCKED, False),
        (Verdict.PASS, ComparisonVerdict.INCOMPARABLE, Verdict.PASS, True),
        (Verdict.PASS, ComparisonVerdict.INCOMPARABLE_PARTIAL, Verdict.PASS, True),
        (Verdict.UNSTABLE, ComparisonVerdict.INCOMPARABLE, Verdict.UNSTABLE, True),
        (Verdict.UNSTABLE, ComparisonVerdict.INCOMPARABLE_PARTIAL, Verdict.UNSTABLE, True),
        (Verdict.PASS, ComparisonVerdict.CHANGED, Verdict.PASS, False),
        (Verdict.PASS, ComparisonVerdict.SAME, Verdict.PASS, False),
        (Verdict.UNSTABLE, ComparisonVerdict.SAME, Verdict.UNSTABLE, False),
    ],
)
def test_compute_gate_full_matrix(
    judge_v: Verdict,
    comp_v: ComparisonVerdict,
    expected_gate: Verdict,
    has_warning: bool,
) -> None:
    reasons = ("compare:c:DISAPPEARED:1",) if comp_v is ComparisonVerdict.REGRESSION else ()
    gate = compute_gate(judge_v, comp_v, reasons)
    assert gate.judge_verdict is judge_v
    assert gate.comparison_verdict is comp_v
    assert gate.gate_verdict is expected_gate
    assert (gate.warning is not None) is has_warning


def test_deterministic_sorting_and_json_roundtrip() -> None:
    base = _snapshot(
        run_id=1,
        created_at=BASE_TS,
        cases_by_check={
            "z-check": {"k2": TestStatus.PASSED, "k1": TestStatus.PASSED},
            "a-check": {"b": TestStatus.PASSED, "a": TestStatus.PASSED},
        },
        check_specs=(
            ("z-check", True, CheckStatus.PASS, None),
            ("a-check", True, CheckStatus.PASS, None),
        ),
    )
    target = _snapshot(
        run_id=2,
        created_at=TARGET_TS,
        cases_by_check={
            "z-check": {"k3": TestStatus.PASSED},
            "a-check": {"b": TestStatus.SKIPPED},
        },
        check_specs=(
            ("z-check", True, CheckStatus.PASS, None),
            ("a-check", True, CheckStatus.PASS, None),
        ),
    )
    res1 = compare_runs(base, target)
    res2 = compare_runs(base, target)
    assert [c.check_id for c in res1.checks] == ["a-check", "z-check"]
    z_keys = [(c.kind, c.test_key) for c in res1.checks[1].changes]
    assert z_keys == [
        (CaseChangeKind.ADDED, "k3"),
        (CaseChangeKind.DISAPPEARED, "k1"),
        (CaseChangeKind.DISAPPEARED, "k2"),
    ]
    assert res1.model_dump_json() == res2.model_dump_json()


# ------------------------------------------------------------------ judge.used_check_cases
def test_used_check_cases_reuses_latest_artifact_and_worst_by_key() -> None:
    policy = Policy(
        version="p1",
        workflow="CI",
        checks=(
            CheckPolicy(
                id="unit",
                job="Backend",
                tool=Tool.PYTEST,
                artifact="junit-backend",
                file="unit.xml",
                required=True,
            ),
            CheckPolicy(
                id="missing",
                job="Frontend",
                tool=Tool.VITEST,
                artifact="junit-frontend",
                file="vitest.xml",
                required=True,
            ),
        ),
    )
    xml_attempt1 = (
        b'<?xml version="1.0"?><testsuite tests="1" failures="1">'
        b'<testcase classname="t" name="only_in_1"><failure>boom</failure></testcase>'
        b"</testsuite>"
    )
    # Attempt 2 repeats key "dup" as PASSED then ERROR -> worst_by_key keeps ERROR
    xml_attempt2 = (
        b'<?xml version="1.0"?><testsuite tests="3" failures="0" errors="1">'
        b'<testcase classname="t" name="dup"/>'
        b'<testcase classname="t" name="dup"><error>err</error></testcase>'
        b'<testcase classname="t" name="ok"/>'
        b"</testsuite>"
    )
    store = {
        ("junit-backend-1", "unit.xml"): xml_attempt1,
        ("junit-backend-2", "unit.xml"): xml_attempt2,
    }
    evidence = RunEvidence(
        run_id=42,
        source="github",
        run_conclusion="failure",
        latest_attempt=2,
        jobs={"Backend": JobFact(name="Backend", attempt=2, conclusion="failure")},
        artifact_status={"junit-backend-1": "OK", "junit-backend-2": "OK"},
        artifacts_expired=False,
        read_file=lambda art, fn: store.get((art, fn)),
    )
    cases = used_check_cases(policy, evidence)
    assert list(cases) == ["unit"]
    assert cases["unit"] == {"t::dup": TestStatus.ERROR, "t::ok": TestStatus.PASSED}

    # REV-041 N-1: worst status wins regardless of order (ERROR before PASSED, FAILED before
    # SKIPPED), so a "last one wins" rule cannot pass this test.
    store[("junit-backend-2", "unit.xml")] = (
        b'<?xml version="1.0"?><testsuite tests="4" failures="1" errors="1">'
        b'<testcase classname="t" name="dup"><error>err</error></testcase>'
        b'<testcase classname="t" name="dup"/>'
        b'<testcase classname="t" name="dup2"><failure>f</failure></testcase>'
        b'<testcase classname="t" name="dup2"><skipped/></testcase>'
        b"</testsuite>"
    )
    cases = used_check_cases(policy, evidence)
    assert cases["unit"] == {"t::dup": TestStatus.ERROR, "t::dup2": TestStatus.FAILED}


def test_used_check_cases_omits_expired_artifact_even_if_file_present() -> None:
    """REV-041 N-2: an artifact listed EXPIRED is omitted (Judge: NOT_RUN evidence_expired)."""
    from qa_agent.rules.judge import judge

    policy = Policy(
        version="p-exp",
        workflow="CI",
        checks=(
            CheckPolicy(
                id="unit",
                job="Backend",
                tool=Tool.PYTEST,
                artifact="junit-backend",
                file="unit.xml",
                required=True,
            ),
        ),
    )
    xml = (
        b'<?xml version="1.0"?><testsuite tests="1"><testcase classname="t" name="ok"/></testsuite>'
    )
    evidence = RunEvidence(
        run_id=43,
        source="github",
        run_conclusion="success",
        latest_attempt=1,
        jobs={"Backend": JobFact(name="Backend", attempt=1, conclusion="success")},
        artifact_status={"junit-backend-1": "EXPIRED"},
        artifacts_expired=True,
        read_file=lambda art, fn: xml if (art, fn) == ("junit-backend-1", "unit.xml") else None,
    )
    assert judge(policy, evidence).checks[0].status is CheckStatus.NOT_RUN
    assert used_check_cases(policy, evidence) == {}


def test_used_check_cases_matches_judge_artifact_and_omits_not_run_fail_closed() -> None:
    """B-4: same artifact selection as judge(), and every NOT_RUN/rejected check is omitted."""
    from qa_agent.rules.judge import judge

    policy = Policy(
        version="p-b4",
        workflow="CI",
        checks=(
            CheckPolicy(
                id="picked-attempt",
                job="Backend",
                tool=Tool.PYTEST,
                artifact="junit-backend",
                file="unit.xml",
                required=True,
            ),
            CheckPolicy(
                id="zero-cases",
                job="Backend",
                tool=Tool.PYTEST,
                artifact="junit-zero",
                file="zero.xml",
                required=False,
            ),
            CheckPolicy(
                id="all-skipped",
                job="Backend",
                tool=Tool.PYTEST,
                artifact="junit-skip",
                file="skip.xml",
                required=False,
            ),
            CheckPolicy(
                id="missing-req-mod",
                job="Backend",
                tool=Tool.PYTEST,
                artifact="junit-mod",
                file="mod.xml",
                required=False,
                required_modules=("tests/test_must_run.py",),
            ),
            CheckPolicy(
                id="bad-xml",
                job="Backend",
                tool=Tool.PYTEST,
                artifact="junit-bad",
                file="bad.xml",
                required=False,
            ),
            CheckPolicy(
                id="expired-art",
                job="Backend",
                tool=Tool.PYTEST,
                artifact="junit-exp",
                file="exp.xml",
                required=False,
            ),
        ),
    )
    store = {
        # job.attempt == 2: -1 is earlier, -2 is selected, -02 is non-canonical, -3 is above job
        ("junit-backend-1", "unit.xml"): (
            b'<?xml version="1.0"?><testsuite tests="1">'
            b'<testcase classname="t" name="from_attempt_1"/></testsuite>'
        ),
        ("junit-backend-2", "unit.xml"): (
            b'<?xml version="1.0"?><testsuite tests="1">'
            b'<testcase classname="t" name="from_attempt_2"/></testsuite>'
        ),
        ("junit-backend-02", "unit.xml"): (
            b'<?xml version="1.0"?><testsuite tests="1">'
            b'<testcase classname="t" name="non_canonical"/></testsuite>'
        ),
        ("junit-backend-3", "unit.xml"): (
            b'<?xml version="1.0"?><testsuite tests="1">'
            b'<testcase classname="t" name="above_job_attempt"/></testsuite>'
        ),
        ("junit-zero-1", "zero.xml"): b'<?xml version="1.0"?><testsuite tests="0"/>',
        ("junit-skip-1", "skip.xml"): (
            b'<?xml version="1.0"?><testsuite tests="1" skipped="1">'
            b'<testcase classname="t" name="s"><skipped/></testcase></testsuite>'
        ),
        ("junit-mod-1", "mod.xml"): (
            b'<?xml version="1.0"?><testsuite tests="1">'
            b'<testcase classname="tests.test_other" name="ok"/></testsuite>'
        ),
        ("junit-bad-1", "bad.xml"): b"<testsuite><broken",
    }
    evidence = RunEvidence(
        run_id=77,
        source="github",
        run_conclusion="success",
        latest_attempt=2,
        jobs={"Backend": JobFact(name="Backend", attempt=2, conclusion="success")},
        artifact_status={
            "junit-backend-1": "OK",
            "junit-backend-2": "OK",
            "junit-backend-02": "OK",
            "junit-backend-3": "OK",
            "junit-zero-1": "OK",
            "junit-skip-1": "OK",
            "junit-mod-1": "OK",
            "junit-bad-1": "OK",
            "junit-exp-1": "EXPIRED",
        },
        artifacts_expired=False,
        read_file=lambda art, fn: store.get((art, fn)),
    )
    judged = judge(policy, evidence)
    cases = used_check_cases(policy, evidence)

    assert judged.verdict.verdict is Verdict.PASS
    by_id = {c.check_id: c for c in judged.checks}
    assert by_id["picked-attempt"].status is CheckStatus.PASS
    for omitted in ("zero-cases", "all-skipped", "missing-req-mod", "bad-xml", "expired-art"):
        assert by_id[omitted].status is CheckStatus.NOT_RUN
        assert omitted not in cases
    assert cases == {"picked-attempt": {"t::from_attempt_2": TestStatus.PASSED}}

    # End-to-end with compare_runs: omitted optional NOT_RUN checks become base_check_unusable
    target_cases = {
        "picked-attempt": {"t::from_attempt_2": TestStatus.PASSED},
        "zero-cases": {"z::t1": TestStatus.PASSED},
    }
    base_snap = RunSnapshot(
        ref=RunRef(
            run_id=77,
            repo=REPO,
            created_at=BASE_TS,
            policy_version="p-b4",
            verdict=judged.verdict.verdict,
        ),
        judged=judged,
        cases_by_check=cases,
    )
    target_snap = _snapshot(
        run_id=78,
        created_at=TARGET_TS,
        policy_version="p-b4",
        cases_by_check=target_cases,
        check_specs=(
            ("picked-attempt", True, CheckStatus.PASS, None),
            ("zero-cases", False, CheckStatus.PASS, None),
            ("all-skipped", False, CheckStatus.NOT_RUN, "no_tests_executed"),
            ("missing-req-mod", False, CheckStatus.NOT_RUN, "required_module_not_run"),
            ("bad-xml", False, CheckStatus.NOT_RUN, "evidence_unreadable"),
            ("expired-art", False, CheckStatus.NOT_RUN, "evidence_expired"),
        ),
        verdict=Verdict.PASS,
    )
    comp = compare_runs(base_snap, target_snap)
    assert comp.comparison_verdict is ComparisonVerdict.INCOMPARABLE_PARTIAL
    assert comp.counts[CaseChangeKind.ADDED] == 0
    zero_cmp = {c.check_id: c for c in comp.checks}["zero-cases"]
    assert zero_cmp.status is CheckComparisonStatus.BASE_CHECK_UNUSABLE
