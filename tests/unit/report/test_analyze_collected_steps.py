"""``qa-agent analyze`` on a collected RawStore run: per-step log files (FU-012, REV-033 위험 1).

A run collected from GitHub has no combined log (``log-attempt<n>.txt``) but GitHub's log zip
members ``logs/attempt-<n>/<job>/<number>_<step>.txt``. They must give the Classifier and the
PackBuilder what the combined log gives. Every name and line here is synthetic; no network.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import run_folders as rf

from qa_agent.collect.collector import INDEX_NAME, read_index, render_index
from qa_agent.collect.importer import import_backup
from qa_agent.collect.raw_store import RawStore
from qa_agent.evidence.step_logs import HEAD_LINES, MAX_LINE_CHARS, MAX_LINES_PER_STEP
from qa_agent.llm import FakeProvider
from qa_agent.report.cli import AnalyzeError, _job_folder, _load_run, analyze_run, fake_answer
from qa_agent.rules.classify import DecidedBy

ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "config" / "policy.academy.toml"
SANITIZER = ROOT / "config" / "sanitizer.toml"
TS = "2026-01-01T00:00:05.0000000Z"
FAILED_STEP = ("Backend", "Run integration tests")  # step 3; the pytest-postgres test step
NO_CASES = b'<?xml version="1.0" encoding="UTF-8"?><testsuites tests="0"></testsuites>'
ENV_LINE = "server did not become ready in 60s"


def _spec() -> rf.RunSpec:
    """Backend fails in its test step with no failed case: a step cluster that only its log
    can decide (environment signature) and that otherwise goes to the LLM stage."""
    return rf.RunSpec(raw_files={"pytest-postgres.xml": NO_CASES})


def _step_file(*texts: str) -> bytes:
    return ("\ufeff" + "".join(f"{TS} {t}\n" for t in texts)).encode("utf-8")


def _combined(steps: dict[tuple[str, str], list[str]]) -> bytes:
    return "".join(
        f"{job}\t{step}\t{TS} {t}\n" for (job, step), texts in steps.items() for t in texts
    ).encode("utf-8")


def _store_run(
    tmp_path: Path,
    name: str,
    *,
    combined: bytes | None = None,
    log_files: dict[str, bytes] | None = None,
    jobs: dict[str, str] | None = None,
    spec: rf.RunSpec | None = None,
) -> Path:
    """A RawStore run made from a synthetic backup run.

    ``combined`` set: the run keeps a combined log (``source=backup`` shape). Otherwise it has
    the collected shape: ``source=github`` and the files of ``log_files`` under
    ``logs/attempt-1/``. ``jobs`` renames jobs in the index (old -> new).
    """
    backup = rf.make_backup(tmp_path / f"{name}-backup", spec or _spec())
    imported = RawStore(tmp_path / f"{name}-import")
    import_backup(backup.parent.parent, imported, run_ids=[rf.RUN_ID])
    prefix = f"runs/{rf.RUN_ID}"
    index = read_index(imported, rf.RUN_ID)
    if jobs:
        for job in index.attempts[0].jobs:
            job.name = jobs.get(job.name, job.name)
    files = {
        rel: imported.read_bytes(rel)
        for rel in imported.list_prefix(f"{prefix}/")
        if rel not in {f"{prefix}/{INDEX_NAME}", f"{prefix}/log-attempt1.txt"}
    }
    if combined is not None:
        files[f"{prefix}/log-attempt1.txt"] = combined
    else:
        index = index.model_copy(update={"source": "github", "log_attempts": [1]})
        for rel, data in (log_files or {}).items():
            files[f"{prefix}/logs/attempt-1/{rel}"] = data
    files[f"{prefix}/{INDEX_NAME}"] = render_index(index)
    store_root = tmp_path / f"{name}-store"
    RawStore(store_root).put_many(files)
    return store_root / "runs" / str(rf.RUN_ID)


def _analyze(run_dir: Path, out: Path, *, llm: str = "none"):
    return analyze_run(
        run_dir,
        out,
        llm=llm,
        provider=FakeProvider(fake_answer) if llm == "fake" else None,
        policy_path=POLICY,
        sanitizer_config=SANITIZER,
        environ={},
        clock=lambda: "2026-01-01T00:00:00+00:00",
    )


def _step_cluster(result):
    (cluster,) = [c for c in result.classification.clusters if c.test_key.startswith("step::")]
    assert cluster.test_key == f"step::{FAILED_STEP[0]}::{FAILED_STEP[1]}"
    return cluster


# Synthetic step output: the echoed command holds the signature words, the output may not.
ECHO = ["##[group]Run ./wait-for-db.sh", f'echo "::error::{ENV_LINE}"', "##[endgroup]"]


def _same_as_combined(tmp_path: Path, output: list[str], llm: str = "none"):
    steps = {("Backend", "Set up job"): ["runner ready"], FAILED_STEP: [*ECHO, *output]}
    files = {
        "Backend/1_Set up job.txt": _step_file("runner ready"),
        "Backend/3_Run integration tests.txt": _step_file(*ECHO, *output),
    }
    combined = _store_run(tmp_path, "combined", combined=_combined(steps))
    collected = _store_run(tmp_path, "collected", log_files=files)
    a = _analyze(combined, tmp_path / "out-combined", llm=llm)
    b = _analyze(collected, tmp_path / "out-collected", llm=llm)
    return a, b


def test_an_environment_signature_in_a_step_file_is_classified_as_in_the_combined_log(
    tmp_path: Path,
) -> None:
    a, b = _same_as_combined(tmp_path, [ENV_LINE, "##[error]Process completed with exit code 1."])
    assert b.summary["notes"] == a.summary["notes"] == []
    assert b.judged == a.judged
    assert b.classification == a.classification
    cluster = _step_cluster(b)
    assert cluster.decided_by is DecidedBy.RULE
    assert cluster.rule is not None and cluster.category is not None
    assert b.report_path.read_bytes() == a.report_path.read_bytes()


def test_without_the_step_files_the_same_run_has_no_log_rule(tmp_path: Path) -> None:
    """The control: the rule above comes from the step file, not from the position rule."""
    run_dir = _store_run(tmp_path, "nolog", log_files={})
    result = _analyze(run_dir, tmp_path / "out")
    assert result.summary["notes"] == ["step_logs_unavailable"]
    assert _step_cluster(result).decided_by is DecidedBy.NONE


def test_the_echoed_command_in_a_step_file_is_not_read(tmp_path: Path) -> None:
    a, b = _same_as_combined(tmp_path, ["##[error]Process completed with exit code 1."], "fake")
    assert b.classification == a.classification
    cluster = _step_cluster(b)
    assert cluster.decided_by is DecidedBy.NONE  # the echo alone is no signature
    pack_a, pack_b = a.packs[cluster.cluster_key].pack, b.packs[cluster.cluster_key].pack
    assert pack_b == pack_a
    logs = [e for e in pack_b.evidence if e.kind.value == "log_excerpt"]
    assert len(logs) == 1 and "exit code 1" in logs[0].text
    assert ENV_LINE not in logs[0].text and "wait-for-db" not in logs[0].text
    assert b.report_path.read_bytes() == a.report_path.read_bytes()


def test_step_file_lines_are_bounded(tmp_path: Path) -> None:
    many = [f"line {i}" for i in range(MAX_LINES_PER_STEP + 25)]
    run_dir = _store_run(
        tmp_path,
        "big",
        log_files={"Backend/3_Run integration tests.txt": _step_file("z" * 5000, *many)},
    )
    loaded = _load_run(run_dir, tmp_path / "work")
    lines = loaded.step_logs[FAILED_STEP]
    assert len(lines) == MAX_LINES_PER_STEP
    assert len(lines[0]) == MAX_LINE_CHARS
    # Head and tail with original numbers (FU-013, DEC-044): the long line is #1, "line i" #i+2.
    assert lines[HEAD_LINES - 1] == f"line {HEAD_LINES - 2}"
    assert lines[-1] == f"line {MAX_LINES_PER_STEP + 24}"
    assert lines.numbers[HEAD_LINES - 1 : HEAD_LINES + 1] == (HEAD_LINES, HEAD_LINES + 27)
    assert lines.numbers[-1] == MAX_LINES_PER_STEP + 26


# ------------------------------------------------ FU-013: the tail of a long step, both formats
def test_a_signature_at_the_end_of_a_long_step_is_read_in_both_formats(tmp_path: Path) -> None:
    output = [f"progress {i}" for i in range(1, 3000)] + [ENV_LINE, "##[error]exit code 1"]
    a, b = _same_as_combined(tmp_path, output)
    assert b.classification == a.classification
    cluster = _step_cluster(b)
    assert cluster.decided_by is DecidedBy.RULE and cluster.rule is not None


def test_a_long_step_pack_window_is_its_real_end_with_original_numbers(tmp_path: Path) -> None:
    output = [f"progress {i}" for i in range(1, 3000)] + ["##[error]exit code 1"]  # 3000 lines
    a, b = _same_as_combined(tmp_path, output, "fake")
    cluster = _step_cluster(b)
    assert cluster.decided_by is DecidedBy.NONE
    pack_a, pack_b = a.packs[cluster.cluster_key].pack, b.packs[cluster.cluster_key].pack
    assert pack_b == pack_a
    (log,) = [e for e in pack_b.evidence if e.kind.value == "log_excerpt"]
    assert log.source == f"log:{FAILED_STEP[0]}/{FAILED_STEP[1]}#L2971-L3000"
    assert log.text.splitlines()[0] == "progress 2971"
    assert log.text.splitlines()[-1] == "##[error]exit code 1"
    assert b.report_path.read_bytes() == a.report_path.read_bytes()


def test_files_the_index_does_not_name_are_not_read(tmp_path: Path, monkeypatch) -> None:
    signature = _step_file(ENV_LINE)
    files = {
        "Backend/3_Run integration tests.txt": _step_file("##[error]exit code 1"),
        "Backend/system.txt": signature,  # runner system log
        "2_Backend.txt": signature,  # per-job file at the top of the bundle
        "Backend/9_Not a step of this job.txt": signature,  # number not in the index
        "Backend/03_Run integration tests.txt": signature,  # not GitHub's number form
        "Backend/3_Run integration tests.log": signature,  # not a .txt member
        "Backend/3_Run integration tests.txt.bak": signature,  # .txt is not the end of the name
        "Backend/1_Set up job.txt.bak": signature,  # the same for a step with no .txt file
        "Backend/nested/3_Run integration tests.txt": signature,  # deeper than the job folder
        "Backend/2_Run unit tests/inner.txt": signature,  # a step-numbered folder, not a file
        "Unknown job/3_Run integration tests.txt": signature,  # job not in the index
    }
    run_dir = _store_run(tmp_path, "extra", log_files=files)
    read: list[str] = []
    original = RawStore.read_bytes

    def spy(self: RawStore, rel: str) -> bytes:
        read.append(rel)
        return original(self, rel)

    monkeypatch.setattr(RawStore, "read_bytes", spy)
    loaded = _load_run(run_dir, tmp_path / "work")
    logs_read = [r for r in read if "/logs/" in r]
    assert logs_read == [f"runs/{rf.RUN_ID}/logs/attempt-1/Backend/3_Run integration tests.txt"]
    assert dict(loaded.step_logs) == {FAILED_STEP: ("##[error]exit code 1",)}
    assert loaded.notes == ()


def test_of_two_files_with_one_step_number_the_first_in_name_order_is_read(
    tmp_path: Path,
) -> None:
    """Not expected from GitHub; the choice is fixed so the result is reproducible (as B2)."""
    files = {
        "Backend/3_Run integration tests.txt": _step_file("first"),
        "Backend/3_Run integration tests (2).txt": _step_file("second"),
    }
    loaded = _load_run(_store_run(tmp_path, "dup", log_files=files), tmp_path / "work")
    assert loaded.step_logs[FAILED_STEP] == ("second",)  # " (2)" sorts before ".txt"


def test_a_bundle_with_no_indexed_step_file_is_step_logs_unavailable(tmp_path: Path) -> None:
    files = {"Backend/system.txt": _step_file("x"), "0_Backend.txt": _step_file("y")}
    loaded = _load_run(_store_run(tmp_path, "sys", log_files=files), tmp_path / "work")
    assert loaded.notes == ("step_logs_unavailable",)
    assert dict(loaded.step_logs) == {}


def test_a_step_file_that_printed_nothing_still_counts_as_available(tmp_path: Path) -> None:
    files = {"Backend/3_Run integration tests.txt": _step_file(*ECHO)}
    loaded = _load_run(_store_run(tmp_path, "echo", log_files=files), tmp_path / "work")
    assert loaded.notes == ()
    assert dict(loaded.step_logs) == {}


@pytest.mark.parametrize("name", ["..", ".", "../Backend", "Backend/..", "x/y", "a\\b", ""])
def test_a_job_name_that_is_a_path_has_no_log_folder(name: str) -> None:
    assert _job_folder(name) is None


def test_a_job_folder_uses_the_collector_name_rules() -> None:
    assert _job_folder("Backend") == "Backend"
    assert _job_folder("build (3.12)") == "build (3.12)"
    assert _job_folder('lint: "web"') == "lint_ _web_"
    assert _job_folder("trailing.") == "trailing_"


def test_a_job_named_like_a_path_is_not_read(tmp_path: Path, monkeypatch) -> None:
    """An index job ``Backend/nested`` must not reach the file under that path."""
    files = {
        "Backend/nested/3_Run integration tests.txt": _step_file(ENV_LINE),
        "Frontend/2_Run Vitest.txt": _step_file("ok"),
    }
    run_dir = _store_run(tmp_path, "path", log_files=files, jobs={"Backend": "Backend/nested"})
    read: list[str] = []
    original = RawStore.read_bytes
    monkeypatch.setattr(
        RawStore, "read_bytes", lambda self, rel: (read.append(rel), original(self, rel))[1]
    )
    loaded = _load_run(run_dir, tmp_path / "work")
    assert [r for r in read if "/logs/" in r] == [
        f"runs/{rf.RUN_ID}/logs/attempt-1/Frontend/2_Run Vitest.txt"
    ]
    assert dict(loaded.step_logs) == {("Frontend", "Run Vitest"): ("ok",)}


def test_a_shortened_step_file_name_is_matched_by_its_number(tmp_path: Path) -> None:
    """GitHub shortens long step names in the zip; the index name is the key."""
    files = {"Backend/3_Run integr.txt": _step_file(ENV_LINE)}
    loaded = _load_run(_store_run(tmp_path, "short", log_files=files), tmp_path / "work")
    assert dict(loaded.step_logs) == {FAILED_STEP: (ENV_LINE,)}


def test_the_latest_attempt_folder_is_read(tmp_path: Path) -> None:
    run_dir = _store_run(
        tmp_path,
        "attempts",
        log_files={"Backend/3_Run integration tests.txt": _step_file("attempt one")},
    )
    store = RawStore(run_dir.parent.parent)
    index = read_index(store, rf.RUN_ID)
    second = index.attempts[0].model_copy(update={"attempt": 2})
    index = index.model_copy(update={"attempts": [index.attempts[0], second]})
    prefix = f"runs/{rf.RUN_ID}"
    store.put_many(
        {
            f"{prefix}/{INDEX_NAME}": render_index(index),
            f"{prefix}/logs/attempt-2/Backend/3_Run integration tests.txt": _step_file("two"),
        },
        replaceable=[f"{prefix}/{INDEX_NAME}"],
    )
    loaded = _load_run(run_dir, tmp_path / "work")
    assert loaded.step_logs[FAILED_STEP] == ("two",)


def test_the_collected_store_is_not_written(tmp_path: Path) -> None:
    files = {"Backend/3_Run integration tests.txt": _step_file(ENV_LINE)}
    run_dir = _store_run(tmp_path, "ro", log_files=files)
    root = run_dir.parent.parent
    before = sorted((p, p.read_bytes()) for p in root.rglob("*") if p.is_file())
    _analyze(run_dir, tmp_path / "out", llm="fake")
    assert sorted((p, p.read_bytes()) for p in root.rglob("*") if p.is_file()) == before


def test_a_run_with_both_a_combined_log_and_step_files_reads_only_the_combined_log(
    tmp_path: Path, monkeypatch
) -> None:
    """SF-1 (REV-034): the combined log wins; the step files are not read even when present."""
    combined = _combined({FAILED_STEP: ["from the combined log"]})
    run_dir = _store_run(tmp_path, "both", combined=combined)
    prefix = f"runs/{rf.RUN_ID}"
    RawStore(run_dir.parent.parent).put_many(
        {f"{prefix}/logs/attempt-1/Backend/3_Run integration tests.txt": _step_file(ENV_LINE)}
    )
    read: list[str] = []
    original = RawStore.read_bytes
    monkeypatch.setattr(
        RawStore, "read_bytes", lambda self, rel: (read.append(rel), original(self, rel))[1]
    )
    loaded = _load_run(run_dir, tmp_path / "work")
    assert dict(loaded.step_logs) == {FAILED_STEP: ("from the combined log",)}
    assert [r for r in read if "/logs/" in r] == []
    assert f"{prefix}/log-attempt1.txt" in read
    assert loaded.notes == ()


def test_an_unreadable_step_file_stops_with_the_error_type_only(
    tmp_path: Path, monkeypatch
) -> None:
    """SF-2 (REV-034): the message names the error type, never its path or text."""
    marker = "MARKER-7f3a-secret-path"
    files = {"Backend/3_Run integration tests.txt": _step_file(ENV_LINE)}
    run_dir = _store_run(tmp_path, "unreadable", log_files=files)
    original = RawStore.read_bytes

    def broken(self: RawStore, rel: str) -> bytes:
        if "/logs/" in rel:
            raise OSError(5, f"cannot read {marker}", str(tmp_path / rel))
        return original(self, rel)

    monkeypatch.setattr(RawStore, "read_bytes", broken)
    with pytest.raises(AnalyzeError) as caught:
        _load_run(run_dir, tmp_path / "work")
    message = str(caught.value)
    assert message == "step log unreadable (OSError)"
    assert marker not in message and str(tmp_path) not in message and "Run integ" not in message


def test_a_step_file_deleted_from_disk_stops_with_the_error_type_only(tmp_path: Path) -> None:
    """SF-2 (REV-034): a file the MANIFEST lists but the disk no longer has."""
    files = {"Backend/3_Run integration tests.txt": _step_file(ENV_LINE)}
    run_dir = _store_run(tmp_path, "deleted", log_files=files)
    (run_dir / "logs" / "attempt-1" / "Backend" / "3_Run integration tests.txt").unlink()
    with pytest.raises(AnalyzeError) as caught:
        _load_run(run_dir, tmp_path / "work")
    message = str(caught.value)
    assert message == "step log unreadable (FileNotFoundError)"
    assert str(tmp_path) not in message and "Run integ" not in message


def test_the_highest_attempt_is_read_when_the_index_lists_it_first(tmp_path: Path) -> None:
    """N-1 (REV-034): attempts listed as [2, 1]; the highest number wins, not the list end."""
    run_dir = _store_run(
        tmp_path,
        "reversed",
        log_files={"Backend/3_Run integration tests.txt": _step_file("attempt one")},
    )
    store = RawStore(run_dir.parent.parent)
    index = read_index(store, rf.RUN_ID)
    second = index.attempts[0].model_copy(update={"attempt": 2})
    index = index.model_copy(update={"attempts": [second, index.attempts[0]]})
    prefix = f"runs/{rf.RUN_ID}"
    store.put_many(
        {
            f"{prefix}/{INDEX_NAME}": render_index(index),
            f"{prefix}/logs/attempt-2/Backend/3_Run integration tests.txt": _step_file("two"),
        },
        replaceable=[f"{prefix}/{INDEX_NAME}"],
    )
    assert [a.attempt for a in read_index(store, rf.RUN_ID).attempts] == [2, 1]
    loaded = _load_run(run_dir, tmp_path / "work")
    assert loaded.step_logs[FAILED_STEP] == ("two",)
