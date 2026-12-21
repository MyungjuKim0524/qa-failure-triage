"""DiffSource: changed files, diffs and test sources from GitHub (read-only, T-107 input).

Returned text is untrusted CI/repository content. It must pass the Sanitizer before it can
leave the machine; this module only fetches it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import quote

from qa_agent.collect.github_client import (
    RAW_ACCEPT,
    GitHubClient,
    GitHubError,
    NotFoundError,
    validate_repo,
)
from qa_agent.collect.safe_zip import UnsafeArchiveError, safe_relpath

_SHA = re.compile(r"^[0-9a-fA-F]{7,40}$")
_MAX_COMPARE_PAGES = 10
_PER_PAGE = 100
MAX_SOURCE_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class ChangedFile:
    path: str
    status: str
    additions: int
    deletions: int
    patch: str | None  # None for binary or oversized diffs (GitHub omits the patch)


class DiffSource(Protocol):
    """Where the PackBuilder gets change context. Tests use a fake implementation."""

    def changed_files(self, base: str, head: str) -> list[ChangedFile]: ...

    def file_text(self, ref: str, path: str) -> str | None:
        """Text of ``path`` at commit ``ref``, or None if the file does not exist there."""
        ...


class GitHubDiffSource:
    def __init__(self, client: GitHubClient, owner: str, repo: str) -> None:
        validate_repo(owner, repo)
        self._client = client
        self._owner = owner
        self._repo = repo

    def changed_files(self, base: str, head: str) -> list[ChangedFile]:
        _require_sha(base)
        _require_sha(head)
        out: list[ChangedFile] = []
        for page in range(1, _MAX_COMPARE_PAGES + 1):
            data = self._client.get_json(
                f"/repos/{self._owner}/{self._repo}/compare/{base}...{head}",
                params={"per_page": _PER_PAGE, "page": page},
            )
            files = data.get("files") if isinstance(data, dict) else None
            if not isinstance(files, list):
                raise GitHubError("unexpected compare response shape")
            for f in files:
                patch = f.get("patch")
                out.append(
                    ChangedFile(
                        path=str(f["filename"]),
                        status=str(f.get("status", "")),
                        additions=int(f.get("additions", 0)),
                        deletions=int(f.get("deletions", 0)),
                        patch=patch if isinstance(patch, str) else None,
                    )
                )
            if len(files) < _PER_PAGE:
                return out
        raise GitHubError("compare result exceeds supported size")

    def file_text(self, ref: str, path: str) -> str | None:
        _require_sha(ref)
        try:
            safe_relpath(path)
        except UnsafeArchiveError as exc:
            raise ValueError(f"invalid repository path: {path!r}") from exc
        try:
            body = self._client.get_bytes(
                f"/repos/{self._owner}/{self._repo}/contents/{quote(path, safe='/')}",
                params={"ref": ref},
                accept=RAW_ACCEPT,
                max_bytes=MAX_SOURCE_BYTES,
            )
        except NotFoundError:
            return None
        return body.decode("utf-8", errors="replace")


def _require_sha(value: str) -> None:
    if not _SHA.match(value):
        raise ValueError(f"expected a commit SHA (7-40 hex chars), got {value!r}")
