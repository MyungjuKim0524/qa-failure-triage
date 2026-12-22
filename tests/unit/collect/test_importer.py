"""Backup import (synthetic archive, always) and the real ``evidence-archive`` (when present).

The real archive is read-only ground truth outside Git; tests only read it. They are skipped
with an explicit reason on machines (e.g. CI) that do not have it.
"""

import json
import os
from pathlib import Path

import pytest
from fake_github import FAKE_TOKEN, FakeArtifact, FakeGitHub, FakeRun, job

from qa_agent.collect.collector import Collector, read_index
from qa_agent.collect.github_client import GitHubClient
from qa_agent.collect.importer import BackupImportError, import_backup
from qa_agent.collect.raw_store import (
    MANIFEST_NAME,
    RawStore,
    parse_manifest,
    render_manifest,
    sha256_bytes,
    verify_manifest,
)

REAL_ARCHIVE = Path(os.environ.get("QA_EVIDENCE_ARCHIVE", r"D:\QA_agent\evidence-archive"))
XML = b'<?xml version="1.0"?>\n<testsuites><testsuite name="a" tests="1"/></testsuites>\n'


def _build_archive(root: Path) -> None:
    files: dict[str, bytes] = {}
    run_json = {
        "attempt": 2,
        "conclusion": "success",
        "createdAt": "2026-01-01T00:00:00Z",
        "databaseId": 100,
        "event": "pull_request",
        "headBranch": "feature/x",
        "headSha": "b" * 40,
        "url": "https://github.com/octo/sut/actions/runs/100",
        "jobs": [
            {
                "databaseId": 9,
                "name": "Frontend",
                "status": "completed",
                "conclusion": "success",
                "startedAt": "2026-01-01T00:00:01Z",
                "completedAt": "2026-01-01T00:00:05Z",
                "steps": [
                    {
                        "number": 1,
                        "name": "Set up job",
                        "status": "completed",
                        "conclusion": "success",
                    }
                ],
            }
        ],
    }
    files["runs/100/run.json"] = json.dumps(run_json).encode()
    files["runs/100/ROLE.txt"] = b"RERUN"
    files["runs/100/log-attempt1.txt"] = b"Frontend\tUNKNOWN STEP\tline\r\n"
    files["runs/100/log-attempt2.txt"] = b"Frontend\tUNKNOWN STEP\tline2\n"
    files["runs/100/artifacts/junit-frontend-2/vitest.xml"] = XML
    files["runs/100/artifacts.log"] = b""
    files["runs/200/run.json"] = json.dumps(
        {**run_json, "databaseId": 200, "attempt": 1, "url": "https://github.com/octo/sut/actions/runs/200"}
    ).encode()
    files["runs/200/ROLE.txt"] = b"PROBE"
    files["runs/200/artifacts.log"] = b"no valid artifacts found to download"
    for rel, data in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(data)
    (root / "runs/200/artifacts").mkdir()
    (root / MANIFEST_NAME).write_text(
        render_manifest({rel: sha256_bytes(d) for rel, d in files.items()}), encoding="utf-8"
    )


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    root = tmp_path / "archive"
    _build_archive(root)
    return root


def _tree(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): sha256_bytes(p.read_bytes())
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_import_copies_files_with_identical_sha256_and_leaves_source_untouched(
    archive: Path, tmp_path: Path
) -> None:
    before = _tree(archive)
    store = RawStore(tmp_path / "store")
    result = import_backup(archive, store)

    assert result.runs == [100, 200]
    entries = store.entries()
    source_entries, _ = parse_manifest((archive / MANIFEST_NAME).read_text(encoding="utf-8"))
    for rel, digest in source_entries.items():
        assert entries[rel] == digest
        assert (store.root / rel).read_bytes() == (archive / rel).read_bytes()
    assert _tree(archive) == before
    assert verify_manifest(store.root).ok


def test_import_is_idempotent(archive: Path, tmp_path: Path) -> None:
    store_root = tmp_path / "store"
    import_backup(archive, RawStore(store_root))
    again = import_backup(archive, RawStore(store_root))
    assert again.write.created == [] and again.write.replaced == []


def test_import_builds_index_including_expired_probe_run(archive: Path, tmp_path: Path) -> None:
    store = RawStore(tmp_path / "store")
    import_backup(archive, store)
    ok = read_index(store, 100)
    assert ok.source == "backup" and ok.repo == "octo/sut"
    assert [a.name for a in ok.artifacts] == ["junit-frontend-2"] and not ok.artifacts_expired
    assert ok.log_attempts == [1, 2] and ok.attempts[0].attempt == 2
    expired = read_index(store, 200)
    assert expired.artifacts == [] and expired.artifacts_expired is True  # AC-003 (collection side)


def test_import_can_select_runs(archive: Path, tmp_path: Path) -> None:
    store = RawStore(tmp_path / "store")
    result = import_backup(archive, store, run_ids=[200])
    assert result.runs == [200] and not store.list_prefix("runs/100/")
    with pytest.raises(BackupImportError, match="not in backup"):
        import_backup(archive, store, run_ids=[999])


def test_import_refuses_a_tampered_backup(archive: Path, tmp_path: Path) -> None:
    target = archive / "runs/100/artifacts/junit-frontend-2/vitest.xml"
    data = bytearray(target.read_bytes())
    data[10] ^= 0x01
    target.write_bytes(bytes(data))
    store = RawStore(tmp_path / "store")
    with pytest.raises(BackupImportError, match="failed verification"):
        import_backup(archive, store)
    assert store.entries() == {}


def test_recollect_over_imported_backup_matches_backup_sha256(
    archive: Path, tmp_path: Path
) -> None:
    """Backup first, then GitHub: same artifact bytes -> no conflict, same sha256."""
    store = RawStore(tmp_path / "store")
    import_backup(archive, store)
    fake = FakeGitHub()
    fake.runs[100] = FakeRun(
        100,
        attempts=2,
        jobs={1: [job(8, "Frontend", "failure")], 2: [job(9, "Frontend")]},
        logs={1: {"Frontend/1.txt": b"a"}, 2: {"Frontend/1.txt": b"b"}},
        artifacts=[FakeArtifact(1, "junit-frontend-2", {"vitest.xml": XML})],
    )
    client = GitHubClient(FAKE_TOKEN, transport=fake.client_transport(), sleep=lambda s: None)
    result = Collector(client, store).collect_run("octo", "sut", 100)
    key = "runs/100/artifacts/junit-frontend-2/vitest.xml"
    assert key not in result.write.created  # already there with the same bytes
    assert store.entries()[key] == sha256_bytes(XML)
    assert verify_manifest(store.root).ok


# --------------------------------------------------------------- real evidence-archive
real_only = pytest.mark.skipif(
    not (REAL_ARCHIVE / MANIFEST_NAME).is_file(),
    reason="evidence-archive/ is not present on this machine (it is outside Git)",
)


@real_only
def test_real_archive_passes_manifest_verification() -> None:
    report = verify_manifest(REAL_ARCHIVE)
    assert report.ok and report.checked == 145


@real_only
def test_real_archive_import_and_recollect_reproduce_backup_sha256(tmp_path: Path) -> None:
    """AC-001/AC-002 on the real run 50027729111, AC-003 on the expired run 46344944384."""
    source, _ = parse_manifest((REAL_ARCHIVE / MANIFEST_NAME).read_text(encoding="utf-8"))
    store = RawStore(tmp_path / "store")
    import_backup(REAL_ARCHIVE, store, run_ids=[50027729111, 46344944384])
    for rel, digest in store.entries().items():
        if rel in source:
            assert digest == source[rel]
    assert read_index(store, 46344944384).artifacts_expired is True

    # Re-collect run 50027729111 through a synthetic GitHub that serves the archived files.
    run_dir = REAL_ARCHIVE / "runs" / "50027729111"
    artifacts = []
    for i, d in enumerate(sorted((run_dir / "artifacts").iterdir()), start=1):
        files = {p.name: p.read_bytes() for p in sorted(d.iterdir())}
        artifacts.append(FakeArtifact(i, d.name, files))
    fake = FakeGitHub()
    fake.runs[50027729111] = FakeRun(
        50027729111,
        attempts=2,
        jobs={1: [job(1, "Frontend", "failure")], 2: [job(2, "Frontend")]},
        logs={1: {"Frontend/1.txt": b"1"}, 2: {"Frontend/1.txt": b"2"}},
        artifacts=artifacts,
    )
    client = GitHubClient(FAKE_TOKEN, transport=fake.client_transport(), sleep=lambda s: None)
    result = Collector(client, store).collect_run("octo", "sut", 50027729111)

    names = {a.name for a in result.artifacts}
    assert {"junit-frontend-1", "junit-frontend-2"} <= names  # AC-001
    stored = [r for r in store.entries() if r.startswith("runs/50027729111/artifacts/")]
    assert len(stored) == 5
    for rel in stored:
        assert store.entries()[rel] == source[rel]  # same sha256 as the backup
    assert not [r for r in result.write.created if "/artifacts/" in r]  # nothing new
    assert verify_manifest(store.root).ok


def test_unlisted_artifacts_log_cannot_change_expiry(archive: Path, tmp_path: Path) -> None:
    """FU-002: expiry follows the manifest-listed artifacts, not the unlisted artifacts.log."""
    manifest = archive / MANIFEST_NAME
    entries, _ = parse_manifest(manifest.read_text(encoding="utf-8"))
    entries = {rel: d for rel, d in entries.items() if not rel.endswith("artifacts.log")}
    manifest.write_text(render_manifest(entries), encoding="utf-8")  # like the real backup
    (archive / "runs/100/artifacts.log").write_text("no valid artifacts found", encoding="utf-8")
    (archive / "runs/200/artifacts.log").unlink()
    store = RawStore(tmp_path / "store")
    import_backup(archive, store)
    assert read_index(store, 100).artifacts_expired is False  # a listed artifact exists
    assert read_index(store, 200).artifacts_expired is True  # none listed, whatever the log says


def test_unlisted_disk_files_do_not_change_names_or_log_attempts(
    archive: Path, tmp_path: Path
) -> None:
    """FU-002: stray files on disk (not in MANIFEST) never become artifacts or log attempts."""
    stray = archive / "runs/200/artifacts/stray-dir"
    stray.mkdir()
    (stray / "x.xml").write_bytes(XML)
    (archive / "runs/200/log-attempt9.txt").write_bytes(b"stray")
    store = RawStore(tmp_path / "store")
    import_backup(archive, store)
    idx = read_index(store, 200)
    assert idx.artifacts == [] and idx.artifacts_expired is True and idx.log_attempts == []
    assert not any("stray" in rel for rel in store.entries())
