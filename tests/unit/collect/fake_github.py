"""In-memory fake of the GitHub REST endpoints the collector uses (httpx.MockTransport).

All data is synthetic. No network access. Records every request so tests can assert that
the token is only sent to the API host.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import dataclass, field

import httpx

API = "api.github.com"
BLOB = "blob.example.invalid"
FAKE_TOKEN = "synthetic-test-token-value"  # not a credential


def make_zip(members: dict[str, bytes], *, tick: int = 0) -> bytes:
    """Zip with a different timestamp per ``tick`` so zip bytes differ but contents do not."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1 + tick % 28, 0, 0, tick % 60))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
    return buf.getvalue()


@dataclass
class FakeArtifact:
    id: int
    name: str
    files: dict[str, bytes]
    expired: bool = False


@dataclass
class FakeRun:
    run_id: int
    attempts: int = 1
    status: str = "completed"
    head_sha: str = "a" * 40
    # per attempt: list of job dicts; per attempt logs: member -> bytes
    jobs: dict[int, list[dict]] = field(default_factory=dict)
    logs: dict[int, dict[str, bytes]] = field(default_factory=dict)
    logs_gone: set[int] = field(default_factory=set)
    artifacts: list[FakeArtifact] = field(default_factory=list)


class FakeGitHub:
    def __init__(self, owner: str = "octo", repo: str = "sut") -> None:
        self.owner, self.repo = owner, repo
        self.runs: dict[int, FakeRun] = {}
        self.requests: list[httpx.Request] = []
        self.tick = 0
        self.fail_next: list[int] = []  # status codes to return before real answers
        self.redirect_to: str | None = None  # override blob location (for safety tests)
        self.extra_zip: dict[int, bytes] = {}  # artifact id -> raw zip bytes to serve

    def client_transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    # ------------------------------------------------------------------ routing
    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.fail_next:
            return httpx.Response(self.fail_next.pop(0), json={"message": "synthetic failure"})
        host, path = request.url.host, request.url.path
        if host == BLOB:
            return self._blob(path)
        if host != API:
            return httpx.Response(400)
        base = f"/repos/{self.owner}/{self.repo}/actions"
        m = re.fullmatch(rf"{base}/runs/(\d+)", path)
        if m:
            return self._run(int(m[1]), None)
        m = re.fullmatch(rf"{base}/runs/(\d+)/attempts/(\d+)", path)
        if m:
            return self._run(int(m[1]), int(m[2]))
        m = re.fullmatch(rf"{base}/runs/(\d+)/attempts/(\d+)/jobs", path)
        if m:
            return self._jobs(int(m[1]), int(m[2]), request)
        m = re.fullmatch(rf"{base}/runs/(\d+)/artifacts", path)
        if m:
            return self._artifacts(int(m[1]), request)
        m = re.fullmatch(rf"{base}/artifacts/(\d+)/zip", path)
        if m:
            return self._redirect(f"/artifact/{m[1]}")
        m = re.fullmatch(rf"{base}/runs/(\d+)/attempts/(\d+)/logs", path)
        if m:
            run = self.runs[int(m[1])]
            if int(m[2]) in run.logs_gone:
                return httpx.Response(410, json={"message": "Logs expired"})
            return self._redirect(f"/logs/{m[1]}/{m[2]}")
        return httpx.Response(404, json={"message": "Not Found"})

    def _redirect(self, blob_path: str) -> httpx.Response:
        location = self.redirect_to or f"https://{BLOB}{blob_path}"
        return httpx.Response(302, headers={"location": location})

    def _run(self, run_id: int, attempt: int | None) -> httpx.Response:
        run = self.runs.get(run_id)
        if run is None or (attempt is not None and not 1 <= attempt <= run.attempts):
            return httpx.Response(404, json={"message": "Not Found"})
        n = attempt or run.attempts
        body = {
            "id": run_id,
            "run_attempt": n,
            "status": run.status,
            "conclusion": "success" if n == run.attempts else "failure",
            "head_sha": run.head_sha,
            "head_branch": "main",
            "event": "push",
            "created_at": "2026-01-01T00:00:00Z",
            "run_started_at": "2026-01-01T00:00:01Z",
            "display_title": "synthetic title that must not be stored",
        }
        return httpx.Response(200, json=body)

    def _jobs(self, run_id: int, attempt: int, request: httpx.Request) -> httpx.Response:
        run = self.runs[run_id]
        jobs = run.jobs.get(attempt, [])
        return self._page(request, "jobs", jobs)

    def _artifacts(self, run_id: int, request: httpx.Request) -> httpx.Response:
        run = self.runs[run_id]
        items = [
            {
                "id": a.id,
                "name": a.name,
                "size_in_bytes": sum(len(v) for v in a.files.values()),
                "expired": a.expired,
                "archive_download_url": f"https://{API}/x/{a.id}",
            }
            for a in run.artifacts
        ]
        return self._page(request, "artifacts", items)

    @staticmethod
    def _page(request: httpx.Request, key: str, items: list[dict]) -> httpx.Response:
        per_page = int(request.url.params.get("per_page", 30))
        page = int(request.url.params.get("page", 1))
        chunk = items[(page - 1) * per_page : page * per_page]
        return httpx.Response(200, json={"total_count": len(items), key: chunk})

    def _blob(self, path: str) -> httpx.Response:
        m = re.fullmatch(r"/artifact/(\d+)", path)
        if m:
            aid = int(m[1])
            if aid in self.extra_zip:
                return httpx.Response(200, content=self.extra_zip[aid])
            for run in self.runs.values():
                for a in run.artifacts:
                    if a.id == aid:
                        if a.expired:
                            return httpx.Response(410)
                        self.tick += 1
                        return httpx.Response(200, content=make_zip(a.files, tick=self.tick))
        m = re.fullmatch(r"/logs/(\d+)/(\d+)", path)
        if m:
            run = self.runs[int(m[1])]
            self.tick += 1
            return httpx.Response(200, content=make_zip(run.logs[int(m[2])], tick=self.tick))
        return httpx.Response(404)

    # ------------------------------------------------------------------ helpers
    def auth_hosts(self) -> set[str]:
        """Hosts that received an Authorization header."""
        return {r.url.host for r in self.requests if "authorization" in r.headers}


def job(job_id: int, name: str, conclusion: str = "success") -> dict:
    return {
        "id": job_id,
        "name": name,
        "status": "completed",
        "conclusion": conclusion,
        "started_at": "2026-01-01T00:00:02Z",
        "completed_at": "2026-01-01T00:00:09Z",
        "steps": [
            {"number": 1, "name": "Set up job", "status": "completed", "conclusion": "success"},
            {"number": 2, "name": "Run tests", "status": "completed", "conclusion": conclusion},
        ],
        "extra_field": json.dumps({"ignored": True}),
    }
