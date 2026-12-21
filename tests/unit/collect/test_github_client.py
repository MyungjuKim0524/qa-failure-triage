import httpx
import pytest
from fake_github import API, BLOB, FAKE_TOKEN, FakeArtifact, FakeGitHub, FakeRun, make_zip

from qa_agent.collect.github_client import (
    GitHubClient,
    GitHubError,
    GoneError,
    MissingTokenError,
    NotFoundError,
)


def _client(fake: FakeGitHub, sleeps: list[float] | None = None, **kw) -> GitHubClient:
    rec = sleeps if sleeps is not None else []
    return GitHubClient(
        FAKE_TOKEN, transport=fake.client_transport(), sleep=rec.append, **kw
    )


def test_token_is_read_only_from_environment_variable() -> None:
    with pytest.raises(MissingTokenError):
        GitHubClient.from_env({})
    client = GitHubClient.from_env({"QA_GITHUB_TOKEN": FAKE_TOKEN})
    assert FAKE_TOKEN not in repr(client)
    client.close()


def test_token_goes_to_api_host_only_never_to_download_host() -> None:
    fake = FakeGitHub()
    fake.runs[1] = FakeRun(1, artifacts=[FakeArtifact(5, "junit-a-1", {"r.xml": b"<x/>"})])
    with _client(fake) as c:
        assert c.download_artifact_zip("octo", "sut", 5)
    assert fake.auth_hosts() == {API}
    assert any(r.url.host == BLOB for r in fake.requests)


def test_only_get_requests_are_issued() -> None:
    fake = FakeGitHub()
    fake.runs[1] = FakeRun(1, artifacts=[FakeArtifact(5, "a", {"f": b"1"})])
    with _client(fake) as c:
        c.get_run("octo", "sut", 1)
        c.list_artifacts("octo", "sut", 1)
        c.download_artifact_zip("octo", "sut", 5)
    assert {r.method for r in fake.requests} == {"GET"}


@pytest.mark.parametrize(
    "location",
    [
        "http://blob.example.invalid/artifact/5",  # not https
        "https://127.0.0.1/artifact/5",  # IP literal
        "https://localhost/artifact/5",
    ],
)
def test_unsafe_download_redirects_are_refused(location: str) -> None:
    fake = FakeGitHub()
    fake.runs[1] = FakeRun(1, artifacts=[FakeArtifact(5, "a", {"f": b"1"})])
    fake.redirect_to = location
    with _client(fake) as c, pytest.raises(GitHubError, match="refusing"):
        c.download_artifact_zip("octo", "sut", 5)
    assert all(r.url.host == API for r in fake.requests)  # target never contacted


def test_retries_5xx_with_backoff_then_succeeds() -> None:
    fake = FakeGitHub()
    fake.runs[1] = FakeRun(1)
    fake.fail_next = [502, 503]
    sleeps: list[float] = []
    with _client(fake, sleeps) as c:
        assert c.get_run("octo", "sut", 1)["id"] == 1
    assert sleeps == [1.0, 2.0]


def test_gives_up_after_three_retries_and_reports_error() -> None:
    fake = FakeGitHub()
    fake.runs[1] = FakeRun(1)
    fake.fail_next = [500, 500, 500, 500, 500]
    sleeps: list[float] = []
    with _client(fake, sleeps) as c, pytest.raises(GitHubError, match="persisted after 3") as exc:
        c.get_run("octo", "sut", 1)
    assert exc.value.status == 500
    assert sleeps == [1.0, 2.0, 4.0]
    assert FAKE_TOKEN not in str(exc.value)


def test_rate_limit_403_is_retried_but_permission_403_is_not() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(403, headers={"retry-after": "7"}, json={"message": "slow"})
        return httpx.Response(200, json={"id": 1})

    calls: list[httpx.Request] = []
    sleeps: list[float] = []
    c = GitHubClient("t", transport=httpx.MockTransport(handler), sleep=sleeps.append)
    assert c.get_json("/x") == {"id": 1}
    assert sleeps == [7.0]

    calls.clear()
    c2 = GitHubClient(
        "t",
        transport=httpx.MockTransport(lambda r: httpx.Response(403, json={"message": "no"})),
        sleep=sleeps.append,
    )
    with pytest.raises(GitHubError) as exc:
        c2.get_json("/x")
    assert exc.value.status == 403 and not isinstance(exc.value, GoneError)


def test_network_errors_are_retried_then_reported_without_details() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom with secret host detail", request=request)

    sleeps: list[float] = []
    c = GitHubClient("t", transport=httpx.MockTransport(handler), sleep=sleeps.append)
    with pytest.raises(GitHubError, match="ConnectError"):
        c.get_json("/x")
    assert len(sleeps) == 3


def test_404_and_410_map_to_specific_errors() -> None:
    fake = FakeGitHub()
    with _client(fake) as c:
        with pytest.raises(NotFoundError):
            c.get_run("octo", "sut", 999)
    fake.runs[1] = FakeRun(1, artifacts=[FakeArtifact(5, "a", {"f": b"1"}, expired=True)])
    with _client(fake) as c, pytest.raises(GoneError):
        c.download_artifact_zip("octo", "sut", 5)


def test_download_size_cap() -> None:
    fake = FakeGitHub()
    fake.runs[1] = FakeRun(1, artifacts=[FakeArtifact(5, "a", {"f": b"1"})])
    fake.extra_zip[5] = make_zip({"f": b"x" * 5000})
    with _client(fake) as c, pytest.raises(GitHubError, match="larger than allowed"):
        c.get_bytes(
            "/repos/octo/sut/actions/artifacts/5/zip", max_bytes=100, follow_download=True
        )


def test_invalid_repository_names_are_rejected() -> None:
    with _client(FakeGitHub()) as c:
        for owner, repo in [("../x", "r"), ("o", "a/b"), ("o", ".."), ("", "r")]:
            with pytest.raises(ValueError):
                c.get_run(owner, repo, 1)


def test_pagination_collects_every_page() -> None:
    fake = FakeGitHub()
    fake.runs[1] = FakeRun(
        1, artifacts=[FakeArtifact(100 + i, f"art-{i}", {"f": b"1"}) for i in range(250)]
    )
    with _client(fake) as c:
        assert len(c.list_artifacts("octo", "sut", 1)) == 250
