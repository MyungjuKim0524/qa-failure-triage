"""End-to-end evidence integrity tests for ``qa-agent analyze`` (FU-016 / Q01a, DEC-050)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
import run_folders as rf

from qa_agent.cli import main
from qa_agent.collect.collector import INDEX_NAME, read_index, render_index, run_prefix
from qa_agent.collect.importer import import_backup
from qa_agent.collect.raw_store import (
    MANIFEST_NAME,
    RawStore,
    TamperedFileError,
    input_digest,
    parse_manifest,
    render_manifest,
)
from qa_agent.domain.models import CheckStatus, Verdict
from qa_agent.eval.runs import RunRefError, load_facts, parse_run_ref
from qa_agent.report.cli import AnalyzeError, analyze_run
from qa_agent.rules.policy import load_policy
from qa_agent.store.rebuild import rebuild_rows

ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "config" / "policy.academy.toml"
SANITIZER = ROOT / "config" / "sanitizer.toml"


def _make_collected_run(
    tmp_path: Path,
    name: str,
    spec: rf.RunSpec | None = None,
    *,
    store_root: Path | None = None,
) -> tuple[Path, Path]:
    """Import a synthetic backup into a collected RawStore (returns ``(store_root, run_dir)``)."""
    spec = spec or rf.failing_spec()
    backup = rf.make_backup(tmp_path / f"{name}-backup", spec)
    root = store_root or (tmp_path / f"{name}-store")
    store = RawStore(root)
    import_backup(backup.parent.parent, store, run_ids=[spec.run_id])
    return root, root / "runs" / str(spec.run_id)


def _cli_analyze(run_dir: Path, out: Path) -> int:
    return main(
        [
            "analyze",
            "--run-dir",
            str(run_dir),
            "--out",
            str(out),
            "--policy",
            str(POLICY),
            "--sanitizer-config",
            str(SANITIZER),
        ]
    )


def _run(run_dir: Path, out: Path):
    return analyze_run(
        run_dir,
        out,
        policy_path=POLICY,
        sanitizer_config=SANITIZER,
        environ={},
    )


def _make_dir_link(link: Path, target: Path) -> None:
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


# ------------------------------------------------------------------ N1: JUnit <failure> removed
def test_n1_removing_junit_failure_stops_analyze_without_report(tmp_path: Path, capsys) -> None:
    _, run_dir = _make_collected_run(tmp_path, "n1", rf.failing_spec())
    before = _run(run_dir, tmp_path / "before")
    assert before.judged.verdict.verdict is Verdict.FAIL

    rel = f"runs/{rf.RUN_ID}/artifacts/junit-frontend-1/vitest.xml"
    (run_dir / "artifacts/junit-frontend-1/vitest.xml").write_bytes(
        rf.junit(rf.passing_files()["vitest.xml"])
    )

    out = tmp_path / "after"
    assert _cli_analyze(run_dir, out) == 1
    err = capsys.readouterr().err
    assert f"evidence integrity failed: {rel}" in err
    assert "<testcase" not in err and str(tmp_path) not in err
    assert not (out / "report.md").exists()
    assert not (out / "summary.json").exists()


# ------------------------------------------------------------------ N2: collection.json tampered
def test_n2_tampering_collection_json_conclusion_stops_analyze(tmp_path: Path, capsys) -> None:
    root, run_dir = _make_collected_run(tmp_path, "n2", rf.failing_spec())
    index = read_index(RawStore(root), rf.RUN_ID)
    tampered = index.model_copy(
        update={
            "attempts": [a.model_copy(update={"conclusion": "success"}) for a in index.attempts]
        }
    )
    (run_dir / INDEX_NAME).write_bytes(render_index(tampered))

    out = tmp_path / "after"
    assert _cli_analyze(run_dir, out) == 1
    err = capsys.readouterr().err
    assert f"evidence integrity failed: runs/{rf.RUN_ID}/{INDEX_NAME}" in err
    assert not (out / "report.md").exists()
    assert not (out / "summary.json").exists()


# ------------------------------------------------------------------ N2b: N1 + N2 combined
def test_n2b_combined_junit_and_collection_tampering_cannot_forge_pass(
    tmp_path: Path, capsys
) -> None:
    """Both JUnit <failure> and collection.json job/run conclusions changed to success."""
    root, run_dir = _make_collected_run(tmp_path, "n2b", rf.failing_spec())
    assert _run(run_dir, tmp_path / "before").judged.verdict.verdict is Verdict.FAIL

    (run_dir / "artifacts/junit-frontend-1/vitest.xml").write_bytes(
        rf.junit(rf.passing_files()["vitest.xml"])
    )
    index = read_index(RawStore(root), rf.RUN_ID)
    new_attempts = []
    for att in index.attempts:
        new_jobs = [
            job.model_copy(
                update={
                    "conclusion": "success",
                    "steps": [s.model_copy(update={"conclusion": "success"}) for s in job.steps],
                }
            )
            for job in att.jobs
        ]
        new_attempts.append(att.model_copy(update={"conclusion": "success", "jobs": new_jobs}))
    (run_dir / INDEX_NAME).write_bytes(
        render_index(index.model_copy(update={"attempts": new_attempts}))
    )

    out = tmp_path / "after"
    assert _cli_analyze(run_dir, out) == 1
    err = capsys.readouterr().err
    assert f"evidence integrity failed: runs/{rf.RUN_ID}/{INDEX_NAME}" in err
    assert not (out / "report.md").exists()
    assert not (out / "summary.json").exists()


# ------------------------------------------------------------------ N2c: PASS run case removed
def test_n2c_removing_non_required_test_from_pass_run_stops_analyze(tmp_path: Path, capsys) -> None:
    files = rf.passing_files()
    files["vitest.xml"].append(rf.Case(rf.VITEST_FILE, "SamplePage > extra case"))
    _, run_dir = _make_collected_run(tmp_path, "n2c", rf.RunSpec(files=files))
    assert _run(run_dir, tmp_path / "before").judged.verdict.verdict is Verdict.PASS

    # Drop the extra non-required case without updating MANIFEST.
    (run_dir / "artifacts/junit-frontend-1/vitest.xml").write_bytes(
        rf.junit(rf.passing_files()["vitest.xml"])
    )

    out = tmp_path / "after"
    rel = f"runs/{rf.RUN_ID}/artifacts/junit-frontend-1/vitest.xml"
    assert _cli_analyze(run_dir, out) == 1
    assert f"evidence integrity failed: {rel}" in capsys.readouterr().err
    assert not (out / "report.md").exists()


# ------------------------------------------------------------------ N3: junction to another run
def test_n3_junction_to_another_run_artifact_is_refused(tmp_path: Path, capsys) -> None:
    store_root = tmp_path / "shared-store"
    _, fail_dir = _make_collected_run(tmp_path, "fail", rf.failing_spec(), store_root=store_root)
    pass_spec = rf.RunSpec(run_id=rf.RUN_ID + 1)
    _, pass_dir = _make_collected_run(tmp_path, "pass", pass_spec, store_root=store_root)

    shutil.rmtree(fail_dir / "artifacts/junit-frontend-1")
    _make_dir_link(fail_dir / "artifacts/junit-frontend-1", pass_dir / "artifacts/junit-frontend-1")

    out = tmp_path / "out"
    rel = f"runs/{rf.RUN_ID}/artifacts/junit-frontend-1/vitest.xml"
    assert _cli_analyze(fail_dir, out) == 1
    assert f"evidence integrity failed: {rel}" in capsys.readouterr().err
    assert not (out / "report.md").exists()


# ------------------------------------------------------------------ N6: JUnit removed from MANIFEST
def test_n6_removing_junit_line_from_manifest_yields_blocked_not_pass(tmp_path: Path) -> None:
    """When MANIFEST omits a JUnit file on disk, it is evidence_missing -> BLOCKED (not PASS)."""
    root, run_dir = _make_collected_run(tmp_path, "n6", rf.RunSpec())
    assert _run(run_dir, tmp_path / "before").judged.verdict.verdict is Verdict.PASS

    manifest_path = root / MANIFEST_NAME
    entries, malformed = parse_manifest(manifest_path.read_text(encoding="utf-8"))
    assert not malformed
    dropped = f"runs/{rf.RUN_ID}/artifacts/junit-frontend-1/vitest.xml"
    assert dropped in entries
    del entries[dropped]
    manifest_path.write_text(render_manifest(entries), encoding="utf-8")
    assert (root / dropped).is_file()  # file still exists on disk

    res = _run(run_dir, tmp_path / "after")
    assert res.judged.verdict.verdict is Verdict.BLOCKED
    by_id = {c.check_id: c for c in res.judged.checks}
    assert by_id["vitest"].status is CheckStatus.NOT_RUN
    assert by_id["vitest"].reason == "evidence_missing"


# ------------------------------------------------------------------ N8: malformed MANIFEST
def test_n8_malformed_manifest_stops_analyze_with_exit_1(tmp_path: Path, capsys) -> None:
    root, run_dir = _make_collected_run(tmp_path, "n8", rf.RunSpec())
    (root / MANIFEST_NAME).write_text("corrupt line\n", encoding="utf-8")
    out = tmp_path / "after"
    assert _cli_analyze(run_dir, out) == 1
    assert "run index unreadable (RawStoreError)" in capsys.readouterr().err
    assert not (out / "report.md").exists()


# ------------------------------------------------------------------ combined & step log tampering
def test_tampered_combined_log_stops_analyze_without_quoting_content(
    tmp_path: Path, capsys
) -> None:
    _, run_dir = _make_collected_run(tmp_path, "log", rf.failing_spec())
    secret_marker = "SYNTHETIC-TAMPER-LOG-CONTENT-99"
    (run_dir / "log-attempt1.txt").write_text(secret_marker + "\n", encoding="utf-8")

    out = tmp_path / "after"
    rel = f"runs/{rf.RUN_ID}/log-attempt1.txt"
    assert _cli_analyze(run_dir, out) == 1
    err = capsys.readouterr().err
    assert f"evidence integrity failed: {rel}" in err
    assert secret_marker not in err
    assert not (out / "report.md").exists()


def test_tampered_collected_step_log_stops_analyze(tmp_path: Path, capsys) -> None:
    root, run_dir = _make_collected_run(tmp_path, "step", rf.failing_spec())
    store = RawStore(root)
    prefix = run_prefix(rf.RUN_ID)
    step_rel = f"{prefix}/logs/attempt-1/Frontend/2_Run Vitest.txt"
    index = read_index(store, rf.RUN_ID)
    # Build a collected store without combined log, with per-step log.
    files = {
        rel: store.read_bytes(rel)
        for rel in store.list_prefix(f"{prefix}/")
        if rel not in {f"{prefix}/{INDEX_NAME}", f"{prefix}/log-attempt1.txt"}
    }
    files[step_rel] = b"2026-01-01T00:00:01Z FAIL sample\n"
    files[f"{prefix}/{INDEX_NAME}"] = render_index(
        index.model_copy(update={"source": "github", "log_attempts": [1]})
    )
    collected_root = tmp_path / "collected"
    RawStore(collected_root).put_many(files)
    collected_run = collected_root / "runs" / str(rf.RUN_ID)

    # Tamper the step log without updating MANIFEST.
    (collected_root / step_rel).write_bytes(b"2026-01-01T00:00:01Z tampered\n")
    out = tmp_path / "out"
    assert _cli_analyze(collected_run, out) == 1
    err = capsys.readouterr().err
    assert f"evidence integrity failed: {step_rel}" in err
    assert "tampered" not in err
    assert not (out / "report.md").exists()


# ------------------------------------------------------------------ input_digest contract
def test_summary_input_digest_matches_verified_reads_and_excludes_other_runs(
    tmp_path: Path,
) -> None:
    store_root = tmp_path / "multi-store"
    _, run_dir = _make_collected_run(tmp_path, "r1", rf.failing_spec(), store_root=store_root)
    _make_collected_run(tmp_path, "r2", rf.RunSpec(run_id=rf.RUN_ID + 1), store_root=store_root)

    _run(run_dir, tmp_path / "out1")
    summary = json.loads((tmp_path / "out1" / "summary.json").read_text(encoding="utf-8"))
    digest = summary["input_digest"]
    assert isinstance(digest, str) and len(digest) == 64

    # Must match manifest entries of the files actually read for run 1 (no run 2 files).
    entries = RawStore(store_root).entries()
    prefix = f"runs/{rf.RUN_ID}/"
    expected_read = {
        rel: sha
        for rel, sha in entries.items()
        if rel.startswith(prefix)
        and (
            rel.endswith("/collection.json")
            or rel.endswith("/log-attempt1.txt")
            or "/artifacts/" in rel
        )
    }
    assert digest == input_digest(expected_read)
    # Report body format (AC-026) is untouched.
    assert "input_digest" not in (tmp_path / "out1" / "report.md").read_text(encoding="utf-8")

    # Modifying a read file and re-recording MANIFEST changes input_digest.
    store = RawStore(store_root)
    index = read_index(store, rf.RUN_ID)
    updated_index = index.model_copy(update={"repo": "example-owner/other-repo"})
    store.put_many(
        {f"runs/{rf.RUN_ID}/{INDEX_NAME}": render_index(updated_index)},
        replaceable=[f"runs/{rf.RUN_ID}/{INDEX_NAME}"],
    )
    res2 = _run(run_dir, tmp_path / "out2")
    assert res2.summary["input_digest"] != digest


# ------------------------------------------------------------------ caller regressions
def test_rebuild_rows_rejects_tampered_collection_and_log(tmp_path: Path) -> None:
    from qa_agent.guardrails.sanitizer import Sanitizer

    policy = load_policy(POLICY)
    sanitizer = Sanitizer.from_config(SANITIZER, {})
    now = datetime(2026, 1, 1, tzinfo=UTC)

    root, run_dir = _make_collected_run(tmp_path, "rb", rf.failing_spec())
    (run_dir / "log-attempt1.txt").write_bytes(b"tampered log\n")
    with pytest.raises(TamperedFileError):
        rebuild_rows(
            RawStore(root), rf.RUN_ID, policy=policy, sanitizer=sanitizer, collected_at=now
        )

    root2, run_dir2 = _make_collected_run(tmp_path, "rb2", rf.failing_spec())
    (run_dir2 / INDEX_NAME).write_bytes(b"{}")
    with pytest.raises(TamperedFileError):
        rebuild_rows(
            RawStore(root2), rf.RUN_ID, policy=policy, sanitizer=sanitizer, collected_at=now
        )


def test_eval_load_facts_rejects_tampered_collection_json(tmp_path: Path) -> None:
    root, run_dir = _make_collected_run(tmp_path, "ev", rf.failing_spec())
    (run_dir / INDEX_NAME).write_bytes(b"{}")
    ref = parse_run_ref(f"lab/{rf.RUN_ID}@attempt1")
    with pytest.raises(RunRefError, match="TamperedFileError"):
        load_facts(ref, run_dir, tmp_path / "work")


def test_analyze_run_raises_analyze_error_with_safe_rel_on_tampered_junit(tmp_path: Path) -> None:
    _, run_dir = _make_collected_run(tmp_path, "lib", rf.failing_spec())
    rel = f"runs/{rf.RUN_ID}/artifacts/junit-backend-1/pytest-unit.xml"
    (run_dir / "artifacts/junit-backend-1/pytest-unit.xml").write_bytes(b"<tampered/>")
    with pytest.raises(AnalyzeError) as caught:
        _run(run_dir, tmp_path / "out")
    assert str(caught.value) == f"evidence integrity failed: {rel}"
