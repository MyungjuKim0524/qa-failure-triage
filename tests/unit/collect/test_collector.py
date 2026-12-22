"""AC-001..003 (collection side) against a synthetic GitHub. No network."""

import json
from pathlib import Path

import pytest
from fake_github import FAKE_TOKEN, FakeArtifact, FakeGitHub, FakeRun, job, make_zip

from qa_agent.collect.collector import CollectError, Collector, read_index
from qa_agent.collect.github_client import GitHubClient
from qa_agent.collect.raw_store import RawStore, sha256_bytes, verify_manifest

XML_1 = b'<?xml version="1.0"?>\n<testsuites><testsuite name="a" tests="1"/></testsuites>\n'
XML_2 = b'<?xml version="1.0"?>\n<testsuites><testsuite name="b" tests="2"/></testsuites>\n'


def _rerun_fake() -> FakeGitHub:
    """Run 50027729111-like: 2 attempts, attempt-suffixed artifacts, CRLF/binary-safe bytes."""
    fake = FakeGitHub()
    fake.runs[50027729111] = FakeRun(
        50027729111,
        attempts=2,
        jobs={1: [job(11, "Frontend", "failure")], 2: [job(21, "Frontend")]},
        logs={
            1: {"Frontend/1_Set up job.txt": b"setup\n", "Frontend/2_Run tests.txt": b"FAIL\r\n"},
            2: {"Frontend/1_Set up job.txt": b"setup\n", "Frontend/2_Run tests.txt": b"ok\n"},
        },
        artifacts=[
            FakeArtifact(1, "junit-frontend-1", {"vitest.xml": XML_1}),
            FakeArtifact(2, "junit-frontend-2", {"vitest.xml": XML_2}),
        ],
    )
    return fake


def _collector(fake: FakeGitHub, root: Path) -> tuple[Collector, RawStore, GitHubClient]:
    client = GitHubClient(FAKE_TOKEN, transport=fake.client_transport(), sleep=lambda s: None)
    store = RawStore(root)
    return Collector(client, store), store, client


def _snapshot(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): sha256_bytes(p.read_bytes())
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_ac001_collects_all_attempts_and_both_artifacts(tmp_path: Path) -> None:
    fake = _rerun_fake()
    collector, store, _ = _collector(fake, tmp_path / "s")
    result = collector.collect_run("octo", "sut", 50027729111)

    assert result.attempts == [1, 2]
    assert [a.name for a in result.artifacts] == ["junit-frontend-1", "junit-frontend-2"]
    base = "runs/50027729111"
    assert store.read_bytes(f"{base}/artifacts/junit-frontend-1/vitest.xml") == XML_1
    assert store.read_bytes(f"{base}/artifacts/junit-frontend-2/vitest.xml") == XML_2
    assert store.read_bytes(f"{base}/logs/attempt-1/Frontend/2_Run tests.txt") == b"FAIL\r\n"
    index = read_index(store, 50027729111)
    assert [a.attempt for a in index.attempts] == [1, 2]
    assert index.attempts[0].conclusion == "failure" and index.attempts[1].conclusion == "success"
    assert index.log_attempts == [1, 2] and not index.artifacts_expired
    assert verify_manifest(store.root).ok


def test_ac002_recollect_creates_nothing_and_keeps_every_sha256(tmp_path: Path) -> None:
    fake = _rerun_fake()
    root = tmp_path / "s"
    collector, _, _ = _collector(fake, root)
    collector.collect_run("octo", "sut", 50027729111)
    before = _snapshot(root)

    # new store object + new zip bytes (timestamps differ) must change nothing
    collector2, _, _ = _collector(fake, root)
    second = collector2.collect_run("octo", "sut", 50027729111)

    assert second.write.created == [] and second.write.replaced == []
    assert len(second.write.unchanged) == len(before) - 1  # all but MANIFEST.sha256
    assert _snapshot(root) == before


def test_index_stores_only_allow_listed_fields(tmp_path: Path) -> None:
    fake = _rerun_fake()
    collector, store, _ = _collector(fake, tmp_path / "s")
    collector.collect_run("octo", "sut", 50027729111)
    raw = store.read_bytes("runs/50027729111/collection.json").decode()
    assert "display_title" not in raw and "synthetic title" not in raw
    assert "extra_field" not in raw and FAKE_TOKEN not in raw
    assert json.loads(raw)["schema_version"] == 1


def test_ac003_expired_artifacts_are_recorded_as_expired_and_not_downloaded(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.runs[7] = FakeRun(
        7,
        jobs={1: [job(1, "Backend")]},
        logs={1: {"Backend/1_x.txt": b"log\n"}},
        artifacts=[
            FakeArtifact(1, "junit-backend-1", {"pytest.xml": XML_1}, expired=True),
            FakeArtifact(2, "junit-e2e-1", {"playwright.xml": XML_2}),
        ],
    )
    collector, store, _ = _collector(fake, tmp_path / "s")
    result = collector.collect_run("octo", "sut", 7)

    statuses = {a.name: a.status for a in result.artifacts}
    assert statuses == {"junit-backend-1": "EXPIRED", "junit-e2e-1": "OK"}
    assert read_index(store, 7).artifacts_expired is True
    assert not store.list_prefix("runs/7/artifacts/junit-backend-1/")
    assert not any(r.url.path.endswith("/artifacts/1/zip") for r in fake.requests)


def test_artifact_that_expires_after_collection_keeps_its_stored_files(tmp_path: Path) -> None:
    fake = FakeGitHub()
    art = FakeArtifact(1, "junit-backend-1", {"pytest.xml": XML_1})
    fake.runs[7] = FakeRun(7, jobs={1: [job(1, "B")]}, logs={1: {"B/1.txt": b"l"}}, artifacts=[art])
    root = tmp_path / "s"
    collector, store, _ = _collector(fake, root)
    collector.collect_run("octo", "sut", 7)

    art.expired = True  # GitHub deletes it later
    again = _collector(fake, root)[0].collect_run("octo", "sut", 7)

    assert again.artifacts[0].status == "OK"
    assert store.read_bytes("runs/7/artifacts/junit-backend-1/pytest.xml") == XML_1
    assert read_index(RawStore(root), 7).artifacts_expired is False


def test_expired_logs_are_a_warning_not_a_failure(tmp_path: Path) -> None:
    fake = _rerun_fake()
    fake.runs[50027729111].logs_gone = {1}
    collector, store, _ = _collector(fake, tmp_path / "s")
    result = collector.collect_run("octo", "sut", 50027729111)
    assert any("attempt 1" in w for w in result.warnings)
    assert read_index(store, 50027729111).log_attempts == [2]


def test_incomplete_run_is_refused_and_nothing_is_stored(tmp_path: Path) -> None:
    fake = _rerun_fake()
    fake.runs[50027729111].status = "in_progress"
    collector, store, _ = _collector(fake, tmp_path / "s")
    with pytest.raises(CollectError, match="not completed"):
        collector.collect_run("octo", "sut", 50027729111)
    assert store.entries() == {}


def test_unsafe_artifact_zip_refuses_the_whole_run_without_partial_storage(tmp_path: Path) -> None:
    fake = _rerun_fake()
    fake.extra_zip[2] = make_zip({"../escape.xml": b"x"})
    root = tmp_path / "s"
    collector, store, _ = _collector(fake, root)
    with pytest.raises(CollectError, match="unsafe archive"):
        collector.collect_run("octo", "sut", 50027729111)
    assert store.entries() == {} and not (root / "runs").exists()
    assert not (tmp_path / "escape.xml").exists()


def test_unsafe_artifact_name_is_refused(tmp_path: Path) -> None:
    fake = FakeGitHub()
    fake.runs[7] = FakeRun(
        7, jobs={1: [job(1, "B")]}, logs={1: {"B/1.txt": b"l"}},
        artifacts=[FakeArtifact(1, "../evil", {"a.xml": XML_1})],
    )
    collector, store, _ = _collector(fake, tmp_path / "s")
    with pytest.raises(CollectError, match="unsafe artifact name"):
        collector.collect_run("octo", "sut", 7)
    assert store.entries() == {}


def test_github_failure_is_reported_as_collect_error_without_partial_storage(
    tmp_path: Path,
) -> None:
    fake = _rerun_fake()
    collector, store, _ = _collector(fake, tmp_path / "s")
    fake.fail_next = [500] * 4  # first request exhausts its 3 retries
    with pytest.raises(CollectError, match="GitHub error"):
        collector.collect_run("octo", "sut", 50027729111)
    assert store.entries() == {}


def test_artifact_names_differing_only_by_case_are_refused_and_nothing_is_written(
    tmp_path: Path,
) -> None:
    """FU-003: on Windows the second artifact would overwrite the first one's files."""
    fake = FakeGitHub()
    fake.runs[7] = FakeRun(
        7,
        jobs={1: [job(1, "Frontend")]},
        logs={1: {"Frontend/1.txt": b"a"}},
        artifacts=[
            FakeArtifact(1, "Junit-Frontend", {"vitest.xml": XML_1}),
            FakeArtifact(2, "junit-frontend", {"vitest.xml": XML_2}),
        ],
    )
    collector, store, _ = _collector(fake, tmp_path / "s")
    with pytest.raises(CollectError, match="duplicate artifact names"):
        collector.collect_run("octo", "sut", 7)
    assert store.entries() == {}
