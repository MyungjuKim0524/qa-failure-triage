"""Change range of a run for the pack: base commit (DEC-038 A) and the diff source.

- push run: base = head SHA of the latest successful run of the same workflow on the same
  branch that was created before this run.
- pull request run: base = merge-base of the PR's base commit and the run's head (GitHub
  ``compare`` ``merge_base_commit``).
- anything else, or any GitHub error: no base. The runner then sends nothing for the run's
  LLM targets (``NO_BASE_DIFF``, DEC-038 B, DEC-041).

GitHub is read only (GET) through :class:`GitHubClient`; no LLM is involved (DEC-037 does not
apply). Error messages carry the exception type only, never response text.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from qa_agent.collect.diff_source import ChangedFile, DiffSource, GitHubDiffSource
from qa_agent.collect.github_client import GitHubClient, GitHubError
from qa_agent.eval.runs import RunFacts

_SHA = re.compile(r"[0-9a-f]{40}")
PUSH_EVENTS = frozenset({"push"})
PR_EVENTS = frozenset({"pull_request", "pull_request_target"})
METHOD_PUSH = "push_previous_success"
METHOD_PR = "pr_merge_base"
_RUNS_PER_PAGE = 30


@dataclass(frozen=True)
class BaseResult:
    base: str | None
    method: str | None  # METHOD_PUSH or METHOD_PR when a base was found
    reason: str | None  # why there is no base (None when there is one)


class ChangeSource(Protocol):
    """Where the runner gets a run's base commit and the repository's DiffSource."""

    def base_for(self, facts: RunFacts) -> BaseResult: ...

    def diff_source(self, repo: str) -> DiffSource: ...


class MemoDiff:
    """DiffSource that answers each question once: the B3 repeats then build the same pack,
    and GitHub is asked once per (base, head) and (ref, path). Errors are remembered too."""

    def __init__(self, inner: DiffSource) -> None:
        self._inner = inner
        self._changed: dict[tuple[str, str], list[ChangedFile] | Exception] = {}
        self._text: dict[tuple[str, str], str | None | Exception] = {}

    def changed_files(self, base: str, head: str) -> list[ChangedFile]:
        key = (base, head)
        return list(_remember(self._changed, key, lambda: self._inner.changed_files(base, head)))

    def file_text(self, ref: str, path: str) -> str | None:
        return _remember(self._text, (ref, path), lambda: self._inner.file_text(ref, path))


def _remember(cache: dict[Any, Any], key: Any, compute: Callable[[], Any]) -> Any:
    if key not in cache:
        try:
            cache[key] = compute()
        except Exception as exc:  # replayed below; PackBuilder reports only the type name
            cache[key] = exc
    value = cache[key]
    if isinstance(value, Exception):
        raise value
    return value


class GitHubChanges:
    """:class:`ChangeSource` over the GitHub REST API (read only)."""

    def __init__(self, client: GitHubClient) -> None:
        self._client = client
        self._diffs: dict[str, MemoDiff] = {}

    def diff_source(self, repo: str) -> DiffSource:
        if repo not in self._diffs:
            owner, _, name = repo.partition("/")
            self._diffs[repo] = MemoDiff(GitHubDiffSource(self._client, owner, name))
        return self._diffs[repo]

    def base_for(self, facts: RunFacts) -> BaseResult:
        repo, head = facts.index.repo, facts.head_sha
        if not repo:
            return BaseResult(None, None, "no_repository")
        if head is None:
            return BaseResult(None, None, "no_single_head_sha")
        event = facts.latest.event or ""
        try:
            if event in PUSH_EVENTS:
                return self._push_base(repo, facts)
            if event in PR_EVENTS:
                return self._pr_base(repo, facts.run_id, head)
        except (GitHubError, ValueError, KeyError, TypeError) as exc:
            return BaseResult(None, None, f"github_error:{type(exc).__name__}")
        return BaseResult(None, None, f"unsupported_event:{event or 'none'}")

    def _push_base(self, repo: str, facts: RunFacts) -> BaseResult:
        run = self._client.get_json(f"/repos/{repo}/actions/runs/{facts.run_id}")
        workflow_id, created = int(run["workflow_id"]), str(run["created_at"])
        branch = facts.latest.head_branch
        if not branch:
            return BaseResult(None, None, "no_branch")
        data = self._client.get_json(
            f"/repos/{repo}/actions/workflows/{workflow_id}/runs",
            params={
                "branch": branch,
                "status": "success",
                "created": f"<{created}",
                "per_page": _RUNS_PER_PAGE,
            },
        )
        earlier = [
            r
            for r in data["workflow_runs"]
            if int(r["id"]) != facts.run_id
            and str(r["created_at"]) < created
            and r.get("head_branch") == branch
            and r.get("conclusion") == "success"
        ]
        if not earlier:
            return BaseResult(None, None, "no_previous_success")
        latest = max(earlier, key=lambda r: (str(r["created_at"]), int(r["id"])))
        return _sha_result(latest.get("head_sha"), METHOD_PUSH)

    def _pr_base(self, repo: str, run_id: int, head: str) -> BaseResult:
        run = self._client.get_json(f"/repos/{repo}/actions/runs/{run_id}")
        prs = [p for p in run.get("pull_requests") or [] if _head_of(p) == head]
        if not prs:  # closed PRs drop out of the run payload; the commit still lists them
            prs = [
                p
                for p in self._client.get_json(f"/repos/{repo}/commits/{head}/pulls")
                if _head_of(p) == head
            ]
        if len(prs) != 1:
            return BaseResult(None, None, "pull_request_not_unique" if prs else "no_pull_request")
        base_point = str(prs[0]["base"]["sha"])
        if not _SHA.fullmatch(base_point):
            return BaseResult(None, None, "pull_request_base_not_a_sha")
        compare = self._client.get_json(
            f"/repos/{repo}/compare/{base_point}...{head}", params={"per_page": 1}
        )
        return _sha_result(compare["merge_base_commit"]["sha"], METHOD_PR)


def _head_of(pr: Any) -> str | None:
    head = pr.get("head") if isinstance(pr, dict) else None
    return head.get("sha") if isinstance(head, dict) else None


def _sha_result(value: Any, method: str) -> BaseResult:
    if isinstance(value, str) and _SHA.fullmatch(value):
        return BaseResult(value, method, None)
    return BaseResult(None, None, "base_not_a_sha")
