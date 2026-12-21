"""Read-only GitHub REST client (httpx).

Security notes (S2, S4)
- The token comes only from the ``QA_GITHUB_TOKEN`` environment variable, is sent only to the
  API host, and never appears in ``repr``, errors or logs.
- Redirects are never followed automatically. Download endpoints answer with a redirect to a
  storage host; it is fetched in a second request **without** the Authorization header, over
  https only, and never to an IP literal or localhost.
- Responses are size-capped while streaming. Only GET is ever issued.
- Retry: transient failures (5xx, 429, rate-limit 403, network errors) are retried with
  exponential backoff at most ``max_retries`` (3) times, then reported as an error.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import time
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx

API_ROOT = "https://api.github.com"
TOKEN_ENV = "QA_GITHUB_TOKEN"
JSON_ACCEPT = "application/vnd.github+json"
RAW_ACCEPT = "application/vnd.github.raw+json"
API_VERSION = "2022-11-28"

MAX_JSON_BYTES = 20 * 1024 * 1024
MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024
_REDIRECTS = frozenset({301, 302, 303, 307, 308})
_OWNER_REPO = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_MAX_RETRY_AFTER = 60.0


class GitHubError(Exception):
    """GitHub API failure. Messages never contain headers or the token."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class NotFoundError(GitHubError):
    """HTTP 404."""


class GoneError(GitHubError):
    """HTTP 410 (artifact or log expired)."""


class MissingTokenError(GitHubError):
    """QA_GITHUB_TOKEN is not set."""


def validate_repo(owner: str, repo: str) -> None:
    for part in (owner, repo):
        if not _OWNER_REPO.match(part) or part in (".", ".."):
            raise ValueError(f"invalid repository name: {part!r}")


def _check_redirect_target(url: str) -> None:
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.scheme != "https" or not host:
        raise GitHubError("refusing non-https download redirect")
    if host == "localhost" or host.endswith(".localhost"):
        raise GitHubError("refusing redirect to localhost")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return
    raise GitHubError("refusing redirect to an IP literal")


class GitHubClient:
    def __init__(
        self,
        token: str | None,
        *,
        transport: httpx.BaseTransport | None = None,
        base_url: str = API_ROOT,
        max_retries: int = 3,
        sleep: Callable[[float], None] = time.sleep,
        timeout: float = 30.0,
    ) -> None:
        self._token = token
        self._base_url = base_url.rstrip("/")
        self._max_retries = max_retries
        self._sleep = sleep
        self._http = httpx.Client(transport=transport, timeout=timeout, follow_redirects=False)

    @classmethod
    def from_env(
        cls, env: Mapping[str, str] | None = None, **kwargs: Any
    ) -> GitHubClient:
        source = os.environ if env is None else env
        token = source.get(TOKEN_ENV, "").strip()
        if not token:
            raise MissingTokenError(f"environment variable {TOKEN_ENV} is not set")
        return cls(token, **kwargs)

    def __repr__(self) -> str:
        state = "set" if self._token else "unset"
        return f"GitHubClient(base_url={self._base_url!r}, token={state})"

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> GitHubClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # ------------------------------------------------------------------ low level
    def _headers(self, accept: str, *, auth: bool) -> dict[str, str]:
        headers = {"Accept": accept, "User-Agent": "qa-agent-collector"}
        if auth:
            headers["X-GitHub-Api-Version"] = API_VERSION
            if self._token:
                headers["Authorization"] = f"Bearer {self._token}"
        return headers

    @staticmethod
    def _is_transient(status: int, headers: httpx.Headers, body: bytes) -> bool:
        if status >= 500 or status == 429:
            return True
        if status == 403:
            return (
                headers.get("x-ratelimit-remaining") == "0"
                or "retry-after" in headers
                or b"rate limit" in body[:4096].lower()
            )
        return False

    def _backoff(self, attempt: int, headers: httpx.Headers | None) -> float:
        retry_after = headers.get("retry-after") if headers is not None else None
        if retry_after:
            try:
                return min(max(float(retry_after), 0.0), _MAX_RETRY_AFTER)
            except ValueError:
                pass
        return float(2**attempt)

    def _fetch(
        self,
        url: str,
        *,
        auth: bool,
        accept: str,
        params: Mapping[str, str | int] | None,
        max_bytes: int,
    ) -> tuple[int, httpx.Headers, bytes]:
        for attempt in range(self._max_retries + 1):
            try:
                with self._http.stream(
                    "GET", url, params=params, headers=self._headers(accept, auth=auth)
                ) as resp:
                    declared = resp.headers.get("content-length")
                    if declared and declared.isdigit() and int(declared) > max_bytes:
                        raise GitHubError("response larger than allowed limit", resp.status_code)
                    buf = bytearray()
                    for chunk in resp.iter_bytes():
                        buf.extend(chunk)
                        if len(buf) > max_bytes:
                            raise GitHubError(
                                "response larger than allowed limit", resp.status_code
                            )
                    status, headers, body = resp.status_code, resp.headers, bytes(buf)
            except httpx.TransportError as exc:
                if attempt >= self._max_retries:
                    raise GitHubError(
                        f"network error after {self._max_retries} retries: {type(exc).__name__}"
                    ) from None
                self._sleep(self._backoff(attempt, None))
                continue
            if self._is_transient(status, headers, body):
                if attempt >= self._max_retries:
                    raise GitHubError(
                        f"HTTP {status}: transient error persisted after "
                        f"{self._max_retries} retries",
                        status,
                    )
                self._sleep(self._backoff(attempt, headers))
                continue
            return status, headers, body
        raise AssertionError("unreachable")  # pragma: no cover

    @staticmethod
    def _raise_for_status(status: int, what: str) -> None:
        if status == 404:
            raise NotFoundError(f"not found: {what}", status)
        if status == 410:
            raise GoneError(f"gone (expired): {what}", status)
        if status >= 400:
            raise GitHubError(f"HTTP {status} for {what}", status)

    # ------------------------------------------------------------------ high level
    def get_bytes(
        self,
        path: str,
        *,
        params: Mapping[str, str | int] | None = None,
        accept: str = JSON_ACCEPT,
        max_bytes: int = MAX_JSON_BYTES,
        follow_download: bool = False,
    ) -> bytes:
        """GET an API path. ``follow_download`` allows one unauthenticated https redirect."""
        status, headers, body = self._fetch(
            self._base_url + path, auth=True, accept=accept, params=params, max_bytes=max_bytes
        )
        if status in _REDIRECTS:
            if not follow_download:
                raise GitHubError(f"unexpected redirect for {path}", status)
            location = headers.get("location")
            if not location:
                raise GitHubError(f"redirect without location for {path}", status)
            target = urljoin(self._base_url + path, location)
            _check_redirect_target(target)
            status, headers, body = self._fetch(
                target, auth=False, accept="*/*", params=None, max_bytes=max_bytes
            )
            if status in _REDIRECTS:
                raise GitHubError(f"redirect chain refused for {path}", status)
        self._raise_for_status(status, path)
        return body

    def get_json(self, path: str, *, params: Mapping[str, str | int] | None = None) -> Any:
        body = self.get_bytes(path, params=params)
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            raise GitHubError(f"invalid JSON from {path}") from None

    # ---- endpoints used by the Collector (all GET, read-only)
    def get_run(self, owner: str, repo: str, run_id: int, attempt: int | None = None) -> Any:
        validate_repo(owner, repo)
        suffix = f"/attempts/{int(attempt)}" if attempt is not None else ""
        return self.get_json(f"/repos/{owner}/{repo}/actions/runs/{int(run_id)}{suffix}")

    def list_jobs(self, owner: str, repo: str, run_id: int, attempt: int) -> list[dict[str, Any]]:
        validate_repo(owner, repo)
        return self._paginate(
            f"/repos/{owner}/{repo}/actions/runs/{int(run_id)}/attempts/{int(attempt)}/jobs", "jobs"
        )

    def list_artifacts(self, owner: str, repo: str, run_id: int) -> list[dict[str, Any]]:
        validate_repo(owner, repo)
        return self._paginate(
            f"/repos/{owner}/{repo}/actions/runs/{int(run_id)}/artifacts", "artifacts"
        )

    def download_artifact_zip(self, owner: str, repo: str, artifact_id: int) -> bytes:
        validate_repo(owner, repo)
        return self.get_bytes(
            f"/repos/{owner}/{repo}/actions/artifacts/{int(artifact_id)}/zip",
            max_bytes=MAX_DOWNLOAD_BYTES,
            follow_download=True,
        )

    def download_attempt_logs(self, owner: str, repo: str, run_id: int, attempt: int) -> bytes:
        validate_repo(owner, repo)
        return self.get_bytes(
            f"/repos/{owner}/{repo}/actions/runs/{int(run_id)}/attempts/{int(attempt)}/logs",
            max_bytes=MAX_DOWNLOAD_BYTES,
            follow_download=True,
        )

    def _paginate(
        self, path: str, key: str, *, per_page: int = 100, max_pages: int = 50
    ) -> list[Any]:
        items: list[Any] = []
        for page in range(1, max_pages + 1):
            data = self.get_json(path, params={"per_page": per_page, "page": page})
            batch = data.get(key) if isinstance(data, dict) else None
            if not isinstance(batch, list):
                raise GitHubError(f"unexpected response shape for {path}")
            items.extend(batch)
            total = data.get("total_count")
            if len(batch) < per_page or (isinstance(total, int) and len(items) >= total):
                return items
        raise GitHubError(f"too many pages for {path}")
