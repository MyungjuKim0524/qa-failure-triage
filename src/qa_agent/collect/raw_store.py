"""RawStore: immutable raw evidence files plus a sha256 manifest, and manifest verification.

Layout (same shape as the frozen ``evidence-archive/``)::

    <root>/MANIFEST.sha256        ``<sha256> *<relative path>`` lines, sorted by path
    <root>/runs/<run_id>/...      evidence files

Rules
- An existing path is never overwritten (AC-002): identical content is a no-op, different
  content is an error. Only paths explicitly passed as ``replaceable`` (the derived
  ``collection.json`` index) may be replaced.
- Manifest entries are recorded at write time. They are never recomputed from files on disk,
  so a tampered file cannot be blessed by a later write (AC-004).
- A batch is checked completely before the first byte is written (no partial state).
"""

from __future__ import annotations

import hashlib
import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from qa_agent.collect.safe_zip import UnsafeArchiveError, safe_relpath

MANIFEST_NAME = "MANIFEST.sha256"
RUNS_DIR = "runs"
_MANIFEST_LINE = re.compile(r"^([0-9a-f]{64}) \*(.+)$")
_CHUNK = 1024 * 1024


class RawStoreError(Exception):
    """Base error for RawStore."""

    def __init__(self, message: str, *, rel: str | None = None) -> None:
        super().__init__(message)
        self.rel = rel


class ImmutableConflictError(RawStoreError):
    """A different content was offered for a path that already holds evidence."""


class TamperedFileError(RawStoreError):
    """A stored file no longer matches its manifest entry."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(_CHUNK):
            h.update(chunk)
    return h.hexdigest()


def parse_manifest(text: str) -> tuple[dict[str, str], list[str]]:
    """Return ``({path: sha256}, malformed_lines)``."""
    entries: dict[str, str] = {}
    malformed: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        m = _MANIFEST_LINE.match(line)
        if m is None:
            malformed.append(f"line {lineno}")
            continue
        digest, rel = m.groups()
        try:
            safe_relpath(rel)
        except UnsafeArchiveError:
            malformed.append(f"line {lineno}: unsafe path")
            continue
        if rel in entries:
            malformed.append(f"line {lineno}: duplicate path")
            continue
        entries[rel] = digest
    return entries, malformed


def render_manifest(entries: Mapping[str, str]) -> str:
    return "".join(f"{entries[p]} *{p}\n" for p in sorted(entries))


def input_digest(read_digests: Mapping[str, str]) -> str:
    """SHA-256 of the sorted ``<sha256> *<rel>`` lines actually read from a store."""
    return sha256_bytes(render_manifest(read_digests).encode("utf-8"))


def _has_link(root: Path, rel: str) -> bool:
    """True when any path component of ``rel`` under ``root`` is a symlink or junction."""
    cur = root
    for part in Path(rel).parts:
        cur = cur / part
        if cur.is_symlink() or (hasattr(cur, "is_junction") and cur.is_junction()):
            return True
    return False


@dataclass
class VerifyReport:
    checked: int = 0
    mismatched: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    unlisted: list[str] = field(default_factory=list)
    malformed: list[str] = field(default_factory=list)
    strict: bool = False

    @property
    def ok(self) -> bool:
        """Changed, missing or malformed entries always fail; unlisted files only if strict.

        The frozen backup has files its manifest never covered (``artifacts.log``), so a
        pristine backup must verify OK by default.
        """
        bad = self.mismatched or self.missing or self.malformed
        return not (bad or (self.strict and self.unlisted))


def verify_manifest(root: Path, *, strict: bool = False) -> VerifyReport:
    """Verify every manifest entry and list files under ``runs/`` that are not covered.

    Reads only. Raises ``FileNotFoundError`` if the manifest itself is absent.
    """
    manifest_path = root / MANIFEST_NAME
    text = manifest_path.read_text(encoding="utf-8")
    entries, malformed = parse_manifest(text)
    report = VerifyReport(malformed=malformed, strict=strict)
    root_resolved = root.resolve()
    for rel, expected in sorted(entries.items()):
        path = root / rel
        report.checked += 1
        try:
            actual = path.resolve()
        except (OSError, RuntimeError):
            report.mismatched.append(rel)
            continue
        if (
            _has_link(root, rel)
            or not actual.is_relative_to(root_resolved)
            or actual != root_resolved / rel
        ):
            report.mismatched.append(rel)
        elif not path.is_file():
            report.missing.append(rel)
        elif sha256_file(path) != expected:
            report.mismatched.append(rel)
    runs = root / RUNS_DIR
    if runs.is_dir():
        for path in sorted(runs.rglob("*")):
            if path.is_file() or path.is_symlink():
                rel = path.relative_to(root).as_posix()
                if rel not in entries:
                    report.unlisted.append(rel)
    return report


@dataclass(frozen=True)
class WriteResult:
    created: list[str]
    unchanged: list[str]
    replaced: list[str]


class RawStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._manifest_path = root / MANIFEST_NAME
        self._entries: dict[str, str] = {}
        self._read_digests: dict[str, str] = {}
        if self._manifest_path.is_file():
            entries, malformed = parse_manifest(self._manifest_path.read_text(encoding="utf-8"))
            if malformed:
                raise RawStoreError(f"malformed manifest: {malformed[:3]}")
            self._entries = entries

    # ------------------------------------------------------------------ reads
    def entries(self) -> dict[str, str]:
        return dict(self._entries)

    def read_digests(self) -> dict[str, str]:
        """Manifest-verified ``{rel: sha256}`` read through ``read_bytes`` on this instance."""
        return dict(self._read_digests)

    def exists(self, rel: str) -> bool:
        return rel in self._entries and self._path(rel).is_file()

    def read_bytes(self, rel: str) -> bytes:
        path = self._path(rel)
        expected = self._entries.get(rel)
        if expected is None:
            raise RawStoreError(f"not in manifest: {rel}", rel=rel)
        data = path.read_bytes()
        if sha256_bytes(data) != expected:
            raise TamperedFileError(f"stored file differs from manifest: {rel}", rel=rel)
        self._read_digests[rel] = expected
        return data

    def list_prefix(self, prefix: str) -> list[str]:
        return sorted(p for p in self._entries if p.startswith(prefix))

    # ----------------------------------------------------------------- writes
    def put_many(
        self, files: Mapping[str, bytes], *, replaceable: Iterable[str] = ()
    ) -> WriteResult:
        """Store ``files`` atomically per batch: validate everything, then write."""
        replace_ok = set(replaceable)
        self._check_case_collisions(files)
        plan: list[tuple[str, bytes, str, str]] = []  # (rel, data, digest, action)
        for rel, data in sorted(files.items()):
            safe_relpath(rel)
            digest = sha256_bytes(data)
            plan.append((rel, data, digest, self._decide(rel, digest, rel in replace_ok)))

        created: list[str] = []
        unchanged: list[str] = []
        replaced: list[str] = []
        for rel, data, digest, action in plan:
            if action == "unchanged":
                unchanged.append(rel)
                continue
            if action == "adopt":  # file on disk equals content but manifest lacks the entry
                self._entries[rel] = digest
                created.append(rel)
                continue
            self._write_file(self._path(rel), data)
            self._entries[rel] = digest
            (replaced if action == "replace" else created).append(rel)
        if created or replaced:
            self._save_manifest()
        return WriteResult(created=created, unchanged=unchanged, replaced=replaced)

    def _check_case_collisions(self, files: Mapping[str, bytes]) -> None:
        """Refuse paths differing only by case; Windows/macOS treat them as one file (FU-003)."""
        seen: dict[str, str] = {}
        for rel in self._entries:
            seen.setdefault(rel.lower(), rel)
        for rel in sorted(files):
            other = seen.setdefault(rel.lower(), rel)
            if other != rel:
                raise ImmutableConflictError(f"paths differ only by case: {other!r} vs {rel!r}")

    def _decide(self, rel: str, digest: str, replaceable: bool) -> str:
        path = self._path(rel)
        recorded = self._entries.get(rel)
        if path.is_symlink():
            raise TamperedFileError(f"symlink in store: {rel}")
        on_disk = path.is_file()
        if recorded is not None:
            if not on_disk:
                raise TamperedFileError(f"recorded file is missing: {rel}")
            if sha256_file(path) != recorded:
                raise TamperedFileError(f"stored file differs from manifest: {rel}")
            if recorded == digest:
                return "unchanged"
            if replaceable:
                return "replace"
            raise ImmutableConflictError(f"different content for existing path: {rel}")
        if on_disk:  # unrecorded leftover (e.g. crash before manifest save)
            if sha256_file(path) == digest:
                return "adopt"
            if replaceable:
                return "replace"
            raise ImmutableConflictError(f"unrecorded file with different content: {rel}")
        return "create"

    def _path(self, rel: str) -> Path:
        safe_relpath(rel)
        path = self.root / rel
        root_resolved = self.root.resolve()
        expected = root_resolved / rel
        try:
            actual = path.resolve()
        except (OSError, RuntimeError):
            raise TamperedFileError(f"link in store: {rel}", rel=rel) from None
        if not actual.is_relative_to(root_resolved):
            raise RawStoreError(f"path escapes store root: {rel}", rel=rel)
        if _has_link(self.root, rel) or actual != expected:
            raise TamperedFileError(f"link in store: {rel}", rel=rel)
        return path

    @staticmethod
    def _write_file(path: Path, data: bytes) -> None:
        """Write via temp file + rename. Callers have already ruled out unsafe overwrites."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)

    def _save_manifest(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        tmp = self._manifest_path.with_name(MANIFEST_NAME + ".tmp")
        tmp.write_bytes(render_manifest(self._entries).encode("utf-8"))
        os.replace(tmp, self._manifest_path)
