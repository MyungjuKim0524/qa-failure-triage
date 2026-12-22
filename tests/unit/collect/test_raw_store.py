from pathlib import Path

import pytest

from qa_agent.collect.raw_store import (
    MANIFEST_NAME,
    ImmutableConflictError,
    RawStore,
    TamperedFileError,
    parse_manifest,
    sha256_bytes,
    verify_manifest,
)


def _store(tmp_path: Path) -> RawStore:
    return RawStore(tmp_path / "store")


def test_put_writes_files_and_sorted_sha256sum_manifest(tmp_path: Path) -> None:
    store = _store(tmp_path)
    result = store.put_many({"runs/2/b.txt": b"bb", "runs/1/a.txt": b"aa"})
    assert sorted(result.created) == ["runs/1/a.txt", "runs/2/b.txt"]
    manifest = (store.root / MANIFEST_NAME).read_text(encoding="utf-8")
    assert manifest == (
        f"{sha256_bytes(b'aa')} *runs/1/a.txt\n{sha256_bytes(b'bb')} *runs/2/b.txt\n"
    )
    assert (store.root / "runs/1/a.txt").read_bytes() == b"aa"


def test_same_content_is_a_noop_and_manifest_is_stable(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"aa"})
    before = (store.root / MANIFEST_NAME).read_bytes()
    again = RawStore(store.root).put_many({"runs/1/a.txt": b"aa"})
    assert again.created == [] and again.unchanged == ["runs/1/a.txt"]
    assert (store.root / MANIFEST_NAME).read_bytes() == before


def test_different_content_for_existing_path_is_refused_and_original_kept(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"aa"})
    with pytest.raises(ImmutableConflictError):
        store.put_many({"runs/1/a.txt": b"CHANGED"})
    assert (store.root / "runs/1/a.txt").read_bytes() == b"aa"


def test_conflict_in_batch_writes_nothing(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"aa"})
    with pytest.raises(ImmutableConflictError):
        store.put_many({"runs/1/new.txt": b"n", "runs/1/a.txt": b"X"})
    assert not (store.root / "runs/1/new.txt").exists()
    assert "runs/1/new.txt" not in RawStore(store.root).entries()


def test_replaceable_path_can_change(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/collection.json": b"v1"}, replaceable=["runs/1/collection.json"])
    result = store.put_many(
        {"runs/1/collection.json": b"v2"}, replaceable=["runs/1/collection.json"]
    )
    assert result.replaced == ["runs/1/collection.json"]
    assert verify_manifest(store.root).ok


def test_tampered_file_is_not_blessed_by_a_later_write(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"aa"})
    (store.root / "runs/1/a.txt").write_bytes(b"ab")
    with pytest.raises(TamperedFileError):
        RawStore(store.root).put_many({"runs/1/a.txt": b"aa"})
    assert not verify_manifest(store.root).ok


@pytest.mark.parametrize("rel", ["../x", "/abs", "runs/../../x", "runs\\x"])
def test_unsafe_paths_are_refused(tmp_path: Path, rel: str) -> None:
    with pytest.raises(ValueError):
        _store(tmp_path).put_many({rel: b"x"})


# ---- AC-004: verify detects a single changed byte
def test_verify_ok_on_clean_store(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"aa", "runs/1/b.txt": b"bb"})
    report = verify_manifest(store.root)
    assert report.ok and report.checked == 2


def test_verify_reports_one_flipped_byte(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"aaaa", "runs/1/b.txt": b"bbbb"})
    target = store.root / "runs/1/b.txt"
    data = bytearray(target.read_bytes())
    data[2] ^= 0x01
    target.write_bytes(bytes(data))
    report = verify_manifest(store.root)
    assert report.mismatched == ["runs/1/b.txt"] and not report.ok


def test_verify_reports_missing_and_unlisted_files(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"aa", "runs/1/b.txt": b"bb"})
    (store.root / "runs/1/a.txt").unlink()
    (store.root / "runs/1/extra.txt").write_bytes(b"?")
    report = verify_manifest(store.root, strict=True)
    assert report.missing == ["runs/1/a.txt"]
    assert report.unlisted == ["runs/1/extra.txt"]
    only_extra = tmp_path / "other"
    other = RawStore(only_extra)
    other.put_many({"runs/1/a.txt": b"aa"})
    (only_extra / "runs/1/extra.txt").write_bytes(b"?")
    assert verify_manifest(only_extra).ok  # default: warning only
    assert not verify_manifest(only_extra, strict=True).ok


def test_parse_manifest_flags_malformed_and_unsafe_lines() -> None:
    good = "a" * 64
    entries, bad = parse_manifest(f"{good} *runs/1/a\nnot a line\n{good} *../evil\n")
    assert list(entries) == ["runs/1/a"] and len(bad) == 2


# ---- FU-003: paths that differ only by case collide on Windows/macOS


def test_case_only_difference_in_one_batch_is_refused_and_nothing_written(tmp_path: Path) -> None:
    store = _store(tmp_path)
    with pytest.raises(ImmutableConflictError, match="only by case"):
        store.put_many({"runs/1/artifacts/Junit/a.xml": b"1", "runs/1/artifacts/junit/a.xml": b"2"})
    assert store.entries() == {} and not (store.root / "runs").exists()


def test_case_only_difference_from_an_existing_entry_is_refused(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/artifacts/junit/a.xml": b"1"})
    with pytest.raises(ImmutableConflictError, match="only by case"):
        store.put_many({"runs/1/artifacts/JUNIT/a.xml": b"2"})
    assert store.read_bytes("runs/1/artifacts/junit/a.xml") == b"1"
    assert list(store.entries()) == ["runs/1/artifacts/junit/a.xml"]
    assert verify_manifest(store.root).ok


def test_same_path_again_is_still_a_noop_not_a_case_collision(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put_many({"runs/1/a.txt": b"1"})
    assert store.put_many({"runs/1/a.txt": b"1"}).unchanged == ["runs/1/a.txt"]
