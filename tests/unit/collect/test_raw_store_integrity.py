"""RawStore read integrity tests (FU-016 / Q01a, BL-035, DEC-050)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from qa_agent.collect.raw_store import (
    MANIFEST_NAME,
    RawStore,
    RawStoreError,
    TamperedFileError,
    input_digest,
    render_manifest,
    sha256_bytes,
    verify_manifest,
)


def _store(tmp_path: Path, name: str = "store") -> RawStore:
    return RawStore(tmp_path / name)


def _make_dir_link(link: Path, target: Path) -> None:
    """Create a directory junction on Windows or a directory symlink on POSIX."""
    if sys.platform == "win32":
        proc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            pytest.skip(f"mklink /J unavailable: {proc.stderr.strip()}")
    else:
        os.symlink(target, link, target_is_directory=True)


def _try_symlink(link: Path, target: Path, *, is_dir: bool = False) -> None:
    try:
        os.symlink(target, link, target_is_directory=is_dir)
    except OSError as exc:
        pytest.skip(f"os.symlink unavailable on this host: {exc}")


# ------------------------------------------------------------------ normal reads & input_digest
def test_read_bytes_records_verified_digests_and_computes_input_digest(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many(
        {
            "runs/1/a.txt": b"alpha",
            "runs/1/b.txt": b"beta",
            "runs/2/other.txt": b"gamma",
        }
    )
    reader = RawStore(store.root)
    assert reader.read_digests() == {}
    assert reader.read_bytes("runs/1/b.txt") == b"beta"
    assert reader.read_bytes("runs/1/a.txt") == b"alpha"
    assert reader.read_bytes("runs/1/a.txt") == b"alpha"

    expected = {
        "runs/1/a.txt": sha256_bytes(b"alpha"),
        "runs/1/b.txt": sha256_bytes(b"beta"),
    }
    assert reader.read_digests() == expected
    assert "runs/2/other.txt" not in reader.read_digests()
    assert input_digest(reader.read_digests()) == sha256_bytes(
        render_manifest(expected).encode("utf-8")
    )


# ------------------------------------------------------------------ N4: unlisted file
def test_n4_read_bytes_refuses_file_not_in_manifest(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"aa"})
    extra = store.root / "runs/1/unlisted.txt"
    extra.write_bytes(b"sneaky")

    reader = RawStore(store.root)
    assert not reader.exists("runs/1/unlisted.txt")
    with pytest.raises(RawStoreError, match="not in manifest") as caught:
        reader.read_bytes("runs/1/unlisted.txt")
    assert caught.value.rel == "runs/1/unlisted.txt"
    assert reader.read_digests() == {}


# ------------------------------------------------------------------ N5: tampered / truncated file
@pytest.mark.parametrize(
    "tampered",
    [
        b"hello",  # truncated (size decreased)
        b"hello worlx",  # single byte flipped (same size)
        b"hello world!",  # appended (size increased)
        b"",  # emptied
    ],
)
def test_n5_read_bytes_refuses_tampered_or_truncated_file(tmp_path: Path, tampered: bytes) -> None:
    store = _store(tmp_path)
    rel = "runs/1/data.txt"
    store.put_many({rel: b"hello world"})
    (store.root / rel).write_bytes(tampered)

    reader = RawStore(store.root)
    with pytest.raises(TamperedFileError) as caught:
        reader.read_bytes(rel)
    assert caught.value.rel == rel
    assert reader.read_digests() == {}


# ------------------------------------------------------------------ N3: junction & symlink
def test_n3_intermediate_dir_link_inside_store_is_refused_even_with_matching_bytes(
    tmp_path: Path,
) -> None:
    """Internal junction/symlink pointing to another run inside the same store must fail."""
    store = _store(tmp_path)
    store.put_many(
        {
            "runs/1/artifacts/junit/a.xml": b"<ok/>",
            "runs/2/artifacts/junit/a.xml": b"<ok/>",
        }
    )
    shutil.rmtree(store.root / "runs/1/artifacts")
    _make_dir_link(store.root / "runs/1/artifacts", store.root / "runs/2/artifacts")

    reader = RawStore(store.root)
    with pytest.raises(TamperedFileError) as caught:
        reader.read_bytes("runs/1/artifacts/junit/a.xml")
    assert caught.value.rel == "runs/1/artifacts/junit/a.xml"
    with pytest.raises(TamperedFileError):
        reader.exists("runs/1/artifacts/junit/a.xml")

    report = verify_manifest(store.root)
    assert not report.ok
    assert "runs/1/artifacts/junit/a.xml" in report.mismatched


def test_n3_file_symlink_inside_store_is_refused(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"same", "runs/2/a.txt": b"same"})
    target = store.root / "runs/1/a.txt"
    target.unlink()
    _try_symlink(target, store.root / "runs/2/a.txt", is_dir=False)

    reader = RawStore(store.root)
    with pytest.raises(TamperedFileError) as caught:
        reader.read_bytes("runs/1/a.txt")
    assert caught.value.rel == "runs/1/a.txt"
    with pytest.raises(TamperedFileError):
        reader.exists("runs/1/a.txt")
    report = verify_manifest(store.root)
    assert not report.ok and "runs/1/a.txt" in report.mismatched


def test_n3_symlink_escaping_store_root_is_refused(tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"secret")
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"secret"})
    target = store.root / "runs/1/a.txt"
    target.unlink()
    _try_symlink(target, outside, is_dir=False)

    reader = RawStore(store.root)
    with pytest.raises(RawStoreError) as caught:
        reader.read_bytes("runs/1/a.txt")
    assert caught.value.rel == "runs/1/a.txt"


def test_store_opened_through_parent_link_still_reads_clean_files(tmp_path: Path) -> None:
    """A link above store root (e.g. symlinked temp dir) must not cause false rejections."""
    real_store = _store(tmp_path, "real-store")
    real_store.put_many({"runs/1/a.txt": b"clean"})
    alias = tmp_path / "alias-store"
    _make_dir_link(alias, real_store.root)

    reader = RawStore(alias)
    assert reader.read_bytes("runs/1/a.txt") == b"clean"
    assert verify_manifest(alias).ok


def test_n3_simulated_internal_resolution_redirect_is_refused(tmp_path: Path, monkeypatch) -> None:
    """Even without OS junction privileges, verify resolve() != root.resolve()/rel fails closed."""
    store = _store(tmp_path)
    store.put_many(
        {
            "runs/1/artifacts/junit/a.xml": b"<ok/>",
            "runs/2/artifacts/junit/a.xml": b"<ok/>",
        }
    )
    target = store.root / "runs/1/artifacts/junit/a.xml"
    redirected = (store.root / "runs/2/artifacts/junit/a.xml").resolve()
    orig_resolve = Path.resolve

    def fake_resolve(self: Path, strict: bool = False) -> Path:
        if self == target:
            return redirected
        return orig_resolve(self, strict=strict)

    monkeypatch.setattr(Path, "resolve", fake_resolve)
    reader = RawStore(store.root)
    with pytest.raises(TamperedFileError) as caught:
        reader.read_bytes("runs/1/artifacts/junit/a.xml")
    assert caught.value.rel == "runs/1/artifacts/junit/a.xml"
    with pytest.raises(TamperedFileError):
        reader.exists("runs/1/artifacts/junit/a.xml")
    report = verify_manifest(store.root)
    assert not report.ok and "runs/1/artifacts/junit/a.xml" in report.mismatched


# ------------------------------------------------------------------ Windows case behavior
def test_mixed_case_path_written_by_store_reads_ok_and_wrong_case_is_unlisted(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path)
    rel = "runs/1/artifacts/JUnit-Backend/PyTest.xml"
    store.put_many({rel: b"<testsuites/>"})

    reader = RawStore(store.root)
    assert reader.read_bytes(rel) == b"<testsuites/>"
    assert verify_manifest(store.root).ok
    with pytest.raises(RawStoreError, match="not in manifest"):
        reader.read_bytes(rel.lower())


# ------------------------------------------------------------------ N7: single-read TOCTOU proof
def test_n7_read_bytes_verifies_and_returns_the_exact_same_bytes_object(
    tmp_path: Path, monkeypatch
) -> None:
    store = _store(tmp_path)
    rel = "runs/1/a.txt"
    store.put_many({rel: b"original-evidence"})
    target = (store.root / rel).resolve()

    payload = b"original-evidence"
    calls = 0
    orig_read_bytes = Path.read_bytes

    def swap_after_first_read(self: Path) -> bytes:
        nonlocal calls
        if self.resolve() == target:
            calls += 1
            assert calls == 1, "read_bytes must read the file only once (TOCTOU)"
            # Mutate the file on disk immediately after reading; returned bytes must stay intact.
            self.write_bytes(b"TAMPERED-MID-READ")
            return payload
        return orig_read_bytes(self)

    reader = RawStore(store.root)
    monkeypatch.setattr(Path, "read_bytes", swap_after_first_read)
    got = reader.read_bytes(rel)
    assert got is payload
    assert calls == 1

    # A subsequent read sees the tampered bytes on disk and fails closed.
    monkeypatch.undo()
    with pytest.raises(TamperedFileError):
        RawStore(store.root).read_bytes(rel)


# ------------------------------------------------------------------ N8: malformed manifest
@pytest.mark.parametrize(
    "bad_manifest",
    [
        "not-a-valid-manifest-line\n",
        f"{'a' * 64} *../escape.txt\n",
        f"{'a' * 64} *runs/1/a.txt\n{'b' * 64} *runs/1/a.txt\n",
    ],
)
def test_n8_malformed_manifest_raises_raw_store_error(tmp_path: Path, bad_manifest: str) -> None:
    root = tmp_path / "broken"
    root.mkdir()
    (root / MANIFEST_NAME).write_text(bad_manifest, encoding="utf-8")
    with pytest.raises(RawStoreError) as caught:
        RawStore(root)
    assert caught.value.rel is None
