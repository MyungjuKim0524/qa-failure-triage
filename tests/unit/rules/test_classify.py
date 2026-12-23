"""Classifier: clusters, environment signatures, flaky rule, LLM targets (T-105, AC-013..015).

Synthetic evidence only (CI-safe). The archive checks are in ``test_classify_golden.py``.
"""

import inspect
from pathlib import Path
from xml.sax.saxutils import quoteattr

import pytest
from judge_builders import GOOD_JOBS, evidence, good_files

from qa_agent.domain.models import Category
from qa_agent.evidence.step_logs import parse_combined_log
from qa_agent.rules import classify as classify_module
from qa_agent.rules.classify import (
    ENV_CONNECTION_REFUSED,
    ENV_DB_HEALTH_CHECK,
    ENV_SERVER_NOT_READY,
    RULE_FLAKY,
    RULE_STEP_BEFORE_TESTS,
    ClusterKind,
    DecidedBy,
    classify,
    environment_signature,
)
from qa_agent.rules.judge import JobFact, StepFact, judge
from qa_agent.rules.policy import load_policy, parse_policy

POLICY = load_policy(Path(__file__).resolve().parents[3] / "config" / "policy.academy.toml")
Case = tuple[str, str, str, str]  # classname, name, status, failure message


def xml(cases: list[Case]) -> bytes:
    body = []
    for classname, name, status, message in cases:
        tag = {"fail": "failure", "error": "error"}.get(status)
        child = f"<{tag} message={quoteattr(message)}>trace</{tag}>" if tag else ""
        body.append(
            f"<testcase classname={quoteattr(classname)} name={quoteattr(name)}>{child}</testcase>"
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f'<testsuites><testsuite name="s" tests="{len(cases)}">'
        + "".join(body)
        + "</testsuite></testsuites>"
    ).encode()


def steps(*items: tuple[int, str, str]) -> tuple[StepFact, ...]:
    return tuple(StepFact(n, name, c) for n, name, c in items)


BACKEND_OK = (
    (1, "Set up job", "success"),
    (2, "Initialize containers", "success"),
    (3, "Checkout repository", "success"),
    (4, "Set up Python 3.12", "success"),
    (5, "Install backend dependencies (pinned by ci-constraints.txt)", "success"),
    (6, "Backend lint (Ruff)", "success"),
    (7, "Backend unit tests (no DB)", "success"),
    (8, "Run Alembic migrations on empty isolated PostgreSQL 17.6", "success"),
    (9, "Backend PostgreSQL 17.6 integration tests", "success"),
)


def backend_steps(**conclusions: str) -> tuple[StepFact, ...]:
    """Backend steps with some conclusions replaced; keys are step numbers as ``s7``."""
    return tuple(StepFact(n, name, conclusions.get(f"s{n}", c)) for n, name, c in BACKEND_OK)


def jobs_with(backend: tuple[StepFact, ...] | None = None, **others: str):
    jobs = {n: JobFact(name=n, attempt=1, conclusion=c) for n, c in GOOD_JOBS.items()}
    for name, conclusion in others.items():
        jobs[name] = JobFact(name=name, attempt=1, conclusion=conclusion)
    if backend is not None:
        job = jobs["Backend"]
        jobs["Backend"] = JobFact(job.name, job.attempt, job.conclusion, backend)
    return jobs


def run_classify(files, jobs, *, step_logs=None, policy=POLICY, **kw):
    ev = evidence(files, job_map=jobs, **kw)
    judged = judge(policy, ev)
    return judged, classify(policy, ev, judged, step_logs=step_logs)


def failing_unit(*cases: Case) -> dict:
    files = good_files()
    files[("junit-backend-1", "pytest-unit.xml")] = xml(list(cases))
    return files


FAIL = "fail"


# --------------------------------------------------------------- environment signatures: text
@pytest.mark.parametrize(
    ("message", "rule"),
    [
        ("FastAPI (8000) or Vite (5173) did not become ready within 30s", ENV_SERVER_NOT_READY),
        ("Server DID NOT BECOME READY", ENV_SERVER_NOT_READY),
        (
            'connection to server at "127.0.0.1", port 55432 failed: Connection refused',
            ENV_CONNECTION_REFUSED,
        ),
        ("connect ECONNREFUSED 127.0.0.1:5173", ENV_CONNECTION_REFUSED),
        ("the connection was refused by the server", ENV_CONNECTION_REFUSED),
        ("Failed to initialize, postgres service is unhealthy", ENV_DB_HEALTH_CHECK),
        ("database health check failed after 5 retries", ENV_DB_HEALTH_CHECK),
        ("DB healthcheck timed out", ENV_DB_HEALTH_CHECK),
    ],
)
def test_ac014_environment_text_in_a_failed_test_is_environment(message: str, rule: str) -> None:
    assert environment_signature(message) == rule
    judged, result = run_classify(
        failing_unit(("tests.t", "test_x", FAIL, message)),
        jobs_with(Backend="failure"),
        run_conclusion="failure",
    )
    (cluster,) = result.clusters
    assert cluster.category is Category.ENVIRONMENT
    assert cluster.decided_by is DecidedBy.RULE
    assert cluster.rule == rule
    assert result.llm_targets == ()


@pytest.mark.parametrize(
    "message",
    [
        "AssertionError: expected 3 to be 4",
        "postgres service is healthy.",
        "Unable to find element with text 'Alice'",
        "connect timed out",
        "TypeError: Cannot read properties of undefined",
        "",
    ],
)
def test_ac014_ordinary_failures_are_not_environment(message: str) -> None:
    assert environment_signature(message) is None
    _, result = run_classify(
        failing_unit(("tests.t", "test_x", FAIL, message)),
        jobs_with(Backend="failure"),
        run_conclusion="failure",
    )
    (cluster,) = result.clusters
    assert cluster.category is None
    assert cluster.decided_by is DecidedBy.NONE
    assert result.llm_targets == (cluster,)


def test_environment_text_in_the_stack_and_not_in_the_message_is_found() -> None:
    body = "OperationalError\n  File x.py\npsycopg.OperationalError: Connection refused\n"
    data = (
        '<testsuites><testsuite name="s" tests="1"><testcase classname="tests.t" name="test_x">'
        f'<failure message="OperationalError">{body}</failure></testcase></testsuite></testsuites>'
    ).encode()
    files = good_files()
    files[("junit-backend-1", "pytest-unit.xml")] = data
    _, result = run_classify(files, jobs_with(Backend="failure"), run_conclusion="failure")
    (cluster,) = result.clusters
    assert cluster.rule == ENV_CONNECTION_REFUSED
    assert cluster.category is Category.ENVIRONMENT


def test_a_signature_far_down_the_stack_is_not_searched() -> None:
    body = "\n".join(["frame"] * 60 + ["Connection refused"])
    data = (
        '<testsuites><testsuite name="s" tests="1"><testcase classname="tests.t" name="test_x">'
        f'<failure message="OperationalError">{body}</failure></testcase></testsuite></testsuites>'
    ).encode()
    files = good_files()
    files[("junit-backend-1", "pytest-unit.xml")] = data
    _, result = run_classify(files, jobs_with(Backend="failure"), run_conclusion="failure")
    assert result.clusters[0].category is None


# ------------------------------------------------------- environment signatures: step position
def test_ac014_a_setup_step_that_failed_before_the_tests_is_environment() -> None:
    backend = backend_steps(s5="failure", s6="skipped", s7="skipped", s8="skipped", s9="skipped")
    files = good_files()
    del files[("junit-backend-1", "pytest-unit.xml")]
    del files[("junit-backend-1", "pytest-postgres.xml")]
    judged, result = run_classify(
        files, jobs_with(backend, Backend="failure"), run_conclusion="failure"
    )
    (cluster,) = result.clusters
    assert cluster.kind is ClusterKind.STEP
    assert cluster.category is Category.ENVIRONMENT
    assert cluster.rule == RULE_STEP_BEFORE_TESTS
    assert "Install backend dependencies" in cluster.test_key
    assert result.llm_targets == ()


def test_ac014_failed_initialize_containers_is_environment() -> None:
    backend = backend_steps(s2="failure", s3="skipped", s7="skipped", s9="skipped")
    files = good_files()
    del files[("junit-backend-1", "pytest-unit.xml")]
    del files[("junit-backend-1", "pytest-postgres.xml")]
    _, result = run_classify(files, jobs_with(backend, Backend="failure"), run_conclusion="failure")
    assert [c.category for c in result.clusters] == [Category.ENVIRONMENT]


def test_ac014_migration_step_between_the_two_test_steps_is_environment() -> None:
    """Step 8 comes after the unit tests but before the integration tests."""
    backend = backend_steps(s8="failure", s9="skipped")
    files = good_files()
    del files[("junit-backend-1", "pytest-postgres.xml")]
    _, result = run_classify(files, jobs_with(backend, Backend="failure"), run_conclusion="failure")
    (cluster,) = result.clusters
    assert cluster.category is Category.ENVIRONMENT
    assert cluster.rule == RULE_STEP_BEFORE_TESTS


def test_a_failed_lint_step_before_the_tests_is_not_environment() -> None:
    """Counter-case: position alone would say environment; the policy says it is a code finding."""
    backend = backend_steps(s6="failure", s7="skipped", s8="skipped", s9="skipped")
    files = good_files()
    del files[("junit-backend-1", "pytest-unit.xml")]
    del files[("junit-backend-1", "pytest-postgres.xml")]
    _, result = run_classify(files, jobs_with(backend, Backend="failure"), run_conclusion="failure")
    (cluster,) = result.clusters
    assert cluster.category is None
    assert result.llm_targets == (cluster,)


def test_a_failed_step_after_the_tests_is_not_environment() -> None:
    """Only a step before the test step can mean "the tests never started"."""
    backend = (*backend_steps(), StepFact(10, "Upload backend test reports", "failure"))
    _, result = run_classify(
        good_files(), jobs_with(backend, Backend="failure"), run_conclusion="failure"
    )
    (cluster,) = result.clusters
    assert cluster.kind is ClusterKind.STEP
    assert cluster.category is None
    assert result.llm_targets == (cluster,)


def test_a_failed_test_step_without_cases_is_not_environment_by_position() -> None:
    backend = backend_steps(s7="failure", s8="skipped", s9="skipped")
    files = good_files()
    del files[("junit-backend-1", "pytest-unit.xml")]
    del files[("junit-backend-1", "pytest-postgres.xml")]
    _, result = run_classify(files, jobs_with(backend, Backend="failure"), run_conclusion="failure")
    (cluster,) = result.clusters
    assert cluster.kind is ClusterKind.STEP
    assert cluster.category is None


def test_the_unit_test_step_is_not_environment_for_the_later_integration_check() -> None:
    """Step 7 precedes the integration tests, but it is a test step itself."""
    backend = backend_steps(s7="failure", s8="skipped", s9="skipped")
    files = good_files()
    del files[("junit-backend-1", "pytest-postgres.xml")]
    del files[("junit-backend-1", "pytest-unit.xml")]
    _, result = run_classify(files, jobs_with(backend, Backend="failure"), run_conclusion="failure")
    assert all(c.rule != RULE_STEP_BEFORE_TESTS for c in result.clusters)


def test_a_failed_test_step_with_failed_cases_gets_no_extra_step_cluster() -> None:
    backend = backend_steps(s7="failure", s8="skipped", s9="skipped")
    _, result = run_classify(
        failing_unit(("tests.t", "test_x", FAIL, "AssertionError: bad")),
        jobs_with(backend, Backend="failure"),
        run_conclusion="failure",
    )
    assert [c.kind for c in result.clusters] == [ClusterKind.TEST]


def test_without_a_declared_test_step_the_position_rule_is_not_applied() -> None:
    policy = parse_policy(
        """
[policy]
version = "t"
workflow = "CI"
[[check]]
id = "pytest-unit"
job = "Backend"
tool = "pytest"
artifact = "junit-backend"
file = "pytest-unit.xml"
required = true
"""
    )
    backend = backend_steps(s5="failure", s7="skipped")
    files = {k: v for k, v in good_files().items() if k[1] != "pytest-unit.xml"}
    _, result = run_classify(
        files, jobs_with(backend, Backend="failure"), policy=policy, run_conclusion="failure"
    )
    (cluster,) = result.clusters
    assert cluster.category is None


def test_a_failed_lint_step_stays_a_cluster_when_another_job_has_failed_cases() -> None:
    """Failed cases of Backend explain Backend's test step only, not the Frontend lint step."""
    frontend = (
        StepFact(1, "Set up job", "success"),
        StepFact(2, "Frontend lint (oxlint)", "failure"),
        StepFact(3, "Frontend unit tests (Vitest)", "skipped"),
    )
    jobs = jobs_with(Backend="failure", Frontend="failure")
    jobs["Frontend"] = JobFact("Frontend", 1, "failure", frontend)
    files = failing_unit(("tests.t", "test_x", FAIL, "AssertionError: bad"))
    del files[("junit-frontend-1", "vitest.xml")]
    judged, result = run_classify(files, jobs, run_conclusion="failure")
    assert {c.kind for c in result.clusters} == {ClusterKind.TEST, ClusterKind.STEP}
    (step,) = [c for c in result.llm_targets if c.kind is ClusterKind.STEP]
    assert step.test_key == "step::Frontend::Frontend lint (oxlint)"
    assert step.category is None
    assert len(result.llm_targets) == 2  # the failed Backend case is unclassified too


def test_a_cancelled_or_skipped_step_is_not_a_failure_cluster() -> None:
    backend = backend_steps(s5="cancelled", s6="skipped")
    _, result = run_classify(good_files(), jobs_with(backend), run_conclusion="success")
    assert result.clusters == ()


# ------------------------------------------------------ environment signatures: step output
def test_ac014_server_not_ready_in_the_failed_step_output_is_environment() -> None:
    logs = {
        ("E2E", "Run Playwright E2E against FastAPI + Vite"): [
            "##[error]FastAPI (8000) or Vite (5173) did not become ready within 30s"
        ]
    }
    e2e = JobFact(
        "E2E",
        1,
        "failure",
        steps(
            (7, "Install frontend dependencies", "success"),
            (9, "Run Playwright E2E against FastAPI + Vite", "failure"),
        ),
    )
    files = {k: v for k, v in good_files().items() if k[1] != "playwright.xml"}
    jobs = jobs_with() | {"E2E": e2e}
    _, result = run_classify(files, jobs, step_logs=logs, run_conclusion="failure")
    (cluster,) = result.clusters
    assert cluster.category is Category.ENVIRONMENT
    assert cluster.rule == ENV_SERVER_NOT_READY
    assert result.llm_targets == ()


def test_the_echoed_script_of_a_healthy_step_is_not_a_signature() -> None:
    """The workflow's own ``echo "::error::... did not become ready ..."`` is in every E2E log."""
    log = "\n".join(
        [
            "E2E\tRun Playwright\t2026-12-17T10:06:54.1Z ##[group]Run python -m uvicorn app &",
            "E2E\tRun Playwright\t2026-12-17T10:06:54.2Z \x1b[36;1m"
            '  echo "::error::FastAPI did not become ready within 30s"\x1b[0m',
            "E2E\tRun Playwright\t2026-12-17T10:06:54.3Z shell: /usr/bin/bash -e {0}",
            "E2E\tRun Playwright\t2026-12-17T10:06:54.4Z ##[endgroup]",
            "E2E\tRun Playwright\t2026-12-17T10:06:55.0Z 1 failed: expected visible",
        ]
    )
    logs = parse_combined_log(log)
    assert environment_signature("\n".join(logs[("E2E", "Run Playwright")])) is None
    e2e = JobFact("E2E", 1, "failure", steps((9, "Run Playwright", "failure")))
    files = {k: v for k, v in good_files().items() if k[1] != "playwright.xml"}
    _, result = run_classify(
        files, jobs_with() | {"E2E": e2e}, step_logs=logs, run_conclusion="failure"
    )
    (cluster,) = result.clusters
    assert cluster.category is None  # unclassified: the LLM decides, not a false rule


def test_step_output_of_a_step_that_did_not_fail_is_ignored() -> None:
    logs = {("Backend", "Initialize containers"): ["postgres is unhealthy"]}
    _, result = run_classify(good_files(), jobs_with(backend_steps()), step_logs=logs)
    assert result.clusters == ()


# ------------------------------------------------------------------------------ clustering
def test_same_test_and_same_cause_with_changing_numbers_is_one_cluster() -> None:
    _, result = run_classify(
        failing_unit(
            ("tests.t", "test_x", FAIL, "expected 3 at 2026-12-17T10:11:12Z in /a/b/c.py:10"),
            ("tests.t", "test_x", FAIL, "expected 9 at 2026-12-20T01:02:03Z in /x/y/c.py:77"),
        ),
        jobs_with(Backend="failure"),
        run_conclusion="failure",
    )
    (cluster,) = result.clusters
    assert cluster.occurrences == 2


def test_same_test_with_different_causes_stays_two_clusters() -> None:
    _, result = run_classify(
        failing_unit(
            ("tests.t", "test_x", FAIL, "AssertionError: expected 3 to be 4"),
            ("tests.t", "test_x", FAIL, "KeyError: 'name'"),
        ),
        jobs_with(Backend="failure"),
        run_conclusion="failure",
    )
    assert sorted(c.occurrences for c in result.clusters) == [1, 1]
    assert len({c.cluster_key for c in result.clusters}) == 2


def test_different_tests_with_the_same_message_stay_separate_clusters() -> None:
    _, result = run_classify(
        failing_unit(
            ("tests.t", "test_a", FAIL, "AssertionError: bad"),
            ("tests.t", "test_b", FAIL, "AssertionError: bad"),
        ),
        jobs_with(Backend="failure"),
        run_conclusion="failure",
    )
    assert len(result.clusters) == 2


def test_cluster_keys_and_order_are_deterministic() -> None:
    files = failing_unit(
        ("tests.t", "test_a", FAIL, "boom 1"), ("tests.t", "test_b", FAIL, "bang 2")
    )
    first = run_classify(files, jobs_with(Backend="failure"), run_conclusion="failure")[1]
    second = run_classify(files, jobs_with(Backend="failure"), run_conclusion="failure")[1]
    assert first == second
    assert [c.test_key for c in first.clusters] == ["tests.t::test_a", "tests.t::test_b"]


def test_cluster_message_hash_is_the_normalized_hash() -> None:
    from qa_agent.rules.normalize import message_hash

    _, result = run_classify(
        failing_unit(("tests.t", "test_x", FAIL, "boom 5")),
        jobs_with(Backend="failure"),
        run_conclusion="failure",
    )
    assert result.clusters[0].message_hash == message_hash("boom 5")
    assert result.clusters[0].message_hash == message_hash("boom 77")


def xml_with_bodies(cases: list[tuple[str, str]]) -> bytes:
    """Same test key and, after normalization, the same message; only the stack text differs."""
    body = "".join(
        f'<testcase classname="tests.t" name="test_x"><failure message={quoteattr(msg)}>'
        f"{stack}</failure></testcase>"
        for msg, stack in cases
    )
    return (
        f'<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="s" '
        f'tests="{len(cases)}">{body}</testsuite></testsuites>'
    ).encode()


@pytest.mark.parametrize("env_first", [True, False])
def test_a_cluster_is_environment_if_any_member_shows_a_signature(env_first: bool) -> None:
    """Retries of one test inside one file: one cluster; the signature may be in any member."""
    members = [("boom 1", "connect ECONNREFUSED 127.0.0.1:5173"), ("boom 2", "plain trace")]
    files = good_files()
    files[("junit-backend-1", "pytest-unit.xml")] = xml_with_bodies(
        members if env_first else members[::-1]
    )
    _, result = run_classify(files, jobs_with(Backend="failure"), run_conclusion="failure")
    (cluster,) = result.clusters
    assert cluster.occurrences == 2
    assert cluster.category is Category.ENVIRONMENT
    assert cluster.rule == ENV_CONNECTION_REFUSED
    assert result.llm_targets == ()


# ---------------------------------------------------------------------------- flaky (AC-013)
def test_ac013_a_flaky_candidate_becomes_a_rule_decided_flaky_cluster() -> None:
    files = good_files()
    files[("junit-frontend-1", "vitest.xml")] = xml(
        [("a.test.tsx", "renders", FAIL, "mock called 0 times")]
    )
    files[("junit-frontend-2", "vitest.xml")] = xml([("a.test.tsx", "renders", "pass", "")])
    jobs = jobs_with() | {"Frontend": JobFact("Frontend", 2, "success")}
    judged, result = run_classify(files, jobs, latest_attempt=2)
    assert judged.verdict.verdict.value == "UNSTABLE"
    (cluster,) = result.clusters
    assert cluster.category is Category.FLAKY
    assert cluster.decided_by is DecidedBy.RULE
    assert cluster.rule == RULE_FLAKY
    assert cluster.test_key == "a.test.tsx::renders"
    assert cluster.occurrences == 1
    assert result.llm_targets == ()


# ------------------------------------------------------------------------------ AC-015
def test_ac015_only_unclassified_clusters_are_llm_targets() -> None:
    files = failing_unit(
        ("tests.t", "test_env", FAIL, "connect ECONNREFUSED 127.0.0.1:5173"),
        ("tests.t", "test_a", FAIL, "AssertionError: bad value"),
        ("tests.t", "test_b", FAIL, "KeyError: 'name'"),
    )
    files[("junit-frontend-1", "vitest.xml")] = xml(
        [("a.test.tsx", "renders", FAIL, "mock called 0 times")]
    )
    files[("junit-frontend-2", "vitest.xml")] = xml([("a.test.tsx", "renders", "pass", "")])
    jobs = jobs_with(Backend="failure") | {"Frontend": JobFact("Frontend", 2, "success")}
    _, result = run_classify(files, jobs, latest_attempt=2, run_conclusion="failure")

    assert len(result.clusters) == 4
    assert {c.category for c in result.rule_decided} == {Category.ENVIRONMENT, Category.FLAKY}
    assert sorted(c.test_key for c in result.llm_targets) == ["tests.t::test_a", "tests.t::test_b"]
    assert len(result.llm_targets) + len(result.rule_decided) == len(result.clusters)

    calls: list[str] = []

    def fake_provider(cluster) -> None:
        calls.append(cluster.cluster_key)

    for cluster in result.llm_targets:  # the LLM stage receives exactly these
        fake_provider(cluster)
    assert len(calls) == 2  # = number of unclassified clusters


def test_ac015_nothing_unclassified_means_no_llm_call() -> None:
    _, result = run_classify(
        failing_unit(("tests.t", "test_env", FAIL, "Connection refused")),
        jobs_with(Backend="failure"),
        run_conclusion="failure",
    )
    assert result.llm_targets == ()


def test_ac015_a_green_run_has_no_clusters() -> None:
    _, result = run_classify(good_files(), jobs_with())
    assert result.clusters == ()
    assert result.llm_targets == ()


# ------------------------------------------------------------------------- AC-024 / DEC-001
def test_classification_never_changes_the_verdict_or_the_checks() -> None:
    files = failing_unit(("tests.t", "test_env", FAIL, "Connection refused"))
    ev = evidence(files, job_map=jobs_with(Backend="failure"), run_conclusion="failure")
    judged = judge(POLICY, ev)
    before = (judged.verdict, judged.checks)
    classify(POLICY, ev, judged)
    assert (judged.verdict, judged.checks) == before
    assert judged.verdict.verdict.value == "FAIL"  # an ENVIRONMENT cluster does not soften FAIL


def test_classify_takes_no_provider_or_llm_input() -> None:
    names = list(inspect.signature(classify).parameters)
    assert names == ["policy", "evidence", "judged", "step_logs"]
    source = inspect.getsource(classify_module)
    assert "qa_agent.llm" not in source
    assert "qa_agent.guardrails" not in source
