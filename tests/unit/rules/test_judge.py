"""Judge rules on synthetic evidence (T-104, AC-003, AC-008..AC-012)."""

import ast
from pathlib import Path

import pytest
from judge_builders import (
    GOOD_JOBS,
    POSTGRES_OK,
    VITEST_OK,
    evidence,
    good_files,
    junit,
)

import qa_agent.rules as rules_pkg
from qa_agent.domain.models import CheckStatus, Verdict
from qa_agent.rules.judge import JobFact, judge
from qa_agent.rules.policy import CheckPolicy, Policy, load_policy

POLICY = load_policy(Path(__file__).resolve().parents[3] / "config" / "policy.academy.toml")
ALL_IDS = ["pytest-unit", "pytest-postgres", "vitest", "playwright"]


def statuses(result) -> dict[str, CheckStatus]:
    return {c.check_id: c.status for c in result.checks}


def reasons(result) -> dict[str, str | None]:
    return {c.check_id: c.reason for c in result.checks}


def run_jobs(**overrides: str | None) -> dict[str, JobFact]:
    merged = {**GOOD_JOBS, **overrides}
    return {n: JobFact(name=n, attempt=1, conclusion=c) for n, c in merged.items()}


# ----------------------------------------------------------------------------- baseline
def test_all_green_is_pass_with_counts_and_no_reasons() -> None:
    result = judge(POLICY, evidence())
    assert result.verdict.verdict is Verdict.PASS
    assert result.verdict.reasons == []
    assert set(statuses(result).values()) == {CheckStatus.PASS}
    unit = result.checks[0]
    assert unit.counts is not None and (unit.counts.total, unit.counts.skipped) == (2, 1)
    assert result.verdict.policy_version == "academy-2"
    assert result.verdict.rule_version == "judge-2"


def test_judging_is_deterministic() -> None:
    assert judge(POLICY, evidence()) == judge(POLICY, evidence())


# ----------------------------------------------------------------------- AC-008 jobs
JOB_CHECKS = {
    "Backend": ["pytest-unit", "pytest-postgres"],
    "Frontend": ["vitest"],
    "E2E": ["playwright"],
}


@pytest.mark.parametrize("job", sorted(JOB_CHECKS))
@pytest.mark.parametrize(
    ("conclusion", "code"),
    [("cancelled", "job_cancelled"), ("skipped", "job_skipped"), (None, "job_not_completed")],
)
def test_ac008_cancelled_skipped_or_unfinished_required_job_is_not_run(
    job: str, conclusion: str | None, code: str
) -> None:
    result = judge(POLICY, evidence(job_map=run_jobs(**{job: conclusion})))
    assert result.verdict.verdict is Verdict.BLOCKED
    for check_id in ALL_IDS:
        if check_id in JOB_CHECKS[job]:
            assert statuses(result)[check_id] is CheckStatus.NOT_RUN
            assert reasons(result)[check_id] == code
        else:
            assert statuses(result)[check_id] is CheckStatus.PASS


@pytest.mark.parametrize("job", sorted(JOB_CHECKS))
def test_ac008_missing_required_job_is_not_run_and_blocks(job: str) -> None:
    job_map = {n: j for n, j in run_jobs().items() if n != job}
    result = judge(POLICY, evidence(job_map=job_map))
    assert result.verdict.verdict is Verdict.BLOCKED
    for check_id in JOB_CHECKS[job]:
        assert statuses(result)[check_id] is CheckStatus.NOT_RUN
        assert reasons(result)[check_id] == "job_missing"
        assert f"check:{check_id}:job_missing" in result.verdict.reasons


# --------------------------------------------------------------------- AC-009 modules
def test_ac009_required_module_with_only_skipped_cases_is_not_run() -> None:
    files = good_files()
    files[("junit-backend-1", "pytest-postgres.xml")] = junit(
        [
            ("tests.test_auth_rbac_integration", "test_a", "skip"),
            ("tests.test_postgres_integration", "test_b", "pass"),
            ("tests.test_other", "test_c", "pass"),
        ]
    )
    result = judge(POLICY, evidence(files))
    assert statuses(result)["pytest-postgres"] is CheckStatus.NOT_RUN
    assert reasons(result)["pytest-postgres"] == "required_module_not_run"
    assert result.checks[1].counts is not None and result.checks[1].counts.skipped == 1
    assert result.verdict.verdict is Verdict.BLOCKED
    assert (
        "check:pytest-postgres:required_module_not_run:tests/test_auth_rbac_integration.py"
        in result.verdict.reasons
    )
    assert not any("test_postgres_integration.py" in r for r in result.verdict.reasons)


def test_ac009_absent_module_is_not_run_and_lookalike_module_does_not_count() -> None:
    files = good_files()
    files[("junit-backend-1", "pytest-postgres.xml")] = junit(
        [
            ("tests.test_auth_rbac_integration", "test_a", "pass"),
            ("tests.test_postgres_integration_extra", "test_b", "pass"),
        ]
    )
    result = judge(POLICY, evidence(files))
    assert statuses(result)["pytest-postgres"] is CheckStatus.NOT_RUN
    assert result.verdict.reasons == [
        "check:pytest-postgres:required_module_not_run:tests/test_postgres_integration.py"
    ]


def test_ac009_module_with_nested_test_class_counts_as_executed() -> None:
    files = good_files()
    files[("junit-backend-1", "pytest-postgres.xml")] = junit(
        [
            ("tests.test_auth_rbac_integration.TestRbac", "test_a", "pass"),
            ("tests.test_postgres_integration", "test_b", "pass"),
        ]
    )
    assert judge(POLICY, evidence(files)).verdict.verdict is Verdict.PASS


# ------------------------------------------------------------------ AC-010 zero tests
@pytest.mark.parametrize(
    ("artifact", "file", "check_id"),
    [
        ("junit-backend-1", "pytest-unit.xml", "pytest-unit"),
        ("junit-backend-1", "pytest-postgres.xml", "pytest-postgres"),
        ("junit-frontend-1", "vitest.xml", "vitest"),
        ("junit-e2e-1", "playwright.xml", "playwright"),
    ],
)
@pytest.mark.parametrize("cases", [[], [("a.py", "t1", "skip"), ("a.py", "t2", "skip")]])
def test_ac010_zero_executed_tests_is_never_pass(artifact, file, check_id, cases) -> None:
    files = good_files()
    files[(artifact, file)] = junit(cases)
    result = judge(POLICY, evidence(files))
    assert statuses(result)[check_id] is CheckStatus.NOT_RUN
    assert reasons(result)[check_id] == "no_tests_executed"
    assert result.verdict.verdict is Verdict.BLOCKED


# ------------------------------------------------------------------- AC-011 failures
@pytest.mark.parametrize("kind", ["fail", "error"])
def test_ac011_failed_or_error_case_fails_check_and_run(kind: str) -> None:
    files = good_files()
    files[("junit-frontend-1", "vitest.xml")] = junit(VITEST_OK + [("src/b.test.tsx", "x", kind)])
    result = judge(POLICY, evidence(files, job_map=run_jobs(Frontend="failure")))
    assert statuses(result)["vitest"] is CheckStatus.FAIL
    assert reasons(result)["vitest"] == "failed_cases"
    counts = result.checks[2].counts
    assert counts is not None and (counts.failed + counts.errors, counts.passed) == (1, 1)
    assert result.verdict.verdict is Verdict.FAIL
    assert result.verdict.reasons == ["check:vitest:failed_cases"]  # the red job is explained


def test_ac011_fail_wins_but_other_blocking_reasons_are_kept() -> None:
    files = good_files()
    files[("junit-frontend-1", "vitest.xml")] = junit(VITEST_OK + [("src/b.test.tsx", "x", "fail")])
    job_map = {n: j for n, j in run_jobs(Frontend="failure").items() if n != "E2E"}
    result = judge(POLICY, evidence(files, job_map=job_map))
    assert result.verdict.verdict is Verdict.FAIL
    assert statuses(result)["playwright"] is CheckStatus.NOT_RUN
    assert result.verdict.reasons == ["check:vitest:failed_cases", "check:playwright:job_missing"]


def test_ac011_failure_and_missing_module_in_one_check_keeps_both_findings() -> None:
    files = good_files()
    files[("junit-backend-1", "pytest-postgres.xml")] = junit(
        [("tests.test_auth_rbac_integration", "test_a", "fail")]
    )
    result = judge(POLICY, evidence(files, job_map=run_jobs(Backend="failure")))
    assert statuses(result)["pytest-postgres"] is CheckStatus.FAIL
    assert result.verdict.verdict is Verdict.FAIL
    assert result.verdict.reasons == [
        "check:pytest-postgres:failed_cases",
        "check:pytest-postgres:required_module_not_run:tests/test_postgres_integration.py",
    ]


# ---------------------------------------------------------------------------- AC-012
def optional_policy() -> Policy:
    base = POLICY.checks[2]
    optional = CheckPolicy(
        **{
            **base.__dict__,
            "id": "vitest-opt",
            "job": "Lint",
            "artifact": "junit-lint",
            "required": False,
        }
    )
    return Policy(version="t", workflow="CI", checks=(*POLICY.checks, optional))


@pytest.mark.parametrize("conclusion", ["skipped", "cancelled"])
def test_ac012_optional_check_is_na_with_reason_when_its_job_did_not_run(conclusion: str) -> None:
    job_map = run_jobs() | {"Lint": JobFact(name="Lint", attempt=1, conclusion=conclusion)}
    result = judge(optional_policy(), evidence(job_map=job_map))
    optional = result.checks[-1]
    assert optional.status is CheckStatus.NA and optional.reason == f"job_{conclusion}"
    assert optional.required is False
    assert result.verdict.verdict is Verdict.PASS


def test_ac012_optional_check_with_absent_job_is_na_and_does_not_block() -> None:
    result = judge(optional_policy(), evidence())
    assert result.checks[-1].status is CheckStatus.NA
    assert result.checks[-1].reason == "job_missing"
    assert result.verdict.verdict is Verdict.PASS


def test_ac012_optional_evidence_gap_is_not_run_but_does_not_block() -> None:
    job_map = run_jobs() | {"Lint": JobFact(name="Lint", attempt=1, conclusion="success")}
    result = judge(optional_policy(), evidence(job_map=job_map))
    assert result.checks[-1].status is CheckStatus.NOT_RUN
    assert result.checks[-1].reason == "evidence_missing"
    assert result.verdict.verdict is Verdict.PASS


def test_ac012_optional_failure_still_fails_the_run() -> None:
    """Only the optional check fails; every required check is green."""
    files = good_files()
    files[("junit-lint-1", "vitest.xml")] = junit([("a", "t", "fail")])
    job_map = run_jobs() | {"Lint": JobFact(name="Lint", attempt=1, conclusion="failure")}
    result = judge(optional_policy(), evidence(files, job_map=job_map, run_conclusion="failure"))
    assert [c.status for c in result.checks[:-1]] == [CheckStatus.PASS] * 4
    assert result.checks[-1].status is CheckStatus.FAIL and not result.checks[-1].required
    assert result.verdict.verdict is Verdict.FAIL
    assert result.verdict.reasons == ["check:vitest-opt:failed_cases"]


@pytest.mark.parametrize(
    "job_map",
    [{}, run_jobs(Backend="skipped"), run_jobs(Backend="cancelled")],
)
def test_ac012_a_required_check_is_never_na(job_map) -> None:
    result = judge(POLICY, evidence(job_map=job_map))
    assert all(c.status is not CheckStatus.NA for c in result.checks)
    assert CheckStatus.NOT_RUN in {c.status for c in result.checks}
    assert result.verdict.verdict is Verdict.BLOCKED


# ---------------------------------------------------------------------- AC-003 expiry
def test_ac003_expired_artifacts_make_required_checks_not_run_and_block() -> None:
    result = judge(POLICY, evidence({}, artifacts_expired=True))
    assert set(statuses(result).values()) == {CheckStatus.NOT_RUN}
    assert set(reasons(result).values()) == {"evidence_expired"}
    assert result.verdict.verdict is Verdict.BLOCKED
    assert result.verdict.verdict is not Verdict.PASS
    assert "run:artifact_absence_cause_unknown" not in result.verdict.reasons  # github source


def test_ac003_backup_expiry_flags_that_the_cause_is_unknown() -> None:
    result = judge(POLICY, evidence({}, artifacts_expired=True, source="backup"))
    assert set(reasons(result).values()) == {"evidence_expired"}
    assert result.verdict.verdict is Verdict.BLOCKED
    assert result.verdict.reasons[-1] == "run:artifact_absence_cause_unknown"


def test_ac003_missing_jobs_do_not_hide_the_expiry() -> None:
    result = judge(POLICY, evidence({}, job_map={}, artifacts_expired=True, source="backup"))
    assert set(reasons(result).values()) == {"evidence_expired"}
    assert "check:vitest:job_missing" in result.verdict.reasons
    assert result.verdict.verdict is Verdict.BLOCKED


def test_ac003_one_expired_artifact_only_affects_its_checks() -> None:
    files = good_files()
    del files[("junit-frontend-1", "vitest.xml")]
    result = judge(POLICY, evidence(files, expired_names=("junit-frontend-1",)))
    assert reasons(result)["vitest"] == "evidence_expired"
    assert statuses(result)["pytest-unit"] is CheckStatus.PASS
    assert result.verdict.verdict is Verdict.BLOCKED


def partial_expiry(*, drop: tuple[str, str], expired: str, jobs_override=None):
    """GitHub run where one artifact expired (flag True) and another was never uploaded."""
    files = good_files()
    del files[("junit-frontend-1", "vitest.xml")]
    files.pop(drop, None)
    return judge(
        POLICY,
        evidence(
            files,
            job_map=jobs_override,
            artifacts_expired=True,
            expired_names=(expired,),
        ),
    )


def test_partial_expiry_with_a_missing_job_keeps_job_missing() -> None:
    job_map = {n: j for n, j in run_jobs().items() if n != "E2E"}
    result = partial_expiry(
        drop=("junit-e2e-1", "playwright.xml"), expired="junit-frontend-1", jobs_override=job_map
    )
    assert reasons(result)["vitest"] == "evidence_expired"
    assert reasons(result)["playwright"] == "job_missing"
    assert "check:playwright:evidence_expired" not in result.verdict.reasons
    assert result.verdict.verdict is Verdict.BLOCKED


def test_partial_expiry_does_not_relabel_a_never_uploaded_artifact() -> None:
    result = partial_expiry(drop=("junit-e2e-1", "playwright.xml"), expired="junit-frontend-1")
    assert reasons(result)["vitest"] == "evidence_expired"
    assert reasons(result)["playwright"] == "evidence_missing"
    assert statuses(result)["pytest-unit"] is CheckStatus.PASS
    assert result.verdict.verdict is Verdict.BLOCKED


def test_all_listed_artifacts_expired_still_reads_as_expired() -> None:
    result = judge(
        POLICY,
        evidence({}, artifacts_expired=True, expired_names=("junit-backend-1", "junit-frontend-1")),
    )
    assert set(reasons(result).values()) == {"evidence_expired"}


# ------------------------------------------------------------------- evidence gaps
def test_missing_file_inside_a_listed_artifact_is_evidence_missing() -> None:
    files = good_files()
    del files[("junit-backend-1", "pytest-postgres.xml")]
    files[("junit-backend-1", "extra.txt")] = b"x"
    result = judge(POLICY, evidence(files))
    assert reasons(result)["pytest-postgres"] == "evidence_missing"
    assert statuses(result)["pytest-unit"] is CheckStatus.PASS
    assert result.verdict.verdict is Verdict.BLOCKED


def test_no_artifact_and_not_expired_is_evidence_missing() -> None:
    result = judge(POLICY, evidence({}))
    assert set(reasons(result).values()) == {"evidence_missing"}
    assert result.verdict.verdict is Verdict.BLOCKED


def test_rejected_xml_is_not_run_evidence_unreadable_and_blocks() -> None:
    files = good_files()
    files[("junit-e2e-1", "playwright.xml")] = (
        b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]>'
        b"<testsuites><testsuite tests='1'><testcase name='&e;'/></testsuite></testsuites>"
    )
    result = judge(POLICY, evidence(files))
    assert statuses(result)["playwright"] is CheckStatus.NOT_RUN
    assert reasons(result)["playwright"] == "evidence_unreadable"
    assert result.verdict.verdict is Verdict.BLOCKED
    assert "passwd" not in repr(result)


def test_truncated_totals_are_unreadable_not_pass() -> None:
    files = good_files()
    files[("junit-e2e-1", "playwright.xml")] = (
        b'<testsuites><testsuite tests="9"><testcase name="a" classname="b"/>'
        b"</testsuite></testsuites>"
    )
    result = judge(POLICY, evidence(files))
    assert reasons(result)["playwright"] == "evidence_unreadable"


# ---------------------------------------------------------------- attempt resolution
def test_final_attempt_artifact_wins_over_an_earlier_failed_one() -> None:
    files = good_files()
    files[("junit-frontend-1", "vitest.xml")] = junit([("a", "t", "fail")])
    files[("junit-frontend-2", "vitest.xml")] = junit(VITEST_OK)
    job_map = run_jobs() | {"Frontend": JobFact(name="Frontend", attempt=2, conclusion="success")}
    result = judge(POLICY, evidence(files, job_map=job_map, latest_attempt=2))
    assert statuses(result)["vitest"] is CheckStatus.PASS
    # The two artifacts hold different cases, so no case failed and then passed (no flaky
    # candidate, see test_attempt_history.py). The earlier failure is still unexplained, so a
    # green retry is UNSTABLE, not PASS (DEC-004).
    assert result.flaky == ()
    assert result.verdict.verdict is Verdict.UNSTABLE
    assert result.verdict.reasons == ["check:vitest:earlier_attempt_failure:a::t"]


def test_evidence_from_an_earlier_attempt_is_recorded_in_the_run_reasons() -> None:
    job_map = run_jobs() | {"Backend": JobFact(name="Backend", attempt=2, conclusion="success")}
    result = judge(POLICY, evidence(job_map=job_map, latest_attempt=2))
    assert result.verdict.verdict is Verdict.PASS
    assert result.verdict.reasons == [
        "check:pytest-unit:evidence_from_attempt:1",
        "check:pytest-postgres:evidence_from_attempt:1",
    ]


def test_evidence_from_the_jobs_own_attempt_leaves_no_note() -> None:
    files = good_files()
    files[("junit-frontend-2", "vitest.xml")] = files.pop(("junit-frontend-1", "vitest.xml"))
    job_map = run_jobs() | {"Frontend": JobFact(name="Frontend", attempt=2, conclusion="success")}
    result = judge(POLICY, evidence(files, job_map=job_map, latest_attempt=2))
    # Used the job's own attempt: no evidence_from_attempt note. Attempt 1 left no artifact at
    # all, so the retry cannot be compared and the run is UNSTABLE, not PASS (DEC-004).
    assert result.verdict.reasons == ["check:vitest:attempt_history_unavailable:1"]
    assert result.verdict.verdict is Verdict.UNSTABLE


def test_earlier_attempt_note_does_not_change_a_failure() -> None:
    files = good_files()
    files[("junit-backend-1", "pytest-unit.xml")] = junit([("tests.t", "x", "fail")])
    job_map = run_jobs() | {"Backend": JobFact(name="Backend", attempt=2, conclusion="failure")}
    result = judge(POLICY, evidence(files, job_map=job_map, run_conclusion="failure"))
    assert result.verdict.verdict is Verdict.FAIL
    assert result.verdict.reasons == [
        "check:pytest-unit:failed_cases",
        "check:pytest-unit:evidence_from_attempt:1",
        "check:pytest-postgres:evidence_from_attempt:1",
    ]


def test_rerun_of_failed_jobs_keeps_the_other_jobs_first_attempt_artifacts() -> None:
    files = good_files()  # backend/e2e artifacts are -1, frontend is -2
    files[("junit-frontend-2", "vitest.xml")] = files.pop(("junit-frontend-1", "vitest.xml"))
    job_map = {n: JobFact(name=n, attempt=2, conclusion="success") for n in GOOD_JOBS}
    result = judge(POLICY, evidence(files, job_map=job_map, latest_attempt=2))
    # Backend and E2E use their -1 artifacts (nothing earlier to compare). Frontend ran again
    # without leaving an attempt-1 artifact: that history is unknown, so the run is UNSTABLE.
    assert result.verdict.verdict is Verdict.UNSTABLE
    assert result.verdict.reasons == [
        "check:pytest-unit:evidence_from_attempt:1",
        "check:pytest-postgres:evidence_from_attempt:1",
        "check:vitest:attempt_history_unavailable:1",
        "check:playwright:evidence_from_attempt:1",
    ]


def test_rerun_of_failed_jobs_with_a_green_attempt_one_artifact_stays_pass() -> None:
    files = good_files()
    files[("junit-frontend-2", "vitest.xml")] = files[("junit-frontend-1", "vitest.xml")]
    job_map = {n: JobFact(name=n, attempt=2, conclusion="success") for n in GOOD_JOBS}
    result = judge(POLICY, evidence(files, job_map=job_map, latest_attempt=2))
    assert result.verdict.verdict is Verdict.PASS


def test_artifact_from_a_later_attempt_than_the_job_is_ignored() -> None:
    files = good_files()
    files[("junit-frontend-2", "vitest.xml")] = files.pop(("junit-frontend-1", "vitest.xml"))
    result = judge(POLICY, evidence(files))  # job attempt 1
    assert reasons(result)["vitest"] == "evidence_missing"


def test_artifact_name_must_match_exactly() -> None:
    files = good_files()
    files[("junit-frontend-1x", "vitest.xml")] = files.pop(("junit-frontend-1", "vitest.xml"))
    files[("junit-frontend-extra-1", "vitest.xml")] = junit(VITEST_OK)
    assert reasons(judge(POLICY, evidence(files)))["vitest"] == "evidence_missing"


# ------------------------------------------------------ red CI that no case explains
def test_job_failed_but_all_tests_green_is_blocked_not_pass() -> None:
    result = judge(POLICY, evidence(job_map=run_jobs(Backend="failure"), run_conclusion="failure"))
    assert set(statuses(result).values()) == {CheckStatus.PASS}
    assert result.verdict.verdict is Verdict.BLOCKED
    assert result.verdict.reasons == ["job:Backend:job_failed_unexplained:failure"]


def test_job_failed_with_failing_case_is_explained() -> None:
    files = good_files()
    files[("junit-backend-1", "pytest-postgres.xml")] = junit(
        POSTGRES_OK + [("tests.t", "x", "fail")]
    )
    result = judge(
        POLICY, evidence(files, job_map=run_jobs(Backend="failure"), run_conclusion="failure")
    )
    assert result.verdict.verdict is Verdict.FAIL
    assert result.verdict.reasons == ["check:pytest-postgres:failed_cases"]


@pytest.mark.parametrize("conclusion", ["timed_out", "neutral", "action_required"])
def test_job_with_an_unusual_conclusion_blocks_even_if_the_run_says_success(
    conclusion: str,
) -> None:
    result = judge(POLICY, evidence(job_map=run_jobs(Backend=conclusion), run_conclusion="success"))
    assert result.verdict.verdict is Verdict.BLOCKED
    assert result.verdict.reasons == [f"job:Backend:job_failed_unexplained:{conclusion}"]


@pytest.mark.parametrize("conclusion", ["failure", "cancelled", None, "timed_out"])
def test_run_conclusion_not_success_with_green_checks_is_blocked(conclusion: str | None) -> None:
    result = judge(POLICY, evidence(run_conclusion=conclusion))
    assert result.verdict.verdict is Verdict.BLOCKED
    assert result.verdict.reasons == [f"run:run_conclusion_unexplained:{conclusion}"]


# ------------------------------------------------------------------ separation (AC-024)
def test_rules_package_does_not_import_llm_or_guardrail_code() -> None:
    forbidden = ("qa_agent.llm", "qa_agent.guardrails")
    root = Path(rules_pkg.__file__).parent
    for path in root.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            modules = []
            if isinstance(node, ast.Import):
                modules = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module]
            assert not [m for m in modules if m.startswith(forbidden)], path.name


def test_judge_signature_takes_only_policy_and_evidence() -> None:
    import inspect

    assert list(inspect.signature(judge).parameters) == ["policy", "evidence"]
