"""``qa-agent eval freeze|score`` end to end on synthetic files."""

import json
from pathlib import Path

import pytest
from eval_builders import b3_repeat, ci_baseline, label_rows, write_dataset, write_predictions

from qa_agent.cli import main
from qa_agent.eval.dataset import default_freeze_path


def _run(*argv: str) -> int:
    return main(["eval", *argv])


def _args(tmp_path: Path) -> tuple[Path, Path, Path]:
    labels, splits = write_dataset(tmp_path / "labels")
    preds = write_predictions(tmp_path / "preds.jsonl", ci_baseline() + b3_repeat())
    return labels, splits, preds


def _freeze(labels: Path, splits: Path, *extra: str) -> list[str]:
    """Freeze and return the hash arguments, as if copied from VERIFICATION.md."""
    assert _run("freeze", "--labels", str(labels), "--splits", str(splits), *extra) == 0
    record = json.loads(default_freeze_path(labels).read_text(encoding="utf-8"))
    return ["--labels-sha256", record["labels_sha256"], "--splits-sha256", record["splits_sha256"]]


def test_freeze_prints_hashes_and_score_writes_result(tmp_path: Path, capsys) -> None:
    labels, splits, preds = _args(tmp_path)
    hashes = _freeze(labels, splits)
    frozen = capsys.readouterr().out
    assert "labels sha256:" in frozen and "VERIFICATION.md" in frozen

    out = tmp_path / "out" / "test.json"
    argv = ["score", "--labels", str(labels), "--splits", str(splits), *hashes]
    argv += ["--predictions", str(preds), "--split", "test", "--out", str(out)]
    assert _run(*argv) == 0
    text = capsys.readouterr().out
    assert "B-CI" in text and "B3" in text and "false_pass=1" in text
    assert out.is_file()
    assert _run(*argv) == 0 and "unchanged" in capsys.readouterr().out  # AC-032 via the CLI


def test_ac031_score_after_label_change_is_refused_and_writes_nothing(
    tmp_path: Path, capsys
) -> None:
    labels, splits, preds = _args(tmp_path)
    hashes = _freeze(labels, splits)
    rows = label_rows()
    rows[2]["category"] = "TEST_DEFECT"
    write_dataset(tmp_path / "labels", rows)
    capsys.readouterr()

    out = tmp_path / "out.json"
    argv = ["score", "--labels", str(labels), "--splits", str(splits), *hashes]
    argv += ["--predictions", str(preds), "--split", "test", "--out", str(out)]
    assert _run(*argv) == 1
    assert "REFUSED" in capsys.readouterr().out and not out.exists()


def test_ac031_forced_refreeze_cannot_bless_changed_labels(tmp_path: Path, capsys) -> None:
    """Re-freezing with --force rewrites the freeze file, not the hashes in VERIFICATION.md."""
    labels, splits, preds = _args(tmp_path)
    recorded = _freeze(labels, splits)
    rows = label_rows()
    rows[2]["category"] = "TEST_DEFECT"
    write_dataset(tmp_path / "labels", rows)
    _freeze(labels, splits, "--force")
    capsys.readouterr()

    out = tmp_path / "out.json"
    argv = ["score", "--labels", str(labels), "--splits", str(splits), *recorded]
    argv += ["--predictions", str(preds), "--split", "test", "--out", str(out)]
    assert _run(*argv) == 1
    assert "REFUSED" in capsys.readouterr().out and not out.exists()


@pytest.mark.parametrize("drop", ["--labels-sha256", "--splits-sha256", "both"])
def test_score_without_recorded_hashes_is_a_usage_error(tmp_path: Path, capsys, drop: str) -> None:
    labels, splits, preds = _args(tmp_path)
    hashes = _freeze(labels, splits)  # a freeze file alone is not enough
    pairs = dict(zip(hashes[::2], hashes[1::2], strict=True))
    kept = [x for k, v in pairs.items() if drop not in (k, "both") for x in (k, v)]
    argv = ["score", "--labels", str(labels), "--splits", str(splits), *kept]
    argv += ["--predictions", str(preds), "--split", "test", "--out", str(tmp_path / "o.json")]
    with pytest.raises(SystemExit) as exc:
        _run(*argv)
    assert exc.value.code == 2 and not (tmp_path / "o.json").exists()
    capsys.readouterr()


def test_score_with_recorded_hashes_and_no_freeze_file(tmp_path: Path, capsys) -> None:
    labels, splits, preds = _args(tmp_path)
    hashes = _freeze(labels, splits)
    default_freeze_path(labels).unlink()
    capsys.readouterr()
    base = ["score", "--labels", str(labels), "--splits", str(splits)]
    base += ["--predictions", str(preds), "--split", "test", "--out", str(tmp_path / "o.json")]
    assert _run(*base, *hashes) == 0
    bad = [*base, "--labels-sha256", "f" * 64, "--splits-sha256", hashes[3]]
    assert _run(*bad) == 1


def test_unscorable_predictions_exit_1_and_unreadable_input_exit_2(tmp_path: Path, capsys) -> None:
    labels, splits, _ = _args(tmp_path)
    hashes = _freeze(labels, splits)
    short = write_predictions(tmp_path / "short.jsonl", b3_repeat()[:-1])
    base = ["score", "--labels", str(labels), "--splits", str(splits), "--split", "test", *hashes]
    assert _run(*base, "--predictions", str(short), "--out", str(tmp_path / "a.json")) == 1
    assert (
        _run(*base, "--predictions", str(tmp_path / "nope"), "--out", str(tmp_path / "b.json")) == 2
    )
    assert _run("freeze", "--labels", str(tmp_path / "nope"), "--splits", str(splits)) == 2
    capsys.readouterr()


def test_changed_result_needs_overwrite(tmp_path: Path, capsys) -> None:
    labels, splits, preds = _args(tmp_path)
    hashes = _freeze(labels, splits)
    out = tmp_path / "r.json"
    base = ["score", "--labels", str(labels), "--splits", str(splits), "--split", "test", *hashes]
    base += ["--out", str(out)]
    assert _run(*base, "--predictions", str(preds)) == 0
    changed = write_predictions(tmp_path / "p2.jsonl", b3_repeat(p3_category="PRODUCT_DEFECT"))
    assert _run(*base, "--predictions", str(changed)) == 1
    assert _run(*base, "--predictions", str(changed), "--overwrite") == 0
    capsys.readouterr()
