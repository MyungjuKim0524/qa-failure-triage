"""Attempt history: flaky candidates and the UNSTABLE verdict (T-105, AC-013).

A case that passes in the artifact a check used but failed in an artifact of an earlier attempt
is a flaky candidate, and an otherwise green run becomes UNSTABLE. FAIL and BLOCKED keep their
priority; the earlier failure is still recorded.
"""

from pathlib import Path

from judge_builders import (
    GOOD_JOBS,
    VITEST_OK,
    evidence,
    good_files,
    junit,
)

from qa_agent.domain.models import AttemptFact, CheckStatus, TestStatus, Tool, Verdict
from qa_agent.rules.judge import JobFact, judge
from qa_agent.rules.policy import load_policy

POLICY = load_policy(Path(__file__).resolve().parents[3] / "config" / "policy.academy.toml")
CASE = ("src/a.test.tsx", "renders", "pass")
BAD = ("src/a.test.tsx", "renders", "fail")
KEY = "src/a.test.tsx::renders"


def frontend_run(files_by_attempt: dict[int, list], *, job_attempt: int, **kw):
    """Files: ``junit-frontend-<n>`` per attempt; the other artifacts are the usual ``-1``."""
    files = good_files()
    del files[("junit-frontend-1", "vitest.xml")]
    for n, cases in files_by_attempt.items():
        files[(f"junit-frontend-{n}", "vitest.xml")] = junit(cases)
    jobs = {n: JobFact(name=n, attempt=1, conclusion=c) for n, c in GOOD_JOBS.items()}
    jobs["Frontend"] = JobFact(name="Frontend", attempt=job_attempt, conclusion="success")
    return evidence(files, job_map=jobs, latest_attempt=job_attempt, **kw)


def flaky_reasons(result) -> list[str]:
    return [r for r in result.verdict.reasons if ":flaky_candidate:" in r]


# ------------------------------------------------------------------------------ AC-013
def test_ac013_fail_then_pass_is_a_flaky_candidate_and_the_run_is_unstable() -> None:
    result = judge(POLICY, frontend_run({1: [BAD], 2: [CASE]}, job_attempt=2))
    assert result.verdict.verdict is Verdict.UNSTABLE
    assert flaky_reasons(result) == [f"check:vitest:flaky_candidate:{KEY}"]
    assert [c.status for c in result.checks if c.check_id == "vitest"] == [CheckStatus.PASS]


def test_ac013_the_candidate_carries_the_attempt_facts() -> None:
    result = judge(POLICY, frontend_run({1: [BAD], 2: [CASE]}, job_attempt=2))
    (candidate,) = result.flaky
    assert (candidate.check_id, candidate.test_key, candidate.tool) == ("vitest", KEY, Tool.VITEST)
    assert candidate.attempts == (
        AttemptFact(n=1, status=TestStatus.FAILED),
        AttemptFact(n=2, status=TestStatus.PASSED),
    )
    assert candidate.message_hash is not None
    assert len(candidate.message_hash) == 64


def test_ac013_an_earlier_error_counts_like_a_failure() -> None:
    err = ("src/a.test.tsx", "renders", "error")
    result = judge(POLICY, frontend_run({1: [err], 2: [CASE]}, job_attempt=2))
    assert result.verdict.verdict is Verdict.UNSTABLE
    assert result.flaky[0].attempts[0].status is TestStatus.ERROR


def test_ac013_three_attempts_record_every_attempt() -> None:
    result = judge(POLICY, frontend_run({1: [BAD], 2: [BAD], 3: [CASE]}, job_attempt=3))
    assert result.verdict.verdict is Verdict.UNSTABLE
    assert [(a.n, a.status) for a in result.flaky[0].attempts] == [
        (1, TestStatus.FAILED),
        (2, TestStatus.FAILED),
        (3, TestStatus.PASSED),
    ]


def test_ac013_the_unstable_verdict_is_deterministic() -> None:
    ev = frontend_run({1: [BAD], 2: [CASE]}, job_attempt=2)
    assert judge(POLICY, ev) == judge(POLICY, ev)


# ----------------------------------------------------------------- not flaky (counter-cases)
def test_a_test_failing_in_the_final_attempt_too_is_a_failure_not_flaky() -> None:
    result = judge(POLICY, frontend_run({1: [BAD], 2: [BAD]}, job_attempt=2))
    assert result.verdict.verdict is Verdict.FAIL
    assert result.flaky == ()


def test_pass_then_fail_is_a_failure_not_flaky() -> None:
    result = judge(POLICY, frontend_run({1: [CASE], 2: [BAD]}, job_attempt=2))
    assert result.verdict.verdict is Verdict.FAIL
    assert result.flaky == ()


def test_all_green_attempts_stay_pass() -> None:
    result = judge(POLICY, frontend_run({1: [CASE], 2: [CASE]}, job_attempt=2))
    assert result.verdict.verdict is Verdict.PASS
    assert result.flaky == ()


def test_a_test_missing_from_the_final_attempt_is_not_flaky() -> None:
    other = ("src/b.test.tsx", "other", "pass")
    result = judge(POLICY, frontend_run({1: [BAD, other], 2: [other]}, job_attempt=2))
    assert result.verdict.verdict is Verdict.PASS
    assert result.flaky == ()


def test_a_test_skipped_in_the_final_attempt_is_not_flaky() -> None:
    skip = ("src/a.test.tsx", "renders", "skip")
    other = ("src/b.test.tsx", "other", "pass")
    result = judge(POLICY, frontend_run({1: [BAD, other], 2: [skip, other]}, job_attempt=2))
    assert result.verdict.verdict is Verdict.PASS
    assert result.flaky == ()


def test_another_test_name_in_the_same_file_does_not_borrow_the_failure() -> None:
    result = judge(
        POLICY,
        frontend_run({1: [BAD], 2: [("src/a.test.tsx", "different name", "pass")]}, job_attempt=2),
    )
    assert result.verdict.verdict is Verdict.PASS


def test_an_artifact_of_a_later_attempt_than_the_job_is_not_history() -> None:
    # job attempt 1 uses -1; -2 (a later attempt) is ignored by the Judge (T-104), also here.
    result = judge(POLICY, frontend_run({1: [CASE], 2: [BAD]}, job_attempt=1))
    assert result.verdict.verdict is Verdict.PASS
    assert result.flaky == ()


def test_a_check_with_a_single_artifact_has_no_history() -> None:
    result = judge(POLICY, evidence())
    assert result.verdict.verdict is Verdict.PASS
    assert result.flaky == ()


# ------------------------------------------------------------------------- verdict priority
def flaky_frontend_files() -> dict:
    files = good_files()
    files[("junit-frontend-1", "vitest.xml")] = junit([BAD])
    files[("junit-frontend-2", "vitest.xml")] = junit([CASE])
    return files


def attempt2_frontend_jobs(**overrides: str) -> dict[str, JobFact]:
    jobs = {n: JobFact(name=n, attempt=1, conclusion=c) for n, c in GOOD_JOBS.items()}
    jobs["Frontend"] = JobFact(name="Frontend", attempt=2, conclusion="success")
    for name, conclusion in overrides.items():
        jobs[name] = JobFact(name=name, attempt=1, conclusion=conclusion)
    return jobs


def test_fail_wins_over_unstable_but_the_candidate_is_kept() -> None:
    files = flaky_frontend_files()
    files[("junit-e2e-1", "playwright.xml")] = junit([("a.spec.ts", "login", "fail")])
    ev = evidence(files, job_map=attempt2_frontend_jobs(E2E="failure"), run_conclusion="failure")
    result = judge(POLICY, ev)
    assert result.verdict.verdict is Verdict.FAIL
    assert flaky_reasons(result) == [f"check:vitest:flaky_candidate:{KEY}"]


def test_blocked_wins_over_unstable_but_the_candidate_is_kept() -> None:
    ev = evidence(
        flaky_frontend_files(),
        job_map=attempt2_frontend_jobs(E2E="cancelled"),
        run_conclusion="cancelled",
    )
    result = judge(POLICY, ev)
    assert result.verdict.verdict is Verdict.BLOCKED
    assert len(result.flaky) == 1


def test_unstable_does_not_change_any_check_status() -> None:
    base = judge(POLICY, frontend_run({1: [CASE], 2: [CASE]}, job_attempt=2))
    unstable = judge(POLICY, frontend_run({1: [BAD], 2: [CASE]}, job_attempt=2))
    assert [c.status for c in unstable.checks] == [c.status for c in base.checks]
    assert [c.counts for c in unstable.checks] == [c.counts for c in base.checks]


# ------------------------------------------------------ history that cannot be compared
def test_an_expired_earlier_artifact_is_noted_and_not_guessed() -> None:
    ev = frontend_run({1: [BAD], 2: [CASE]}, job_attempt=2, expired_names=("junit-frontend-1",))
    result = judge(POLICY, ev)
    assert result.verdict.verdict is Verdict.PASS
    assert "check:vitest:attempt_history_unavailable:1" in result.verdict.reasons
    assert result.flaky == ()


def test_an_unreadable_earlier_artifact_is_noted() -> None:
    files = good_files()
    del files[("junit-frontend-1", "vitest.xml")]
    files[("junit-frontend-1", "vitest.xml")] = b"<testsuites><testsuite tests='9'></testsuite>"
    files[("junit-frontend-2", "vitest.xml")] = junit(VITEST_OK)
    jobs = {n: JobFact(name=n, attempt=1, conclusion=c) for n, c in GOOD_JOBS.items()}
    jobs["Frontend"] = JobFact(name="Frontend", attempt=2, conclusion="success")
    result = judge(POLICY, evidence(files, job_map=jobs, latest_attempt=2))
    assert result.verdict.verdict is Verdict.PASS
    assert "check:vitest:attempt_history_unavailable:1" in result.verdict.reasons


def test_an_earlier_artifact_without_the_file_is_noted() -> None:
    ev = frontend_run({2: [CASE]}, job_attempt=2)
    files = good_files()
    del files[("junit-frontend-1", "vitest.xml")]
    files[("junit-frontend-2", "vitest.xml")] = junit(VITEST_OK)
    files[("junit-frontend-1", "other.xml")] = junit([BAD])  # artifact listed, file absent
    result = judge(POLICY, evidence(files, job_map=ev.jobs, latest_attempt=2))
    assert "check:vitest:attempt_history_unavailable:1" in result.verdict.reasons
    assert result.verdict.verdict is Verdict.PASS


# ------------------------------------------------------------------------------- privacy
def test_judge_result_repr_does_not_show_raw_failure_text() -> None:
    files = good_files()
    files[("junit-backend-1", "pytest-unit.xml")] = junit([("tests.t", "x", "fail")])
    result = judge(POLICY, evidence(files, run_conclusion="failure"))
    assert result.failed_cases  # the raw details are there for the Classifier ...
    assert "trace" not in repr(result)  # ... but not in the repr (logs, tracebacks)


# ------------------------------------------------ a test key that repeats inside one file
def test_a_key_repeated_in_the_earlier_file_counts_as_failed_if_any_copy_failed() -> None:
    """Retries inside one file: the worst copy decides, in either order."""
    for order in ([CASE, BAD], [BAD, CASE]):
        result = judge(POLICY, frontend_run({1: order, 2: [CASE]}, job_attempt=2))
        assert result.verdict.verdict is Verdict.UNSTABLE, order
        assert result.flaky[0].attempts[0].status is TestStatus.FAILED


def test_a_key_repeated_in_the_final_file_with_one_failed_copy_is_a_failure() -> None:
    result = judge(POLICY, frontend_run({1: [BAD], 2: [CASE, BAD]}, job_attempt=2))
    assert result.verdict.verdict is Verdict.FAIL
    assert result.flaky == ()
