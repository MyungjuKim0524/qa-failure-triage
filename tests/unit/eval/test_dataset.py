"""AC-031: frozen labels. A changed label/split file must be refused."""

import json
from pathlib import Path

import pytest
from eval_builders import DEV_IDS, TEST_IDS, label_rows, write_dataset

from qa_agent.eval.dataset import (
    DatasetError,
    LabelFreezeError,
    default_freeze_path,
    freeze,
    load_dataset,
)


def test_freeze_then_load_roundtrip(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    record = freeze(labels, splits)
    ds = load_dataset(labels, splits)
    assert (ds.labels_sha256, ds.splits_sha256) == (record.labels_sha256, record.splits_sha256)
    assert [c.case_id for c in ds.cases("dev")] == DEV_IDS
    assert [c.case_id for c in ds.cases("test")] == TEST_IDS
    assert record.case_count == 8 and default_freeze_path(labels).is_file()


def test_ac031_changed_label_is_refused(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    freeze(labels, splits)
    rows = label_rows()
    rows[2]["category"] = "TEST_DEFECT"  # relabel p2 after the freeze
    write_dataset(tmp_path, rows)
    with pytest.raises(LabelFreezeError, match="labels file changed since freeze"):
        load_dataset(labels, splits)


def test_ac031_single_byte_change_is_refused(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    freeze(labels, splits)
    labels.write_bytes(labels.read_bytes().replace(b"synthetic/p1", b"synthetic/q1"))
    with pytest.raises(LabelFreezeError):
        load_dataset(labels, splits)


def test_ac031_changed_split_is_refused(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    freeze(labels, splits)
    obj = json.loads(splits.read_text(encoding="utf-8"))
    obj["dev"].append(obj["test"].pop(0))  # move a test case into dev
    splits.write_text(json.dumps(obj), encoding="utf-8")
    with pytest.raises(LabelFreezeError, match="splits file changed since freeze"):
        load_dataset(labels, splits)


def test_unfrozen_dataset_is_refused(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    with pytest.raises(LabelFreezeError, match="not frozen"):
        load_dataset(labels, splits)


def test_explicit_hashes_work_without_a_freeze_record(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    record = freeze(labels, splits)
    default_freeze_path(labels).unlink()
    ds = load_dataset(
        labels,
        splits,
        expected_labels_sha256=record.labels_sha256,
        expected_splits_sha256=record.splits_sha256,
    )
    assert len(ds.labels) == 8
    with pytest.raises(LabelFreezeError):
        load_dataset(
            labels, splits, expected_labels_sha256="0" * 64, expected_splits_sha256="0" * 64
        )


def test_explicit_hash_that_disagrees_with_the_record_is_refused(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    freeze(labels, splits)
    with pytest.raises(LabelFreezeError, match="disagrees"):
        load_dataset(labels, splits, expected_labels_sha256="a" * 64)


def test_malformed_expected_hash_is_refused(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    with pytest.raises(LabelFreezeError, match="64 lowercase hex"):
        load_dataset(labels, splits, expected_labels_sha256="ABC", expected_splits_sha256="ABC")


def test_hash_ignores_crlf_checkout(tmp_path: Path) -> None:
    """A Windows autocrlf checkout must not look like a label change."""
    labels, splits = write_dataset(tmp_path)
    freeze(labels, splits)
    labels.write_bytes(labels.read_bytes().replace(b"\n", b"\r\n"))
    splits.write_bytes(splits.read_bytes().replace(b"\n", b"\r\n"))
    assert len(load_dataset(labels, splits).labels) == 8


def test_refreezing_different_content_is_refused_unless_forced(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    first = freeze(labels, splits)
    assert freeze(labels, splits) == first  # same content: idempotent
    rows = label_rows()
    rows[0]["root_cause_files"] = ["src/other.py"]
    write_dataset(tmp_path, rows)
    with pytest.raises(LabelFreezeError, match="already records different hashes"):
        freeze(labels, splits)
    assert freeze(labels, splits, force=True).labels_sha256 != first.labels_sha256


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda r: r[0].update(category="TO_INVESTIGATE"), "invalid"),
        (lambda r: r[0].update(source="MAYBE"), "invalid"),
        (lambda r: r[0].update(surprise="x"), "invalid"),
        (lambda r: r[0].update(case_id="../x"), "invalid"),
        (lambda r: r[0].update(authored_by="NA"), "invalid"),  # INJ needs a designer
        (lambda r: r[-1].update(evidence_links=[]), "invalid"),  # REAL needs links
        (lambda r: r[-1].update(authored_by="OWNER"), "invalid"),  # REAL has NA
        (lambda r: r[1].update(case_id=r[0]["case_id"]), "duplicate case_id"),
    ],
)
def test_invalid_label_rows_are_rejected(tmp_path: Path, mutate, message: str) -> None:
    rows = label_rows()
    mutate(rows)
    labels, splits = write_dataset(tmp_path, rows)
    with pytest.raises(DatasetError, match=message):
        freeze(labels, splits)


def test_label_row_that_is_not_json_names_only_the_line(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    labels.write_text("{not json secret-ish text\n", encoding="utf-8")
    with pytest.raises(DatasetError) as exc:
        freeze(labels, splits)
    assert "line 1" in str(exc.value) and "secret-ish" not in str(exc.value)


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda s: s["dev"].append("zzz"), "unknown case_id"),
        (lambda s: s["dev"].append(s["test"][0]), "more than one split"),
        (lambda s: s["test"].remove("p2"), "without a split"),
        (
            lambda s: (s["test"].remove("r1"), s["dev"].append("r1")),
            "REAL cases must be in the test",
        ),
        (lambda s: s.pop("dev"), 'exactly "dev" and "test"'),
    ],
)
def test_invalid_splits_are_rejected(tmp_path: Path, mutate, message: str) -> None:
    labels, splits = write_dataset(tmp_path)
    obj = json.loads(splits.read_text(encoding="utf-8"))
    mutate(obj)
    splits.write_text(json.dumps(obj), encoding="utf-8")
    with pytest.raises(DatasetError, match=message):
        freeze(labels, splits)


def test_empty_label_file_is_rejected(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    labels.write_text("\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="no rows"):
        freeze(labels, splits)


def test_bom_is_refused_with_a_clear_message(tmp_path: Path) -> None:
    labels, splits = write_dataset(tmp_path)
    labels.write_bytes(b"\xef\xbb\xbf" + labels.read_bytes())
    with pytest.raises(DatasetError, match="UTF-8 BOM"):
        freeze(labels, splits)
