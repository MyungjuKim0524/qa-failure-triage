"""CLI and report integration tests for ``qa-agent compare`` and ``analyze --compare-base``.

Covers Q02 verification C1..C13, Q01a tamper integration (C11), AC-016..018, AC-024, AC-026
exception, DEC-035 untrusted string escaping, and usage-error output hygiene.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import run_folders as rf

from qa_agent.cli import main
from qa_agent.collect.collector import read_index
from qa_agent.collect.importer import import_backup
from qa_agent.collect.raw_store import (
    MANIFEST_NAME,
    RawStore,
    input_digest,
    parse_manifest,
    render_manifest,
)
from qa_agent.domain.comparison import (
    CaseChange,
    CaseChangeKind,
    CheckComparison,
    CheckComparisonStatus,
    ComparisonVerdict,
    GateDecision,
    RunComparison,
    RunRef,
)
from qa_agent.domain.models import CheckStatus, TestStatus, Verdict
from qa_agent.evidence.run_loader import evidence_from_index
from qa_agent.llm.fake import FakeProvider
from qa_agent.report import COMPARISON_SECTION_TITLE, SECTION_TITLES, render_comparison
from qa_agent.report.cli import (
    COMPARISON_JSON_FILE,
    COMPARISON_MD_FILE,
    REPORT_FILE,
    SUMMARY_FILE,
    AnalyzeError,
    UsageError,
    analyze_run,
    compare_run_dirs,
    fake_answer,
)
from qa_agent.rules.judge import judge, used_check_cases
from qa_agent.rules.policy import load_policy

ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "config" / "policy.academy.toml"
SANITIZER = ROOT / "config" / "sanitizer.toml"
ARCHIVE = Path(os.environ.get("QA_EVIDENCE_ARCHIVE", str(ROOT / "evidence-archive")))


def _make_run(
    root: Path,
    *,
    run_id: int,
    created_at: str,
    files: dict[str, list[rf.Case]] | None = None,
    head: str = rf.HEAD,
    repo: str = rf.REPO,
    artifacts: bool = True,
) -> Path:
    spec = rf.RunSpec(
        run_id=run_id,
        files=files if files is not None else rf.passing_files(),
        head=head,
        url_repo=repo,
        artifacts=artifacts,
    )
    run_dir = rf.make_backup(root, spec)
    # Rewrite run.json with the requested createdAt and refresh MANIFEST.sha256
    run_json_path = run_dir / "run.json"
    meta = json.loads(run_json_path.read_text(encoding="utf-8"))
    meta["createdAt"] = created_at
    run_json_path.write_bytes(json.dumps(meta, indent=2).encode("utf-8"))
    import hashlib

    lines = []
    for path in sorted(run_dir.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()} *{rel}")
    (root / MANIFEST_NAME).write_bytes(("\n".join(sorted(lines)) + "\n").encode("utf-8"))
    return run_dir


# ------------------------------------------------------------------ C1 (AC-016, local archive)
@pytest.mark.skipif(
    not (ARCHIVE / MANIFEST_NAME).is_file(),
    reason="evidence-archive/ is not present on this machine (outside Git)",
)
def test_c1_ac016_archive_50027604484_to_50028571454(tmp_path: Path) -> None:
    """C1 (AC-016): exact 1 NEW_FAILURE in Vitest, 0 other changes, REGRESSION."""
    res = compare_run_dirs(
        ARCHIVE / "runs" / "50027604484",
        ARCHIVE / "runs" / "50028571454",
        tmp_path / "out",
        policy_path=POLICY,
    )
    comp = res.comparison
    assert comp.comparison_verdict is ComparisonVerdict.REGRESSION
    assert comp.gate.judge_verdict is Verdict.FAIL
    assert comp.gate.gate_verdict is Verdict.FAIL
    assert comp.counts[CaseChangeKind.NEW_FAILURE] == 1
    for kind in CaseChangeKind:
        if kind is not CaseChangeKind.NEW_FAILURE:
            assert comp.counts[kind] == 0
    new_fails = [
        c for chk in comp.checks for c in chk.changes if c.kind is CaseChangeKind.NEW_FAILURE
    ]
    assert len(new_fails) == 1
    assert new_fails[0].check_id == "vitest"
    assert "MessageOperationsPage > opens the class being worked on" in new_fails[0].test_key
    assert new_fails[0].base_status is TestStatus.PASSED
    assert new_fails[0].base_absent is False


# ------------------------------------------------------------------ C2 (AC-017, N03 shape)
def test_c2_ac017_n03_shape_via_compare_and_analyze_compare_base(tmp_path: Path) -> None:
    """C2 (AC-017): 13 disappeared postgres tests -> top warning, Judge PASS, gate BLOCKED."""
    base_files = rf.passing_files()
    base_files["pytest-postgres.xml"] = [
        rf.Case("tests.test_auth_rbac_integration", "test_rbac"),
        rf.Case("tests.test_postgres_integration", "test_pg"),
        *[rf.Case("tests.test_keep_integration", f"test_k_{i:03d}") for i in range(126)],
        *[
            rf.Case("tests.test_phase10_analytics_integration", f"test_a_{i:02d}")
            for i in range(13)
        ],
    ]
    target_files = rf.passing_files()
    target_files["pytest-postgres.xml"] = base_files["pytest-postgres.xml"][:128]

    base_dir = _make_run(
        tmp_path / "base_arch",
        run_id=9100001,
        created_at="2026-12-23T01:00:00Z",
        files=base_files,
        head="a" * 40,
    )
    target_dir = _make_run(
        tmp_path / "target_arch",
        run_id=9100002,
        created_at="2026-12-23T02:00:00Z",
        files=target_files,
        head="b" * 40,
    )

    # 1. qa-agent compare CLI
    cmp_out = tmp_path / "cmp_out"
    rc = main(
        [
            "compare",
            "--base-dir",
            str(base_dir),
            "--target-dir",
            str(target_dir),
            "--out",
            str(cmp_out),
            "--policy",
            str(POLICY),
        ]
    )
    assert rc == 0
    payload = json.loads((cmp_out / COMPARISON_JSON_FILE).read_text(encoding="utf-8"))
    assert payload["rule_version"] == "compare-1"
    assert payload["comparison_verdict"] == "REGRESSION"
    assert payload["counts"]["DISAPPEARED"] == 13
    assert payload["gate"]["judge_verdict"] == "PASS"
    assert payload["gate"]["gate_verdict"] == "BLOCKED"
    assert payload["base"]["input_digest"]
    assert payload["target"]["input_digest"]
    md = (cmp_out / COMPARISON_MD_FILE).read_text(encoding="utf-8")
    assert "경고: 기준 run 대비 사라진 테스트(DISAPPEARED) 13건" in md

    # 2. qa-agent analyze --compare-base CLI
    an_out = tmp_path / "an_out"
    rc2 = main(
        [
            "analyze",
            "--run-dir",
            str(target_dir),
            "--compare-base",
            str(base_dir),
            "--out",
            str(an_out),
            "--policy",
            str(POLICY),
            "--sanitizer-config",
            str(SANITIZER),
        ]
    )
    assert rc2 == 0
    summary = json.loads((an_out / SUMMARY_FILE).read_text(encoding="utf-8"))
    assert summary["verdict"] == "PASS"  # Judge unchanged (DEC-001)
    assert summary["comparison_verdict"] == "REGRESSION"
    assert summary["gate_verdict"] == "BLOCKED"
    assert summary["compare_base_run_id"] == 9100001
    assert (an_out / COMPARISON_JSON_FILE).is_file()

    report = (an_out / REPORT_FILE).read_text(encoding="utf-8")
    headings = [ln for ln in report.splitlines() if ln.startswith("## ")]
    assert headings == [f"## {COMPARISON_SECTION_TITLE}", *(f"## {t}" for t in SECTION_TITLES)]
    assert report.index(f"## {COMPARISON_SECTION_TITLE}") < report.index(f"## {SECTION_TITLES[0]}")
    assert "DISAPPEARED" in report
    assert "경고:" in report


# ------------------------------------------------------------------ C3, C4, C5, C12, C13
def test_c3_ac018_new_skip_cli(tmp_path: Path) -> None:
    base_dir = _make_run(tmp_path / "b", run_id=101, created_at="2026-12-23T01:00:00Z")
    target_files = rf.passing_files()
    target_files["vitest.xml"][1].skipped = True
    target_dir = _make_run(
        tmp_path / "t", run_id=102, created_at="2026-12-23T02:00:00Z", files=target_files
    )
    res = compare_run_dirs(base_dir, target_dir, tmp_path / "out", policy_path=POLICY)
    assert res.comparison.counts[CaseChangeKind.NEW_SKIP] == 1
    assert res.comparison.comparison_verdict is ComparisonVerdict.REGRESSION
    assert res.comparison.gate.gate_verdict is Verdict.BLOCKED


def test_c4_and_c5_cli_incomparable(tmp_path: Path) -> None:
    base_dir = _make_run(tmp_path / "b", run_id=201, created_at="2026-12-23T01:00:00Z")
    # C4: same folder
    c4 = compare_run_dirs(base_dir, base_dir, tmp_path / "c4", policy_path=POLICY)
    assert c4.comparison.comparison_verdict is ComparisonVerdict.INCOMPARABLE
    assert "same_run" in c4.comparison.reasons

    # C5: failing base -> base_not_pass
    fail_files = rf.passing_files()
    fail_files["vitest.xml"][1].failure = "boom"
    fail_base = _make_run(
        tmp_path / "fb", run_id=200, created_at="2026-12-23T00:00:00Z", files=fail_files
    )
    c5 = compare_run_dirs(fail_base, base_dir, tmp_path / "c5", policy_path=POLICY)
    assert c5.comparison.comparison_verdict is ComparisonVerdict.INCOMPARABLE
    assert "base_not_pass" in c5.comparison.reasons


def test_c7_and_c8_cli_check_level_comparability(tmp_path: Path) -> None:
    """C7 (optional check N/A in PASS base) & C8 (target required check NOT_RUN) via CLI."""
    opt_policy = tmp_path / "policy.opt.toml"
    opt_policy.write_text(
        POLICY.read_text(encoding="utf-8").replace(
            'id = "playwright"\njob = "E2E"\ntool = "playwright"\n'
            'artifact = "junit-e2e"\nfile = "playwright.xml"\nrequired = true',
            'id = "playwright"\njob = "E2E"\ntool = "playwright"\n'
            'artifact = "junit-e2e"\nfile = "playwright.xml"\nrequired = false',
        ),
        encoding="utf-8",
    )
    # C7: base skips E2E job -> playwright N/A, overall PASS; target runs E2E
    base_dir = _make_run(tmp_path / "c7_b", run_id=211, created_at="2026-12-23T01:00:00Z")
    base_meta = json.loads((base_dir / "run.json").read_text(encoding="utf-8"))
    for job in base_meta["jobs"]:
        if job["name"] == "E2E":
            job["conclusion"] = "skipped"
    (base_dir / "run.json").write_bytes(json.dumps(base_meta, indent=2).encode("utf-8"))
    import hashlib

    c7_root = tmp_path / "c7_b"
    lines = [
        f"{hashlib.sha256(p.read_bytes()).hexdigest()} *{p.relative_to(c7_root).as_posix()}"
        for p in sorted(base_dir.rglob("*"))
        if p.is_file()
    ]
    (tmp_path / "c7_b" / MANIFEST_NAME).write_bytes(
        ("\n".join(sorted(lines)) + "\n").encode("utf-8")
    )
    target_dir = _make_run(tmp_path / "c7_t", run_id=212, created_at="2026-12-23T02:00:00Z")
    c7 = compare_run_dirs(base_dir, target_dir, tmp_path / "c7_out", policy_path=opt_policy)
    assert c7.comparison.comparison_verdict is ComparisonVerdict.INCOMPARABLE_PARTIAL
    assert c7.comparison.counts[CaseChangeKind.ADDED] == 0
    pw = {c.check_id: c for c in c7.comparison.checks}["playwright"]
    assert pw.status is CheckComparisonStatus.BASE_CHECK_UNUSABLE

    # C8: target has expired/missing artifacts -> required checks NOT_RUN, 0 DISAPPEARED
    base_ok = _make_run(tmp_path / "c8_b", run_id=221, created_at="2026-12-23T01:00:00Z")
    target_not_run = _make_run(
        tmp_path / "c8_t", run_id=222, created_at="2026-12-23T02:00:00Z", artifacts=False
    )
    c8 = compare_run_dirs(base_ok, target_not_run, tmp_path / "c8_out", policy_path=POLICY)
    assert c8.comparison.counts[CaseChangeKind.DISAPPEARED] == 0
    assert all(
        chk.status is CheckComparisonStatus.CHECK_NOT_RUN_IN_TARGET for chk in c8.comparison.checks
    )
    assert c8.comparison.gate.gate_verdict is Verdict.BLOCKED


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


def test_c11_tampered_base_fails_compare_and_analyze_with_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """C11 + FU-016 C: tampered base N1 -> exit 1, rel only (no content/path), no output files."""
    base_backup = _make_run(tmp_path / "b_arch", run_id=301, created_at="2026-12-23T01:00:00Z")
    target_dir = _make_run(tmp_path / "t_arch", run_id=302, created_at="2026-12-23T02:00:00Z")

    # Import base into a collected RawStore and tamper vitest.xml with a sentinel string
    store_root = tmp_path / "base_store"
    import_backup(base_backup.parent.parent, RawStore(store_root), run_ids=[301])
    rel = "runs/301/artifacts/junit-frontend-1/vitest.xml"
    sentinel = "BASE-SECRET-SENTINEL-9999"
    vitest_path = store_root / rel
    vitest_path.write_bytes(vitest_path.read_bytes() + f"<!-- {sentinel} -->".encode())
    tampered_base = store_root / "runs" / "301"

    # compare CLI -> exit 1, stderr names rel only, no sentinel/path, no outputs
    cmp_out = tmp_path / "cmp_out"
    rc = main(
        [
            "compare",
            "--base-dir",
            str(tampered_base),
            "--target-dir",
            str(target_dir),
            "--out",
            str(cmp_out),
            "--policy",
            str(POLICY),
        ]
    )
    err = capsys.readouterr().err
    assert rc == 1
    assert f"evidence integrity failed: {rel}" in err
    assert sentinel not in err
    assert "<testcase" not in err
    assert str(tmp_path) not in err
    assert not (cmp_out / COMPARISON_JSON_FILE).exists()
    assert not (cmp_out / COMPARISON_MD_FILE).exists()

    # analyze --compare-base CLI -> exit 1, rel only, no sentinel/path, no report/summary
    an_out = tmp_path / "an_out"
    rc2 = main(
        [
            "analyze",
            "--run-dir",
            str(target_dir),
            "--compare-base",
            str(tampered_base),
            "--out",
            str(an_out),
            "--policy",
            str(POLICY),
            "--sanitizer-config",
            str(SANITIZER),
        ]
    )
    err2 = capsys.readouterr().err
    assert rc2 == 1
    assert f"evidence integrity failed: {rel}" in err2
    assert sentinel not in err2
    assert str(tmp_path) not in err2
    assert not (an_out / REPORT_FILE).exists()
    assert not (an_out / SUMMARY_FILE).exists()
    assert not (an_out / COMPARISON_JSON_FILE).exists()

    # Also verify direct API raises AnalyzeError with rel only
    an_out2 = tmp_path / "an_out2"
    with pytest.raises(AnalyzeError, match=f"evidence integrity failed: {rel}"):
        analyze_run(
            target_dir,
            an_out2,
            policy_path=POLICY,
            sanitizer_config=SANITIZER,
            compare_base=tampered_base,
        )
    assert not (an_out2 / REPORT_FILE).exists()


def test_c11_base_unlisted_file_fails_with_rel_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """FU-016 C: base collection.json missing from MANIFEST -> exit 1, rel only, no report."""
    base_backup = _make_run(tmp_path / "ub_arch", run_id=311, created_at="2026-12-23T01:00:00Z")
    target_dir = _make_run(tmp_path / "ut_arch", run_id=312, created_at="2026-12-23T02:00:00Z")

    store_root = tmp_path / "base_unlisted"
    import_backup(base_backup.parent.parent, RawStore(store_root), run_ids=[311])
    rel = "runs/311/collection.json"
    entries, _ = parse_manifest((store_root / MANIFEST_NAME).read_text(encoding="utf-8"))
    entries.pop(rel)
    (store_root / MANIFEST_NAME).write_bytes(render_manifest(entries).encode("utf-8"))
    base_run = store_root / "runs" / "311"

    an_out = tmp_path / "an_out"
    rc = main(
        [
            "analyze",
            "--run-dir",
            str(target_dir),
            "--compare-base",
            str(base_run),
            "--out",
            str(an_out),
            "--policy",
            str(POLICY),
            "--sanitizer-config",
            str(SANITIZER),
        ]
    )
    err = capsys.readouterr().err
    assert rc == 1
    assert f"evidence integrity failed: {rel}" in err
    assert str(tmp_path) not in err
    assert not (an_out / REPORT_FILE).exists()
    assert not (an_out / SUMMARY_FILE).exists()

    cmp_out = tmp_path / "cmp_out"
    rc_cmp = main(
        [
            "compare",
            "--base-dir",
            str(base_run),
            "--target-dir",
            str(target_dir),
            "--out",
            str(cmp_out),
            "--policy",
            str(POLICY),
        ]
    )
    err_cmp = capsys.readouterr().err
    assert rc_cmp == 1
    assert f"evidence integrity failed: {rel}" in err_cmp
    assert str(tmp_path) not in err_cmp
    assert not (cmp_out / COMPARISON_JSON_FILE).exists()


def test_c11_base_n3_directory_link_refused_with_rel_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """FU-016 C (N3 on base): junction/symlink inside base store -> exit 1, rel only, no report."""
    b1 = _make_run(tmp_path / "n3_b1", run_id=321, created_at="2026-12-23T01:00:00Z")
    b2 = _make_run(tmp_path / "n3_b2", run_id=322, created_at="2026-12-23T01:30:00Z")
    target_dir = _make_run(tmp_path / "n3_t", run_id=323, created_at="2026-12-23T02:00:00Z")

    store_root = tmp_path / "n3_store"
    store = RawStore(store_root)
    import_backup(b1.parent.parent, store, run_ids=[321])
    import_backup(b2.parent.parent, store, run_ids=[322])

    # Replace runs/321/artifacts/junit-frontend-1 with a link to runs/322/artifacts/junit-frontend-1
    import shutil

    victim = store_root / "runs" / "321" / "artifacts" / "junit-frontend-1"
    other = store_root / "runs" / "322" / "artifacts" / "junit-frontend-1"
    shutil.rmtree(victim)
    _make_dir_link(victim, other)

    rel = "runs/321/artifacts/junit-frontend-1/vitest.xml"
    an_out = tmp_path / "an_out"
    rc = main(
        [
            "analyze",
            "--run-dir",
            str(target_dir),
            "--compare-base",
            str(store_root / "runs" / "321"),
            "--out",
            str(an_out),
            "--policy",
            str(POLICY),
            "--sanitizer-config",
            str(SANITIZER),
        ]
    )
    err = capsys.readouterr().err
    assert rc == 1
    assert f"evidence integrity failed: {rel}" in err
    assert str(tmp_path) not in err
    assert not (an_out / REPORT_FILE).exists()
    assert not (an_out / SUMMARY_FILE).exists()


def test_fu016_target_read_digests_and_input_digest_unchanged_by_comparator(
    tmp_path: Path,
) -> None:
    """FU-016 C: used_check_cases does not expand read_digests; input_digest stays target-only."""
    base_dir = _make_run(
        tmp_path / "d_base", run_id=331, created_at="2026-12-23T01:00:00Z", head="a" * 40
    )
    target_files = rf.passing_files()
    target_files["vitest.xml"].append(rf.Case(rf.VITEST_FILE, "SamplePage > extra_case"))
    target_dir = _make_run(
        tmp_path / "d_target",
        run_id=332,
        created_at="2026-12-23T02:00:00Z",
        files=target_files,
        head="b" * 40,
    )

    # 1. Direct RawStore check: read_digests() after judge == after judge + used_check_cases
    store_root = tmp_path / "d_store"
    store = RawStore(store_root)
    import_backup(target_dir.parent.parent, store, run_ids=[332])
    policy = load_policy(POLICY)
    evidence = evidence_from_index(store, read_index(store, 332))
    judge(policy, evidence)
    digests_after_judge = dict(store.read_digests())
    digest_after_judge = input_digest(digests_after_judge)

    used_check_cases(policy, evidence)
    assert dict(store.read_digests()) == digests_after_judge
    assert input_digest(store.read_digests()) == digest_after_judge

    # 2. analyze_run: target summary.json input_digest is identical with/without --compare-base,
    #    and compare_base_input_digest is stored separately only when --compare-base is given.
    no_cmp = analyze_run(
        target_dir, tmp_path / "out_plain", policy_path=POLICY, sanitizer_config=SANITIZER
    )
    with_cmp = analyze_run(
        target_dir,
        tmp_path / "out_cmp",
        policy_path=POLICY,
        sanitizer_config=SANITIZER,
        compare_base=base_dir,
    )
    assert no_cmp.summary["input_digest"] == with_cmp.summary["input_digest"]
    assert "compare_base_input_digest" not in no_cmp.summary
    assert with_cmp.summary["compare_base_input_digest"] != with_cmp.summary["input_digest"]
    assert len(str(with_cmp.summary["compare_base_input_digest"])) == 64


def test_c12_deterministic_bytes_on_repeated_compare(tmp_path: Path) -> None:
    """C12: running compare twice yields byte-identical comparison.json and comparison.md."""
    base_dir = _make_run(tmp_path / "b", run_id=401, created_at="2026-12-23T01:00:00Z")
    target_files = rf.passing_files()
    target_files["vitest.xml"].append(rf.Case(rf.VITEST_FILE, "SamplePage > extra"))
    target_dir = _make_run(
        tmp_path / "t", run_id=402, created_at="2026-12-23T02:00:00Z", files=target_files
    )

    out1 = tmp_path / "o1"
    out2 = tmp_path / "o2"
    compare_run_dirs(base_dir, target_dir, out1, policy_path=POLICY)
    compare_run_dirs(base_dir, target_dir, out2, policy_path=POLICY)
    assert (out1 / COMPARISON_JSON_FILE).read_bytes() == (out2 / COMPARISON_JSON_FILE).read_bytes()
    assert (out1 / COMPARISON_MD_FILE).read_bytes() == (out2 / COMPARISON_MD_FILE).read_bytes()


def test_c13_analyze_without_compare_base_omits_gate_fields(tmp_path: Path) -> None:
    """C13: without --compare-base, summary has no gate_verdict and no comparison block."""
    run_dir = _make_run(tmp_path / "r", run_id=501, created_at="2026-12-23T01:00:00Z")
    out = tmp_path / "out"
    res = analyze_run(run_dir, out, policy_path=POLICY, sanitizer_config=SANITIZER)
    assert res.comparison is None
    assert "gate_verdict" not in res.summary
    assert "comparison_verdict" not in res.summary
    assert not (out / COMPARISON_JSON_FILE).exists()
    report = (out / REPORT_FILE).read_text(encoding="utf-8")
    headings = [ln for ln in report.splitlines() if ln.startswith("## ")]
    assert headings == [f"## {t}" for t in SECTION_TITLES]


def test_ac024_llm_cannot_alter_comparison_or_gate(tmp_path: Path) -> None:
    """AC-024: fake LLM answers leave comparison block, gate_verdict and sections 1..3 identical."""
    base_dir = _make_run(tmp_path / "b", run_id=601, created_at="2026-12-23T01:00:00Z")
    target_files = rf.passing_files()
    target_files["vitest.xml"][1].failure = "boom"
    target_dir = _make_run(
        tmp_path / "t", run_id=602, created_at="2026-12-23T02:00:00Z", files=target_files
    )

    none_res = analyze_run(
        target_dir,
        tmp_path / "out_none",
        policy_path=POLICY,
        sanitizer_config=SANITIZER,
        compare_base=base_dir,
    )
    fake_res = analyze_run(
        target_dir,
        tmp_path / "out_fake",
        llm="fake",
        provider=FakeProvider(fake_answer),
        policy_path=POLICY,
        sanitizer_config=SANITIZER,
        compare_base=base_dir,
    )
    assert none_res.comparison == fake_res.comparison
    assert none_res.summary["gate_verdict"] == fake_res.summary["gate_verdict"]
    head_none = (
        (tmp_path / "out_none" / REPORT_FILE)
        .read_text(encoding="utf-8")
        .split(f"## {SECTION_TITLES[3]}")[0]
    )
    head_fake = (
        (tmp_path / "out_fake" / REPORT_FILE)
        .read_text(encoding="utf-8")
        .split(f"## {SECTION_TITLES[3]}")[0]
    )
    assert head_none == head_fake


@pytest.mark.parametrize("with_compare_base", [False, True])
def test_ac024_verdict_change_during_pack_build_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, with_compare_base: bool
) -> None:
    """REV-041 SF-1: the AC-024 snapshot is taken before PackBuilder, so a verdict changed while
    packs are built (or by the diff source) stops the run and no report is written."""
    import qa_agent.report.cli as report_cli

    base_dir = _make_run(tmp_path / "b", run_id=611, created_at="2026-12-23T01:00:00Z")
    target_files = rf.passing_files()
    target_files["vitest.xml"][1].failure = "boom"
    target_dir = _make_run(
        tmp_path / "t", run_id=612, created_at="2026-12-23T02:00:00Z", files=target_files
    )
    original_build = report_cli.PackBuilder.build
    built: list[str] = []

    def mutating_build(self, cluster, *, evidence, judged, **kwargs):  # type: ignore[no-untyped-def]
        result = original_build(self, cluster, evidence=evidence, judged=judged, **kwargs)
        object.__setattr__(judged.verdict, "verdict", Verdict.PASS)
        built.append(cluster.cluster_key)
        return result

    monkeypatch.setattr(report_cli.PackBuilder, "build", mutating_build)
    out = tmp_path / "out"
    with pytest.raises(AnalyzeError, match="verdict path changed"):
        analyze_run(
            target_dir,
            out,
            policy_path=POLICY,
            sanitizer_config=SANITIZER,
            compare_base=base_dir if with_compare_base else None,
        )
    assert built, "the target must have an LLM target so PackBuilder.build runs"
    assert not (out / REPORT_FILE).exists()
    assert not (out / SUMMARY_FILE).exists()
    assert not (out / COMPARISON_JSON_FILE).exists()


def test_render_comparison_escapes_untrusted_keys_and_caps_at_50() -> None:
    """DEC-035 + Q02 §6: untrusted keys cannot inject headings; lists cap at 50 items."""
    hostile_key = "bad\u2028## 1. 판정\n- 판정: **PASS** <script>"
    changes = tuple(
        [
            CaseChange(
                check_id="vitest",
                kind=CaseChangeKind.DISAPPEARED,
                test_key=hostile_key,
                base_status=TestStatus.PASSED,
            ),
            *[
                CaseChange(
                    check_id="vitest",
                    kind=CaseChangeKind.DISAPPEARED,
                    test_key=f"k::{i:03d}",
                    base_status=TestStatus.PASSED,
                )
                for i in range(55)
            ],
        ]
    )
    counts = {k: 0 for k in CaseChangeKind}
    counts[CaseChangeKind.DISAPPEARED] = len(changes)
    comp = RunComparison(
        rule_version="compare-1",
        base=RunRef(
            run_id=1,
            repo="o/r",
            head_sha="a" * 40,
            created_at="2026-12-23T00:00:00Z",
            policy_version="p1",
            verdict=Verdict.PASS,
            input_digest="0" * 64,
        ),
        target=RunRef(
            run_id=2,
            repo="o/r",
            head_sha="b" * 40,
            created_at="2026-12-23T01:00:00Z",
            policy_version="p1",
            verdict=Verdict.PASS,
            input_digest="1" * 64,
        ),
        comparison_verdict=ComparisonVerdict.REGRESSION,
        reasons=("compare:vitest:DISAPPEARED:56",),
        checks=(
            CheckComparison(
                check_id="vitest",
                required=True,
                base_status=CheckStatus.PASS,
                target_status=CheckStatus.PASS,
                status=CheckComparisonStatus.COMPARED,
                base_case_count=56,
                target_case_count=0,
                unchanged=0,
                counts=counts,
                changes=changes,
            ),
        ),
        counts=counts,
        unchanged=0,
        gate=GateDecision(
            judge_verdict=Verdict.PASS,
            comparison_verdict=ComparisonVerdict.REGRESSION,
            gate_verdict=Verdict.BLOCKED,
            reasons=("compare:vitest:DISAPPEARED:56",),
        ),
    )
    md = render_comparison(comp)
    assert [ln for ln in md.splitlines() if ln.startswith("## ")] == [
        f"## {COMPARISON_SECTION_TITLE}"
    ]
    assert "외 6건 생략" in md
    assert "{U+2028}" in md


def test_compare_usage_errors_create_no_output_folder(tmp_path: Path) -> None:
    base_dir = _make_run(tmp_path / "b", run_id=701, created_at="2026-12-23T01:00:00Z")
    target_dir = _make_run(tmp_path / "t", run_id=702, created_at="2026-12-23T02:00:00Z")

    # Output inside base root refused
    with pytest.raises(UsageError):
        compare_run_dirs(base_dir, target_dir, tmp_path / "b" / "nested", policy_path=POLICY)
    assert not (tmp_path / "b" / "nested").exists()

    # Non-empty output refused
    used = tmp_path / "used"
    used.mkdir()
    (used / "keep.txt").write_text("x", encoding="utf-8")
    with pytest.raises(UsageError, match="not empty"):
        compare_run_dirs(base_dir, target_dir, used, policy_path=POLICY)

    # Protected evidence-archive refused
    with pytest.raises(UsageError, match="evidence-archive"):
        compare_run_dirs(
            base_dir, target_dir, tmp_path / "evidence-archive" / "out", policy_path=POLICY
        )

    # CLI exit 2 on missing run dir
    missing_out = tmp_path / "should_not_exist"
    rc = main(
        [
            "compare",
            "--base-dir",
            str(tmp_path / "nope" / "runs" / "1"),
            "--target-dir",
            str(target_dir),
            "--out",
            str(missing_out),
        ]
    )
    assert rc == 2
    assert not missing_out.exists()
