from pathlib import Path

import httpx
import pytest
from fake_github import FAKE_TOKEN, FakeArtifact, FakeGitHub, FakeRun, job

from qa_agent import cli
from qa_agent.collect.diff_source import DiffSource, GitHubDiffSource
from qa_agent.collect.github_client import GitHubClient
from qa_agent.collect.raw_store import RawStore


def _client(handler) -> GitHubClient:
    return GitHubClient(FAKE_TOKEN, transport=httpx.MockTransport(handler), sleep=lambda s: None)


def test_changed_files_pages_and_patch_none_for_binary() -> None:
    files = [{"filename": f"f{i}.py", "status": "modified", "additions": 1, "deletions": 0,
              "patch": f"@@ {i}"} for i in range(100)]
    files.append({"filename": "img.png", "status": "added", "additions": 0, "deletions": 0})
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        page = int(request.url.params["page"])
        return httpx.Response(200, json={"files": files[(page - 1) * 100 : page * 100]})

    src = GitHubDiffSource(_client(handler), "octo", "sut")
    out = src.changed_files("abc1234", "def5678")
    assert len(out) == 101 and out[-1].path == "img.png" and out[-1].patch is None
    assert out[0].patch == "@@ 0"
    assert seen[0].url.path == "/repos/octo/sut/compare/abc1234...def5678"
    typed: DiffSource = src  # structural Protocol conformance (checked by type checkers)
    assert typed is src


def test_file_text_returns_content_or_none_for_missing_file() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["ref"] == "abc1234"
        assert request.headers["accept"] == "application/vnd.github.raw+json"
        if request.url.path.endswith("/tests/test_a.py"):
            return httpx.Response(200, content="def test_é(): pass\n".encode())
        return httpx.Response(404, json={"message": "Not Found"})

    src = GitHubDiffSource(_client(handler), "octo", "sut")
    assert src.file_text("abc1234", "tests/test_a.py") == "def test_é(): pass\n"
    assert src.file_text("abc1234", "tests/gone.py") is None


@pytest.mark.parametrize("ref", ["main", "abc", "abc1234;rm", "../x", ""])
def test_refs_must_be_commit_shas(ref: str) -> None:
    src = GitHubDiffSource(_client(lambda r: httpx.Response(200, json={"files": []})), "o", "r")
    with pytest.raises(ValueError):
        src.changed_files(ref, "abc1234")
    with pytest.raises(ValueError):
        src.file_text(ref, "a.py")


@pytest.mark.parametrize("path", ["../secret", "/etc/passwd", "a/../b", ""])
def test_file_paths_are_validated(path: str) -> None:
    src = GitHubDiffSource(_client(lambda r: httpx.Response(200, content=b"x")), "o", "r")
    with pytest.raises(ValueError):
        src.file_text("abc1234", path)


# ---------------------------------------------------------------------------- CLI
def test_cli_verify_archive_exit_codes_and_reports_file(tmp_path: Path, capsys) -> None:
    store = RawStore(tmp_path / "s")
    store.put_many({"runs/1/a.txt": b"aaaa"})
    assert cli.main(["verify-archive", str(store.root)]) == 0

    target = store.root / "runs/1/a.txt"
    target.write_bytes(b"aaab")  # AC-004: one byte changed
    code = cli.main(["verify-archive", str(store.root)])
    out = capsys.readouterr().out
    assert code == 1 and "MISMATCH runs/1/a.txt" in out


def test_cli_verify_archive_without_manifest_is_usage_error(tmp_path: Path) -> None:
    assert cli.main(["verify-archive", str(tmp_path)]) == 2


def test_cli_collect_requires_token_and_refuses_protected_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.delenv("QA_GITHUB_TOKEN", raising=False)
    root = tmp_path / "raw"
    assert cli.main(["collect", "--repo", "octo/sut", "--run-id", "1", "--root", str(root)]) == 2
    assert "QA_GITHUB_TOKEN" in capsys.readouterr().err
    protected = tmp_path / "evidence-archive" / "x"
    args = ["collect", "--repo", "octo/sut", "--run-id", "1", "--root", str(protected)]
    assert cli.main(args) == 2
    assert cli.main(["collect", "--repo", "../x/y", "--run-id", "1"]) == 2
    assert not root.exists() and not protected.exists()


def test_cli_collect_end_to_end_with_fake_transport(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    fake = FakeGitHub()
    fake.runs[5] = FakeRun(
        5,
        jobs={1: [job(1, "B")]},
        logs={1: {"B/1.txt": b"log\n"}},
        artifacts=[FakeArtifact(1, "junit-b-1", {"pytest.xml": b"<x/>"})],
    )
    monkeypatch.setenv("QA_GITHUB_TOKEN", FAKE_TOKEN)
    real_init = GitHubClient.__init__

    def init(self, token, **kw):  # route the CLI's client through the fake transport
        real_init(self, token, transport=fake.client_transport(), sleep=lambda s: None)

    monkeypatch.setattr(GitHubClient, "__init__", init)
    root = tmp_path / "raw"
    code = cli.main(["collect", "--repo", "octo/sut", "--run-id", "5", "--root", str(root)])
    out = capsys.readouterr()
    assert code == 0
    assert "attempts=[1]" in out.out and "junit-b-1: OK" in out.out
    assert FAKE_TOKEN not in out.out + out.err
    assert (root / "runs/5/artifacts/junit-b-1/pytest.xml").read_bytes() == b"<x/>"
    assert cli.main(["verify-archive", str(root)]) == 0


def test_cli_import_archive_refuses_protected_destination(tmp_path: Path) -> None:
    dest = tmp_path / "evidence-archive"
    assert cli.main(["import-archive", "--src", str(tmp_path), "--root", str(dest)]) == 2
