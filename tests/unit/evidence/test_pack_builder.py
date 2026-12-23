"""PackBuilder: allow-listed fields, refs and sources, masked-size limit, test_key (T-107).

Requirements: AC-019 (allowed fields, size limit on the masked pack, no whole raw log), AC-020
(unique refs with a source location). Synthetic data only (CI-safe); the real archive runs are in
``test_pack_builder_archive.py``. The DiffSource is a fake: no network.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from xml.sax.saxutils import quoteattr

import pytest

from qa_agent.collect.diff_source import ChangedFile
from qa_agent.domain.models import (
    CheckStatus,
    EvidenceKind,
    EvidencePack,
    TestStatus,
    Tool,
)
from qa_agent.evidence import pack_builder as pack_builder_module
from qa_agent.evidence.pack_builder import (
    ALLOWED_CATEGORIES,
    TRUNCATED,
    ChangeRange,
    PackBuilder,
    PackBuildError,
    PackLimits,
    clean_text,
    derive_test_file,
    pack_test_key,
)
from qa_agent.guardrails.sanitizer import Sanitizer
from qa_agent.guardrails.validator import file_segment_of_test_key, pack_paths
from qa_agent.rules.classify import ClusterKind, FailureCluster, classify
from qa_agent.rules.judge import JobFact, RunEvidence, StepFact, judge
from qa_agent.rules.policy import load_policy

ROOT = Path(__file__).resolve().parents[3]
POLICY = load_policy(ROOT / "config" / "policy.academy.toml")
SANITIZER = Sanitizer.from_secret_values()
CHANGE = ChangeRange(base="a" * 40, head="b" * 40)
FRONT_FILE = "src/features/x/Page.test.tsx"
FRONT_PATH = f"frontend/{FRONT_FILE}"
FRONT_NAME = "Page > opens the thing"
GITHUB_TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"  # synthetic, 40 chars

# ----------------------------------------------------------------------- builders
Case = tuple[str, str, str, str, str]  # classname, name, status, message, stack


def junit(cases: Sequence[Case]) -> bytes:
    body = []
    for classname, name, status, message, stack in cases:
        tag = {"fail": "failure", "error": "error"}.get(status)
        escaped = stack.replace("&", "&amp;").replace("<", "&lt;")
        child = f"<{tag} message={quoteattr(message)}>{escaped}</{tag}>" if tag else ""
        body.append(
            f"<testcase classname={quoteattr(classname)} name={quoteattr(name)}>{child}</testcase>"
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f'<testsuites><testsuite name="s" tests="{len(cases)}">' + "".join(body) + "</testsuite>"
        "</testsuites>"
    ).encode()


def passing_files() -> dict[tuple[str, str], bytes]:
    ok = ("tests.test_ok", "test_ok", "pass", "", "")
    return {
        ("junit-backend-1", "pytest-unit.xml"): junit(
            [("tests.test_api", "test_x", "pass", "", "")]
        ),
        ("junit-backend-1", "pytest-postgres.xml"): junit(
            [
                ("tests.test_auth_rbac_integration", "test_a", "pass", "", ""),
                ("tests.test_postgres_integration", "test_b", "pass", "", ""),
            ]
        ),
        ("junit-frontend-1", "vitest.xml"): junit([ok]),
        ("junit-e2e-1", "playwright.xml"): junit([("a.spec.ts", "t", "pass", "", "")]),
    }


STEPS = {
    "Backend": ("Set up job", "Run unit tests", "Run integration tests"),
    "Frontend": ("Set up job", "Run lint", "Run Vitest"),
    "E2E": ("Set up job", "Run Playwright E2E"),
}


def run_evidence(
    files: Mapping[tuple[str, str], bytes], *, failing_job: str | None, attempt: int = 1
) -> RunEvidence:
    jobs = {
        name: JobFact(
            name=name,
            attempt=attempt,
            conclusion="failure" if name == failing_job else "success",
            steps=tuple(
                StepFact(
                    n, step, "failure" if name == failing_job and n == len(names) else "success"
                )
                for n, step in enumerate(names, start=1)
            ),
        )
        for name, names in STEPS.items()
    }
    return RunEvidence(
        run_id=1,
        source="github",
        run_conclusion="failure" if failing_job else "success",
        latest_attempt=attempt,
        jobs=jobs,
        artifact_status={name: "OK" for name, _ in files},
        artifacts_expired=False,
        read_file=lambda artifact, filename: files.get((artifact, filename)),
    )


class FakeDiff:
    """DiffSource without a network. ``texts`` maps path -> file text at head."""

    def __init__(
        self,
        files: Sequence[ChangedFile] = (),
        texts: Mapping[str, str] | None = None,
        *,
        fail: bool = False,
    ) -> None:
        self.files = list(files)
        self.texts = dict(texts or {})
        self.fail = fail
        self.text_calls: list[tuple[str, str]] = []

    def changed_files(self, base: str, head: str) -> list[ChangedFile]:
        if self.fail:
            raise RuntimeError(f"secret {GITHUB_TOKEN} in an error message")
        return list(self.files)

    def file_text(self, ref: str, path: str) -> str | None:
        self.text_calls.append((ref, path))
        return self.texts.get(path)


def change(path: str, patch: str | None = "@@ -1 +1 @@\n-old\n+new\n") -> ChangedFile:
    return ChangedFile(path=path, status="modified", additions=1, deletions=1, patch=patch)


def source_text(failing_line: int = 20, total: int = 60) -> str:
    return "\n".join(
        f"  expect(line{n})" + (".toBe(FAILING)" if n == failing_line else "")
        for n in range(1, total + 1)
    )


STACK = f"AssertionError: boom\n ❯ {FRONT_FILE}:20:3\n"


def vitest_run(
    *, message: str = "expected called", stack: str = STACK, name: str = FRONT_NAME
) -> tuple[RunEvidence, FailureCluster, object]:
    files = passing_files()
    files[("junit-frontend-1", "vitest.xml")] = junit([(FRONT_FILE, name, "fail", message, stack)])
    ev = run_evidence(files, failing_job="Frontend")
    judged = judge(POLICY, ev)
    (cluster,) = classify(POLICY, ev, judged).clusters
    return ev, cluster, judged


def builder(diff: FakeDiff | None = None, **limits) -> PackBuilder:
    return PackBuilder(POLICY, SANITIZER, diff_source=diff, limits=PackLimits(**limits))


def standard_diff() -> FakeDiff:
    return FakeDiff(
        [
            change("docs/notes.md"),
            change("frontend/src/features/x/Page.tsx", "@@ -3 +3 @@\n-a\n+b\n"),
            change("backend/app/util.py"),
            change("frontend/package-lock.json", "@@ -1 +1 @@\n-x\n+y\n"),
            change("assets/logo.png", None),
        ],
        {FRONT_PATH: source_text()},
    )


def log_lines(n: int = 100) -> dict[tuple[str, str], list[str]]:
    lines = [f"output line {i}" for i in range(1, n + 1)]
    lines[49] = f"FAIL {FRONT_FILE} > {FRONT_NAME}"
    return {("Frontend", "Run Vitest"): lines}


def full_build(**limits):
    ev, cluster, judged = vitest_run()
    return builder(standard_diff(), **limits).build(
        cluster, evidence=ev, judged=judged, change=CHANGE, step_logs=log_lines()
    )


def kinds(built) -> list[EvidenceKind]:
    return [e.kind for e in built.pack.evidence]


# ============================================================ AC-019: allowed fields
def test_ac019_the_pack_has_only_the_allowed_fields() -> None:
    doc = json.loads(full_build().pack.model_dump_json())
    assert set(doc) == {
        "pack_version",
        "contract",
        "cluster",
        "deterministic_facts",
        "evidence",
        "allowed_categories",
    }
    assert set(doc["cluster"]) == {"test_key", "tool", "occurrences"}
    assert set(doc["deterministic_facts"]) == {
        "check_status",
        "attempts",
        "base_status",
        "changed_files_count",
    }
    assert {frozenset(e) for e in doc["evidence"]} == {frozenset({"ref", "kind", "source", "text"})}
    assert doc["allowed_categories"] == [c.value for c in ALLOWED_CATEGORIES]
    assert "NOT_RUN" not in doc["allowed_categories"]
    assert (doc["pack_version"], doc["contract"]) == ("1", "triage-v1")


def test_ac019_all_five_evidence_kinds_can_appear() -> None:
    assert set(kinds(full_build())) == set(EvidenceKind)


def test_ac019_no_whole_raw_log_in_the_pack() -> None:
    ev, cluster, judged = vitest_run()
    big = {("Frontend", "Run Vitest"): [f"noise line {i} " + "x" * 80 for i in range(5000)]}
    big[("Frontend", "Run Vitest")][2500] = f"FAIL {FRONT_FILE} > {FRONT_NAME}"
    built = builder(standard_diff()).build(
        cluster, evidence=ev, judged=judged, change=CHANGE, step_logs=big
    )
    (log,) = [e for e in built.pack.evidence if e.kind is EvidenceKind.LOG_EXCERPT]
    start, end = map(int, re.search(r"#L(\d+)-L(\d+)$", log.source).groups())
    assert end - start + 1 <= PackLimits().log_lines  # the range names a window, not the log
    assert len(log.text.splitlines()) <= PackLimits().log_lines
    assert "noise line 0 " not in log.text and "noise line 4999" not in log.text
    assert built.size_chars <= 12_000


def test_ac019_default_limit_is_12000_and_configurable() -> None:
    assert PackLimits().max_chars == 12_000
    built = full_build(max_chars=2_000)
    assert built.size_chars <= 2_000
    assert len(built.pack.model_dump_json()) == built.size_chars


@pytest.mark.parametrize("bad", [0, -1, 999, True, 12.5])
def test_limits_reject_unusable_values(bad) -> None:
    with pytest.raises(ValueError):
        PackLimits(max_chars=bad)


# ====================================================== AC-019: limit applies after masking
def test_ac019_limit_applies_to_the_masked_string_not_the_raw_one() -> None:
    """``a@b.co`` (6 chars) becomes ``[MASKED:EMAIL]`` (14): raw fits, masked does not."""
    emails = " ".join("u@v.co" for _ in range(300))
    ev, cluster, judged = vitest_run(message=emails, stack="")
    limits = {"max_chars": 3_000, "failure_message_chars": 20_000, "intake_chars": 20_000}
    built = builder(**limits).build(cluster, evidence=ev, judged=judged)
    assert built.unmasked_size_chars <= 3_000 < built.masked_full_size_chars
    assert built.size_chars <= 3_000
    assert len(built.pack.model_dump_json()) == built.size_chars
    assert any(r.reason == "size_limit" for r in built.reductions)
    assert built.mask_report.mask_count == 300


def test_ac019_final_pack_is_stable_under_the_sanitizer() -> None:
    """What ``guarded_send`` will do again to the pack changes nothing, so its size is the same."""
    emails = " ".join("u@v.co" for _ in range(200))
    ev, cluster, judged = vitest_run(message=emails + f" {GITHUB_TOKEN}")
    built = builder(max_chars=3_500, failure_message_chars=20_000).build(
        cluster, evidence=ev, judged=judged
    )
    again, report = SANITIZER.sanitize_pack(built.pack)
    assert again == built.pack and report.mask_count == 0
    assert SANITIZER.detect(built.pack.model_dump_json()) == []
    assert len(again.model_dump_json()) == built.size_chars


def test_a_secret_is_masked_before_any_cut_so_no_fragment_survives() -> None:
    """Cutting raw text first could leave ``ghp_A1b2...`` too short for any detector.

    The soft cap keeps the first 388 characters of the failure message (400 minus the marker),
    so a token that starts shortly before that position would be cut in half.
    """
    for lead in range(300, 388):
        message = "x" * lead + f" {GITHUB_TOKEN} " + "y" * 400
        ev, cluster, judged = vitest_run(message=message, stack="")
        built = builder(failure_message_chars=400).build(cluster, evidence=ev, judged=judged)
        dumped = built.pack.model_dump_json()
        assert GITHUB_TOKEN[:8] not in dumped and GITHUB_TOKEN[8:16] not in dumped
        assert SANITIZER.detect(dumped) == []
        assert any(r.reason == "soft_cap" for r in built.reductions)


def test_a_cut_never_leaves_half_a_mask_marker() -> None:
    message = "e " * 30 + "a@b.co " * 200
    ev, cluster, judged = vitest_run(message=message, stack="")
    for limit in range(1_000, 1_400, 7):
        built = builder(max_chars=limit, failure_message_chars=20_000).build(
            cluster, evidence=ev, judged=judged
        )
        text = built.pack.evidence[0].text
        assert not re.search(r"\[MASKED:[A-Z_]*\Z", text.removesuffix("\n" + TRUNCATED))
        assert built.size_chars <= limit


# ==================================================================== cut order (AC-019)
KEEP_ORDER = [
    EvidenceKind.FAILURE_MESSAGE,
    EvidenceKind.STACK_EXCERPT,
    EvidenceKind.DIFF_HUNK,
    EvidenceKind.LOG_EXCERPT,
    EvidenceKind.TEST_SOURCE,
]


def fat_build(limit: int):
    ev, cluster, judged = vitest_run(
        message="m " * 300, stack="AssertionError\n" + f" ❯ {FRONT_FILE}:20:3\n" + "s " * 700
    )
    diff = FakeDiff(
        [change(f"frontend/src/f{i}.ts", "@@ -1 +1 @@\n" + ("+d " * 400)) for i in range(4)],
        {FRONT_PATH: source_text()},
    )
    logs = {("Frontend", "Run Vitest"): [f"FAIL {FRONT_FILE} > {FRONT_NAME}"] + ["log " * 30] * 40}
    return builder(diff, max_chars=limit).build(
        cluster, evidence=ev, judged=judged, change=CHANGE, step_logs=logs
    )


def test_ac019_the_limit_is_kept_at_every_size_and_the_cut_order_is_fixed() -> None:
    previous = None
    for limit in range(1_000, 12_001, 250):
        built = fat_build(limit)
        assert built.size_chars <= limit
        present = [k for k in KEEP_ORDER if k in set(kinds(built))]
        assert EvidenceKind.FAILURE_MESSAGE in present  # never dropped
        # a kind is kept only while every more valuable kind is kept
        for k in present:
            assert all(m in present for m in KEEP_ORDER[: KEEP_ORDER.index(k)])
        if previous is not None:  # a larger limit never keeps less
            assert len(present) >= previous
        previous = len(present)


def test_ac019_lowest_value_evidence_is_cut_first() -> None:
    full = fat_build(12_000)
    assert set(kinds(full)) == set(EvidenceKind)
    tight = fat_build(3_600)
    assert EvidenceKind.TEST_SOURCE not in kinds(tight)
    dropped = [r for r in tight.reductions if r.action == "dropped"]
    assert dropped and dropped[0].kind is EvidenceKind.TEST_SOURCE
    assert all(r.reason == "size_limit" for r in dropped)


def test_ac019_lowest_ranked_diff_is_dropped_before_a_higher_ranked_one() -> None:
    built = fat_build(5_000)
    diffs = [e.source for e in built.pack.evidence if e.kind is EvidenceKind.DIFF_HUNK]
    ordered = sorted(diffs)
    assert diffs == ordered  # stable best-first order (equal scores sort by path)
    gone = [
        r.source
        for r in built.reductions
        if r.kind is EvidenceKind.DIFF_HUNK and r.action == "dropped"
    ]
    assert all(g > max(diffs) for g in gone)  # the last in path order goes first


def test_ac019_a_failure_message_is_truncated_not_dropped() -> None:
    ev, cluster, judged = vitest_run(message="m" * 5_000, stack="")
    built = builder(max_chars=1_200, failure_message_chars=10_000).build(
        cluster, evidence=ev, judged=judged
    )
    (item,) = built.pack.evidence
    assert item.kind is EvidenceKind.FAILURE_MESSAGE and item.text.endswith(TRUNCATED)
    assert built.size_chars <= 1_200


def test_a_skeleton_that_cannot_fit_is_an_error_not_a_silent_overflow() -> None:
    ev, cluster, judged = vitest_run(name="n" * 20_000)
    with pytest.raises(PackBuildError, match="skeleton"):
        builder(max_chars=2_000).build(cluster, evidence=ev, judged=judged)


# ========================================================== AC-020: refs and sources
def test_ac020_refs_are_unique_contiguous_and_have_a_source_location() -> None:
    built = full_build()
    refs = [e.ref for e in built.pack.evidence]
    assert refs == [f"E{n}" for n in range(1, len(refs) + 1)]
    assert len(set(refs)) == len(refs)
    patterns = {
        EvidenceKind.FAILURE_MESSAGE: r"^junit:vitest\.xml#.+",
        EvidenceKind.STACK_EXCERPT: r"^junit:vitest\.xml#.+",
        EvidenceKind.DIFF_HUNK: r"^git:aaaaaaa\.\.bbbbbbb:[^\s:]+$",
        EvidenceKind.LOG_EXCERPT: r"^log:Frontend/Run Vitest#L\d+-L\d+$",
        EvidenceKind.TEST_SOURCE: r"^git:bbbbbbb:[^\s:]+#L\d+-L\d+$",
    }
    for e in built.pack.evidence:
        assert re.match(patterns[e.kind], e.source), (e.kind, e.source)
        assert e.text.strip()


def test_ac020_a_dropped_item_leaves_no_ref_or_source_behind() -> None:
    built = fat_build(3_600)
    dropped = [r for r in built.reductions if r.action == "dropped"]
    assert dropped
    sources = {e.source for e in built.pack.evidence}
    refs = [e.ref for e in built.pack.evidence]
    assert refs == [f"E{n}" for n in range(1, len(refs) + 1)]  # no gap where it was
    for r in dropped:
        assert r.source not in sources or any(
            e.source == r.source and e.kind is not r.kind for e in built.pack.evidence
        )


def test_ac020_line_ranges_describe_the_text_that_is_there() -> None:
    built = full_build()
    for e in built.pack.evidence:
        m = re.search(r"#L(\d+)-L(\d+)$", e.source)
        if m and e.kind is EvidenceKind.TEST_SOURCE:
            start, end = int(m.group(1)), int(m.group(2))
            assert len(e.text.splitlines()) == end - start + 1
            assert "FAILING" in e.text  # the line the stack points at


def test_ac020_log_window_is_centred_on_the_failing_test() -> None:
    built = full_build()
    (log,) = [e for e in built.pack.evidence if e.kind is EvidenceKind.LOG_EXCERPT]
    assert f"FAIL {FRONT_FILE}" in log.text
    start = int(re.search(r"#L(\d+)", log.source).group(1))
    assert start <= 50 <= start + PackLimits().log_lines


# ================================================================ deterministic facts
def test_facts_come_from_the_judge_and_the_classifier() -> None:
    ev, cluster, judged = vitest_run()
    built = builder(standard_diff()).build(
        cluster,
        evidence=ev,
        judged=judged,
        change=CHANGE,
        base_status=TestStatus.PASSED,
    )
    facts = built.pack.deterministic_facts
    assert facts.check_status is CheckStatus.FAIL
    assert [(a.n, a.status) for a in facts.attempts] == [(1, TestStatus.FAILED)]
    assert facts.base_status is TestStatus.PASSED
    assert facts.changed_files_count == 5  # all changed files, shown or not
    assert built.pack.cluster.occurrences == cluster.occurrences == 1
    assert built.pack.cluster.tool is Tool.VITEST


def test_flaky_cluster_attempts_come_from_the_candidate() -> None:
    files = passing_files()
    files[("junit-frontend-1", "vitest.xml")] = junit(
        [(FRONT_FILE, FRONT_NAME, "fail", "boom", "trace")]
    )
    files[("junit-frontend-2", "vitest.xml")] = junit([(FRONT_FILE, FRONT_NAME, "pass", "", "")])
    ev = run_evidence(files, failing_job=None, attempt=2)
    judged = judge(POLICY, ev)
    (cluster,) = classify(POLICY, ev, judged).clusters
    built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert [(a.n, a.status) for a in built.pack.deterministic_facts.attempts] == [
        (1, TestStatus.FAILED),
        (2, TestStatus.PASSED),
    ]
    assert built.pack.evidence  # diff context exists even without a failure message


def test_the_builder_has_no_path_to_llm_results() -> None:
    """DEC-001 / AC-024: the module imports nothing from the LLM adapter."""
    tree = ast.parse(Path(pack_builder_module.__file__).read_text(encoding="utf-8"))
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
    }
    assert not any(m.startswith("qa_agent.llm") for m in imported)


def test_a_change_diff_failure_is_an_error_that_does_not_echo_the_message() -> None:
    ev, cluster, judged = vitest_run()
    with pytest.raises(PackBuildError) as err:
        builder(FakeDiff(fail=True)).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert GITHUB_TOKEN not in str(err.value) and err.value.__cause__ is None


def test_without_a_base_commit_there_is_no_diff_and_the_pack_says_so() -> None:
    ev, cluster, judged = vitest_run()
    built = builder(standard_diff()).build(
        cluster, evidence=ev, judged=judged, change=ChangeRange(base=None, head="b" * 40)
    )
    assert "no_base_commit" in built.notes
    assert EvidenceKind.DIFF_HUNK not in kinds(built)
    assert built.pack.deterministic_facts.changed_files_count == 0


# ============================================================ diff selection and ranking
def test_diff_files_are_ranked_by_relevance_and_binary_patches_are_skipped() -> None:
    ev, cluster, judged = vitest_run()
    built = builder(standard_diff(), diff_files=10).build(
        cluster, evidence=ev, judged=judged, change=CHANGE
    )
    paths = [
        e.source.rsplit(":", 1)[-1] for e in built.pack.evidence if e.kind is EvidenceKind.DIFF_HUNK
    ]
    assert paths[0].endswith("features/x/Page.tsx")  # its basename is in the failure text
    assert paths.index("docs/notes.md") > paths.index("backend/app/util.py")
    assert paths[-1] == "frontend/package-lock.json"  # noise last
    assert "assets/logo.png" not in paths  # no patch to show


def test_diff_hunks_keep_whole_hunks_within_the_per_file_cap() -> None:
    patch = "@@ -1 +1 @@\n" + "+a\n" * 50 + "@@ -90 +90 @@\n" + "+b\n" * 700
    ev, cluster, judged = vitest_run()
    built = builder(FakeDiff([change("frontend/src/a.ts", patch)]), diff_chars_per_file=400).build(
        cluster, evidence=ev, judged=judged, change=CHANGE
    )
    (hunk,) = [e for e in built.pack.evidence if e.kind is EvidenceKind.DIFF_HUNK]
    assert "@@ -90" not in hunk.text and len(hunk.text) <= 400


# ========================================================================= test_key
@pytest.mark.parametrize(
    ("tool", "key", "expected"),
    [
        ("pytest", "tests.test_x::test_a[1]", "backend/tests/test_x.py"),
        ("pytest", "tests.test_x.TestY::test_a", "backend/tests/test_x.py"),
        ("pytest", "tests.sub.test_x::test_a", "backend/tests/sub/test_x.py"),
        ("pytest", "::test_a", None),
        ("pytest", "test_a", None),
        ("pytest", "Tests.x::t", None),
        ("pytest", "tests/test_x::t", None),
        ("vitest", f"{FRONT_FILE}::{FRONT_NAME}", FRONT_PATH),
        ("vitest", "../secret.ts::n", None),
        ("vitest", "/etc/passwd.txt::n", None),
        ("vitest", "src/a b.ts::n", None),
        ("vitest", "C:\\x\\a.ts::n", None),
        ("vitest", "src/noext::n", None),
        ("playwright", "workflows.spec.ts::A › b", "frontend/e2e/workflows.spec.ts"),
    ],
)
def test_the_file_is_derived_from_the_class_name_and_the_policy_root(tool, key, expected) -> None:
    check = next(c for c in POLICY.checks if c.tool.value == tool)
    assert derive_test_file(check, key) == expected


def test_the_pack_key_is_tool_file_and_the_unchanged_parser_key() -> None:
    ev, cluster, judged = vitest_run()
    built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert cluster.test_key == f"{FRONT_FILE}::{FRONT_NAME}"  # parser key untouched
    assert built.pack.cluster.test_key == f"vitest::{FRONT_PATH}::{cluster.test_key}"
    assert pack_test_key(Tool.VITEST, FRONT_PATH, cluster.test_key) == built.pack.cluster.test_key


def test_the_validator_accepts_the_derived_file_as_a_suspected_file() -> None:
    ev, cluster, judged = vitest_run()
    built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert file_segment_of_test_key(built.pack) == FRONT_PATH
    assert FRONT_PATH in pack_paths(built.pack)


@pytest.mark.parametrize(
    ("diff", "reason"),
    [
        (None, "test_file_unverified"),
        (FakeDiff(texts={}), "test_file_not_at_head"),
        (FakeDiff(texts={"other.ts": "x"}), "test_file_not_at_head"),
    ],
    ids=["no-source", "file-missing-at-head", "other-file-only"],
)
def test_an_unverified_file_leaves_the_segment_empty_with_the_reason(diff, reason) -> None:
    """Owner decision (2026-12-23): no invented path; the pack is still built and says why."""
    ev, cluster, judged = vitest_run()
    built = builder(diff).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert built.pack.cluster.test_key == f"vitest::::{cluster.test_key}"
    assert file_segment_of_test_key(built.pack) == ""
    assert EvidenceKind.TEST_SOURCE not in kinds(built)
    assert reason in built.notes
    assert built.pack.evidence  # the failure evidence is still there


def test_without_a_change_range_the_file_cannot_be_verified() -> None:
    ev, cluster, judged = vitest_run()
    built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged)
    assert built.pack.cluster.test_key == f"vitest::::{cluster.test_key}"
    assert "test_file_unverified" in built.notes


def test_a_class_name_that_gives_no_file_path_leaves_the_segment_empty_with_the_reason() -> None:
    files = passing_files()
    files[("junit-frontend-1", "vitest.xml")] = junit([("no extension", "t", "fail", "m", "s")])
    ev = run_evidence(files, failing_job="Frontend")
    judged = judge(POLICY, ev)
    (cluster,) = classify(POLICY, ev, judged).clusters
    built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert built.pack.cluster.test_key == f"vitest::::{cluster.test_key}"
    assert "test_file_not_derived" in built.notes


def test_a_file_lookup_error_is_not_fatal_and_is_not_echoed() -> None:
    class Broken(FakeDiff):
        def file_text(self, ref, path):
            raise RuntimeError(f"token {GITHUB_TOKEN}")

    ev, cluster, judged = vitest_run()
    built = builder(Broken()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert built.pack.cluster.test_key.startswith("vitest::::")
    assert "test_file_unverified:RuntimeError" in built.notes
    assert GITHUB_TOKEN not in " ".join(built.notes)


def test_the_file_is_looked_up_once_per_pack() -> None:
    ev, cluster, judged = vitest_run()
    diff = standard_diff()
    builder(diff).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert diff.text_calls == [("b" * 40, FRONT_PATH)]


def test_pytest_and_playwright_clusters_get_their_own_roots() -> None:
    files = passing_files()
    files[("junit-backend-1", "pytest-postgres.xml")] = junit(
        [
            ("tests.test_auth_rbac_integration", "test_a", "pass", "", ""),
            ("tests.test_postgres_integration", "test_b[x]", "fail", "boom", "trace"),
        ]
    )
    ev = run_evidence(files, failing_job="Backend")
    judged = judge(POLICY, ev)
    (cluster,) = classify(POLICY, ev, judged).clusters
    diff = FakeDiff(
        texts={"backend/tests/test_postgres_integration.py": "def test_b():\n    pass\n"}
    )
    built = builder(diff).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert built.pack.cluster.test_key == (
        "pytest::backend/tests/test_postgres_integration.py::"
        "tests.test_postgres_integration::test_b[x]"
    )
    assert built.pack.cluster.tool is Tool.PYTEST


# ======================================================================== step clusters
def step_cluster_run():
    """The Backend job fails in its integration step and wrote no JUnit file (tests never ran)."""
    files = {k: v for k, v in passing_files().items() if k[0] != "junit-backend-1"}
    ev = run_evidence(files, failing_job="Backend")
    judged = judge(POLICY, ev)
    clusters = classify(POLICY, ev, judged).clusters
    return ev, judged, clusters


def test_a_step_cluster_keeps_its_key_and_gets_a_log_tail() -> None:
    ev, judged, clusters = step_cluster_run()
    step = next(c for c in clusters if c.kind is ClusterKind.STEP)
    logs = {("Backend", step.test_key.split("::")[2]): [f"line {i}" for i in range(1, 101)]}
    built = builder(standard_diff()).build(
        step, evidence=ev, judged=judged, change=CHANGE, step_logs=logs
    )
    assert built.pack.cluster.test_key == step.test_key  # no tool::file:: prefix
    assert file_segment_of_test_key(built.pack) == ""
    (log,) = [e for e in built.pack.evidence if e.kind is EvidenceKind.LOG_EXCERPT]
    assert log.text.splitlines()[-1] == "line 100"  # the end of a failed step
    assert log.source == "log:Backend/Run integration tests#L71-L100"
    assert built.pack.deterministic_facts.check_status is CheckStatus.NOT_RUN
    assert built.pack.deterministic_facts.attempts == []


# ====================================================================== text hygiene
def test_ansi_codes_are_removed_in_every_shape() -> None:
    dirty = (
        "\x1b[36;1mred\x1b[0m ^[[90m/home/runner/work/app/frontend^[[39m "
        "[2mexpect([22m[31mreceived[39m[2m).[22mtoBe \x1b]0;title\x07done "
        "x[10] a[1m]"
    )
    cleaned = clean_text(dirty)
    assert cleaned == "red /home/runner/work/app/frontend expect(received).toBe done x[10] a[1m]"


def test_control_and_bidi_characters_are_removed_but_text_is_kept() -> None:
    assert clean_text("a\x00b\x07c\u202ed\u200be\r\nf\rg\th") == "abcde\nf\ng\th"


def test_ansi_in_log_lines_does_not_break_a_path_into_another_token() -> None:
    """T-110 handoff: a path with a colour code glued to it was not a source of the pack."""
    path = "/home/runner/work/app/app/frontend/src/features/x/Page.test.tsx"
    lines = ["a", f"^[[90m{path}^[[39m", f"FAIL {FRONT_FILE} > {FRONT_NAME}", "b"]
    ev, cluster, judged = vitest_run()
    built = builder(standard_diff()).build(
        cluster,
        evidence=ev,
        judged=judged,
        change=CHANGE,
        step_logs={("Frontend", "Run Vitest"): lines},
    )
    dumped = built.pack.model_dump_json()
    assert "^[[" not in dumped and "\\u001b" not in dumped
    assert path in pack_paths(built.pack)


# ======================================================================== misc
def test_building_twice_gives_the_same_pack() -> None:
    assert full_build().pack == full_build().pack


def test_the_result_is_a_valid_contract_model_and_round_trips() -> None:
    built = full_build()
    assert EvidencePack.model_validate_json(built.pack.model_dump_json()) == built.pack


def test_a_secret_in_the_diff_and_log_is_masked_and_counted() -> None:
    ev, cluster, judged = vitest_run()
    diff = FakeDiff(
        [change("frontend/src/a.ts", f"@@ -1 +1 @@\n+const t = '{GITHUB_TOKEN}'\n")],
        {FRONT_PATH: source_text()},
    )
    logs = {
        ("Frontend", "Run Vitest"): [f"FAIL {FRONT_FILE} > {FRONT_NAME}", f"token={GITHUB_TOKEN}"]
    }
    built = builder(diff).build(cluster, evidence=ev, judged=judged, change=CHANGE, step_logs=logs)
    assert GITHUB_TOKEN not in built.pack.model_dump_json()
    assert built.mask_report.mask_count >= 2
    assert SANITIZER.detect(built.pack.model_dump_json()) == []


# ================================================== DiffSource contract (T-201 comparison)
def test_the_diff_source_protocol_matches_the_github_implementation() -> None:
    import inspect

    from qa_agent.collect.diff_source import DiffSource, GitHubDiffSource

    for name in ("changed_files", "file_text"):
        proto = list(inspect.signature(getattr(DiffSource, name)).parameters)
        impl = list(inspect.signature(getattr(GitHubDiffSource, name)).parameters)
        assert proto == impl, name


def test_the_pack_builds_from_the_real_github_source_over_a_mock_transport() -> None:
    import httpx

    from qa_agent.collect.diff_source import GitHubDiffSource
    from qa_agent.collect.github_client import GitHubClient

    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if "/compare/" in request.url.path:
            files = [
                {
                    "filename": "frontend/src/features/x/Page.tsx",
                    "status": "modified",
                    "additions": 1,
                    "deletions": 1,
                    "patch": "@@ -1 +1 @@\n-a\n+b\n",
                }
            ]
            return httpx.Response(200, json={"files": files})
        if request.url.path.endswith(FRONT_PATH):
            return httpx.Response(200, content=source_text().encode())
        return httpx.Response(404, json={"message": "Not Found"})

    client = GitHubClient("synthetic-token", transport=httpx.MockTransport(handler))
    source = GitHubDiffSource(client, "octo", "sut")
    ev, cluster, judged = vitest_run()
    built = PackBuilder(POLICY, SANITIZER, diff_source=source).build(
        cluster, evidence=ev, judged=judged, change=CHANGE
    )
    assert built.pack.cluster.test_key.startswith(f"vitest::{FRONT_PATH}::")
    assert {EvidenceKind.DIFF_HUNK, EvidenceKind.TEST_SOURCE} <= set(kinds(built))
    assert built.pack.deterministic_facts.changed_files_count == 1
    assert any("/compare/" in c for c in calls)
