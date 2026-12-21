"""Safe extraction of untrusted zip archives (GitHub artifacts and log bundles).

Everything inside a downloaded zip is untrusted input (S4): member names, sizes and
types. Extraction happens fully in memory and returns ``{relative_path: bytes}``; nothing
is written to disk here, so a rejected archive leaves no partial state.
"""

from __future__ import annotations

import io
import re
import stat
import zipfile
from dataclasses import dataclass

_WINDOWS_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)
_INVALID_CHARS = re.compile(r'[<>:"|?*\\\x00-\x1f]')
_MAX_SEGMENT = 200
_MAX_PATH = 400


class UnsafeArchiveError(ValueError):
    """An archive or member name violates a safety limit and the whole archive is refused."""


@dataclass(frozen=True)
class ZipLimits:
    max_members: int = 2000
    max_member_bytes: int = 50 * 1024 * 1024
    max_total_bytes: int = 200 * 1024 * 1024


def safe_relpath(name: str, *, sanitize: bool = False) -> str:
    """Validate (or, with ``sanitize``, normalise) a relative path with ``/`` separators.

    Traversal (``..``, ``.``, empty segments, absolute paths) is always an error. Characters
    that are invalid on Windows are an error in strict mode and replaced by ``_`` in
    ``sanitize`` mode (used for log member names derived from free-text step names).
    """
    if not name or "\x00" in name:
        raise UnsafeArchiveError("empty or NUL-containing path")
    if not sanitize and "\\" in name:
        raise UnsafeArchiveError(f"backslash in path: {name!r}")
    normalized = name.replace("\\", "/") if sanitize else name
    segments = normalized.split("/")
    out: list[str] = []
    for seg in segments:
        if seg in ("", ".", ".."):
            raise UnsafeArchiveError(f"unsafe path segment in {name!r}")
        if _INVALID_CHARS.search(seg):
            if not sanitize:
                raise UnsafeArchiveError(f"invalid character in path: {name!r}")
            seg = _INVALID_CHARS.sub("_", seg)
        if seg != seg.rstrip(" ."):
            if not sanitize:
                raise UnsafeArchiveError(f"trailing dot or space in path: {name!r}")
            seg = seg.rstrip(" .") + "_"
        if seg.split(".")[0].upper() in _WINDOWS_RESERVED:
            if not sanitize:
                raise UnsafeArchiveError(f"reserved device name in path: {name!r}")
            seg = "_" + seg
        if len(seg) > _MAX_SEGMENT:
            raise UnsafeArchiveError(f"path segment too long in {name!r}")
        out.append(seg)
    result = "/".join(out)
    if len(result) > _MAX_PATH:
        raise UnsafeArchiveError("path too long")
    return result


def extract_zip(
    data: bytes, *, limits: ZipLimits | None = None, sanitize_names: bool = False
) -> dict[str, bytes]:
    """Extract ``data`` in memory, enforcing member, size and name limits."""
    lim = limits or ZipLimits()
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UnsafeArchiveError("not a valid zip archive") from exc
    out: dict[str, bytes] = {}
    seen_lower: set[str] = set()
    total = 0
    with zf:
        infos = zf.infolist()
        if len(infos) > lim.max_members:
            raise UnsafeArchiveError(f"too many members ({len(infos)} > {lim.max_members})")
        for info in infos:
            if info.is_dir():
                continue
            kind = stat.S_IFMT(info.external_attr >> 16)  # 0 when the zip stores no type bits
            if kind and kind != stat.S_IFREG:
                raise UnsafeArchiveError(f"non-regular member refused: {info.filename!r}")
            if info.flag_bits & 0x1:
                raise UnsafeArchiveError(f"encrypted member refused: {info.filename!r}")
            rel = safe_relpath(info.filename, sanitize=sanitize_names)
            if rel.lower() in seen_lower:
                raise UnsafeArchiveError(f"duplicate member path: {rel!r}")
            seen_lower.add(rel.lower())
            if info.file_size > lim.max_member_bytes:
                raise UnsafeArchiveError(f"member too large: {rel!r}")
            try:
                with zf.open(info) as fh:
                    # header sizes can lie; bound the real decompressed length
                    content = fh.read(lim.max_member_bytes + 1)
            except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError) as exc:
                raise UnsafeArchiveError(f"unreadable member {rel!r}") from exc
            if len(content) > lim.max_member_bytes:
                raise UnsafeArchiveError(f"member exceeds size limit: {rel!r}")
            total += len(content)
            if total > lim.max_total_bytes:
                raise UnsafeArchiveError("archive exceeds total size limit")
            out[rel] = content
    return out
