import io
import stat
import zipfile

import pytest
from fake_github import make_zip

from qa_agent.collect.safe_zip import UnsafeArchiveError, ZipLimits, extract_zip, safe_relpath


def _zip_with(name: str, data: bytes = b"x", *, mode: int | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        info = zipfile.ZipInfo(name)
        if mode is not None:
            info.external_attr = mode << 16
        zf.writestr(info, data)
    return buf.getvalue()


def test_extract_returns_member_bytes_unchanged() -> None:
    payload = {"a/b.xml": b"<x/>\r\n\x00\xff", "c.txt": b""}
    assert extract_zip(make_zip(payload)) == payload


@pytest.mark.parametrize(
    "name",
    ["../evil.txt", "a/../../evil", "/abs/path", "a//b", "C:/x", "a:stream", "x/./y", "CON"],
)
def test_unsafe_member_names_are_refused(name: str) -> None:
    with pytest.raises(UnsafeArchiveError):
        extract_zip(_zip_with(name))


def test_symlink_member_is_refused() -> None:
    data = _zip_with("link", b"/etc/passwd", mode=stat.S_IFLNK | 0o777)
    with pytest.raises(UnsafeArchiveError, match="non-regular"):
        extract_zip(data)


def test_not_a_zip_is_refused() -> None:
    with pytest.raises(UnsafeArchiveError):
        extract_zip(b"not a zip")


def test_member_count_limit() -> None:
    data = make_zip({f"f{i}": b"x" for i in range(5)})
    with pytest.raises(UnsafeArchiveError, match="too many"):
        extract_zip(data, limits=ZipLimits(max_members=4))


def test_member_size_limit_uses_real_decompressed_size() -> None:
    bomb = make_zip({"big.txt": b"0" * 100_000})  # tiny compressed, large expanded
    assert len(bomb) < 2000
    with pytest.raises(UnsafeArchiveError, match="too large|exceeds"):
        extract_zip(bomb, limits=ZipLimits(max_member_bytes=10_000))


def test_total_size_limit() -> None:
    data = make_zip({"a": b"1" * 600, "b": b"2" * 600})
    with pytest.raises(UnsafeArchiveError, match="total"):
        extract_zip(data, limits=ZipLimits(max_total_bytes=1000))


def test_case_insensitive_duplicates_are_refused() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("A.txt", b"1")
        zf.writestr("a.txt", b"2")
    with pytest.raises(UnsafeArchiveError, match="duplicate"):
        extract_zip(buf.getvalue())


def test_sanitize_mode_replaces_windows_invalid_characters_but_never_traversal() -> None:
    assert safe_relpath("Job/3_Run: tests?.txt", sanitize=True) == "Job/3_Run_ tests_.txt"
    with pytest.raises(UnsafeArchiveError):
        safe_relpath("../x", sanitize=True)
    with pytest.raises(UnsafeArchiveError):
        safe_relpath("/x", sanitize=True)


def test_backslash_traversal_in_stored_member_name_is_refused() -> None:
    # zipfile itself rewrites "\\" to "/" on Windows (both when writing and reading), so patch
    # the raw bytes (same length). Windows then sees "../x" (traversal), POSIX sees a backslash.
    raw = _zip_with("../x").replace(b"../x", b"..\\x")
    assert b"..\\x" in raw
    with pytest.raises(UnsafeArchiveError):
        extract_zip(raw)
