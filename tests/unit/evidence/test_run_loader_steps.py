"""The run loader carries each job's steps to the Classifier (T-105)."""

from qa_agent.collect.collector import CollectionIndex, IndexAttempt, IndexJob, IndexStep
from qa_agent.evidence.run_loader import jobs_of
from qa_agent.rules.judge import StepFact


def _job(
    name: str, conclusion: str, steps: list[tuple[int, str, str]], job_id: int = 1
) -> IndexJob:
    return IndexJob(
        id=job_id,
        name=name,
        status="completed",
        conclusion=conclusion,
        started_at=None,
        completed_at=None,
        steps=[IndexStep(number=n, name=s, status="completed", conclusion=c) for n, s, c in steps],
    )


def _index(*attempts: IndexAttempt) -> CollectionIndex:
    return CollectionIndex(
        source="github",
        repo=None,
        run_id=1,
        attempts=list(attempts),
        log_attempts=[],
        artifacts=[],
        artifacts_expired=False,
    )


def _attempt(n: int, *jobs: IndexJob) -> IndexAttempt:
    return IndexAttempt(
        attempt=n,
        conclusion="success",
        head_sha="0" * 40,
        head_branch=None,
        event=None,
        created_at=None,
        run_started_at=None,
        jobs=list(jobs),
    )


def test_steps_are_kept_in_order_with_number_name_and_conclusion() -> None:
    steps = [(1, "Set up job", "success"), (2, "Install", "failure"), (3, "Test", "skipped")]
    facts = jobs_of(_index(_attempt(1, _job("Backend", "failure", steps))))
    assert facts["Backend"].steps == (
        StepFact(1, "Set up job", "success"),
        StepFact(2, "Install", "failure"),
        StepFact(3, "Test", "skipped"),
    )


def test_the_latest_attempt_listing_a_job_supplies_its_steps() -> None:
    first = _job("Frontend", "failure", [(1, "Vitest", "failure")])
    second = _job("Frontend", "success", [(1, "Vitest", "success")])
    facts = jobs_of(_index(_attempt(1, first), _attempt(2, second)))
    assert facts["Frontend"].attempt == 2
    assert facts["Frontend"].steps == (StepFact(1, "Vitest", "success"),)


def test_repeated_job_names_show_the_steps_of_the_job_that_decided_the_conclusion() -> None:
    good = _job("E2E", "success", [(1, "Run", "success")], job_id=1)
    bad = _job("E2E", "failure", [(1, "Run", "failure")], job_id=2)
    for order in ((good, bad), (bad, good)):
        facts = jobs_of(_index(_attempt(1, *order)))
        assert facts["E2E"].conclusion == "failure"
        assert facts["E2E"].steps == (StepFact(1, "Run", "failure"),)


def test_a_job_without_steps_has_an_empty_tuple() -> None:
    facts = jobs_of(_index(_attempt(1, _job("Backend", "success", []))))
    assert facts["Backend"].steps == ()
