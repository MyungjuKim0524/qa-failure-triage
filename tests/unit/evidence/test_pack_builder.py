"""PackBuilder: allow-listed fields, refs and sources, masked-size limit, test_key (T-107).

Requirements: AC-019 (allowed fields, size limit on the masked pack, no whole raw log), AC-020
(unique refs with a source location). Synthetic data only (CI-safe); the real archive runs are in
``test_pack_builder_archive.py``. The DiffSource is a fake: no network.
"""

from __future__ import annotations

import ast
import dataclasses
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
    LONG_LINE,
    SOURCE_CHARS,
    SOURCE_CUT,
    SOURCE_PASSES,
    TRUNCATED,
    ChangeRange,
    PackBuilder,
    PackBuildError,
    PackLimits,
    _cut,
    _source_candidates,
    clean_text,
    derive_test_file,
    pack_test_key,
)
from qa_agent.evidence.step_logs import TAIL_LINES, StepLines, parse_step_logs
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


# ===================================================== T-107 review fixes (REVISE, 2026-12-25)
def junit_sources(built) -> list[str]:
    kinds_ = (EvidenceKind.FAILURE_MESSAGE, EvidenceKind.STACK_EXCERPT)
    return [e.source for e in built.pack.evidence if e.kind in kinds_]


def line_range(source: str) -> tuple[int, int]:
    first, last = re.search(r"#L(\d+)-L(\d+)$", source).groups()
    return int(first), int(last)


def lines_left(text: str) -> int:
    """Lines of an evidence text, without the truncation marker line (a blank last line counts)."""
    lines = text.split("\n")
    if lines[-1] == TRUNCATED:
        lines.pop()
    return len(lines)


# ---- B-1: the test name is masked before the JUnit source is cut
def test_b1_a_secret_in_a_test_name_is_masked_before_the_junit_source_is_cut() -> None:
    """The source used to keep the first 160 raw characters of the name: a token that started
    near that position was cut in half, and the front half is no detector's pattern."""
    for lead in range(100, 200):
        name = "t" * lead + " " + GITHUB_TOKEN
        ev, cluster, judged = vitest_run(name=name)
        built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
        dumped = built.pack.model_dump_json()
        assert GITHUB_TOKEN[:8] not in dumped and GITHUB_TOKEN[16:24] not in dumped, lead
        assert SANITIZER.detect(dumped) == [], lead
        assert all(len(src) <= SOURCE_CHARS for src in junit_sources(built))


def test_b1_an_email_in_a_test_name_is_masked_before_the_junit_source_is_cut() -> None:
    for lead in range(100, 200):
        name = "t" * lead + " first.last@corp.io"
        ev, cluster, judged = vitest_run(name=name)
        built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
        dumped = built.pack.model_dump_json()
        assert "first.l" not in dumped and "corp.io" not in dumped, lead
        assert SANITIZER.detect(dumped) == [], lead


def test_b1_a_long_masked_source_is_cut_with_a_fixed_end_marker_and_no_half_marker() -> None:
    name = "case " + " ".join("u@v.co" for _ in range(40))  # masks to 40 x [MASKED:EMAIL]
    seen_cut = False
    for extra in range(14):  # shift the cut point through the marker
        ev, cluster, judged = vitest_run(name="x" * extra + name)
        built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
        for src in junit_sources(built):
            assert len(src) <= SOURCE_CHARS
            assert src.endswith(SOURCE_CUT)
            assert not re.search(r"\[(?:M(?:A(?:S(?:K(?:E(?:D(?::[A-Z_]*)?)?)?)?)?)?)?\Z", src[:-3])
            seen_cut = True
        assert built.size_chars <= 12_000
    assert seen_cut


def test_b1_a_short_source_is_kept_whole() -> None:
    built = full_build()
    assert junit_sources(built) == [f"junit:vitest.xml#{FRONT_NAME}"] * 2


# ---- S-1: the line range of a cut log / test source describes the text that is left
def wide_build(limit: int = 12_000, **limits):
    """30-line log and source windows of 100-character lines (3,000 characters each)."""
    ev, cluster, judged = vitest_run()
    texts = {FRONT_PATH: "\n".join(f"  expect(line{n}, {'x' * 80})" for n in range(1, 61))}
    texts[FRONT_PATH] = texts[FRONT_PATH].replace("(line20,", "(FAILING,")
    logs = {("Frontend", "Run Vitest"): [f"FAIL {FRONT_FILE} > {FRONT_NAME}"] + ["log " * 25] * 60}
    return builder(FakeDiff([], texts), max_chars=limit, **limits).build(
        cluster, evidence=ev, judged=judged, change=CHANGE, step_logs=logs
    )


def ranged(built, kind: EvidenceKind):
    (item,) = [e for e in built.pack.evidence if e.kind is kind]
    return item


@pytest.mark.parametrize("kind", [EvidenceKind.LOG_EXCERPT, EvidenceKind.TEST_SOURCE])
def test_s1_the_range_follows_the_lines_left_after_a_soft_cap_cut(kind) -> None:
    built = wide_build()
    item = ranged(built, kind)
    assert item.text.endswith(TRUNCATED)
    assert any(r.kind is kind and r.reason == "soft_cap" for r in built.reductions)
    first, last = line_range(item.source)
    assert last - first + 1 == lines_left(item.text)
    assert last - first + 1 < PackLimits().log_lines  # it really is shorter than the window


@pytest.mark.parametrize("kind", [EvidenceKind.LOG_EXCERPT, EvidenceKind.TEST_SOURCE])
def test_s1_the_range_follows_the_lines_left_after_a_size_limit_cut(kind) -> None:
    cut_at = []
    for limit in range(1_000, 9_000, 50):
        built = wide_build(limit, log_chars=10_000, source_chars=10_000)
        for item in built.pack.evidence:
            if item.kind in (EvidenceKind.LOG_EXCERPT, EvidenceKind.TEST_SOURCE):
                first, last = line_range(item.source)
                assert last - first + 1 == lines_left(item.text), (limit, item.kind)
        if any(
            r.kind is kind and r.action == "truncated" and r.reason == "size_limit"
            for r in built.reductions
        ):
            cut_at.append(limit)
    assert cut_at  # the size-limit cut of this kind really happened at some limit


def test_s1_a_cut_in_the_middle_of_a_line_counts_that_line() -> None:
    ev, cluster, judged = vitest_run()
    logs = {("Frontend", "Run Vitest"): [f"FAIL {FRONT_FILE} > {FRONT_NAME}", "w" * 1_000] * 30}
    built = builder(standard_diff(), log_chars=1_100).build(
        cluster, evidence=ev, judged=judged, change=CHANGE, step_logs=logs
    )
    item = ranged(built, EvidenceKind.LOG_EXCERPT)
    first, last = line_range(item.source)
    assert item.text.endswith(TRUNCATED) and last - first + 1 == lines_left(item.text)


# ---- S-2: what a cut makes detectable is masked again
def test_s2_a_cut_that_creates_a_new_finding_is_masked_again() -> None:
    """``a@example.com`` is a reserved domain (not masked); cut to ``a@example.co`` it is an
    email. The loop masks after every cut, or ``guarded_send`` would do it later and the pack
    would grow past the limit it was measured against."""
    hit = False
    for lead in range(365, 385):
        message = "x" * lead + " a@example.com " + "y" * 200
        ev, cluster, judged = vitest_run(message=message, stack="")
        built = builder(failure_message_chars=400).build(cluster, evidence=ev, judged=judged)
        text = built.pack.evidence[0].text
        dumped = built.pack.model_dump_json()
        assert SANITIZER.detect(dumped) == [], lead
        again, report = SANITIZER.sanitize_pack(built.pack)
        assert again == built.pack and report.mask_count == 0, lead
        assert len(again.model_dump_json()) == built.size_chars
        if text.removesuffix("\n" + TRUNCATED).endswith("[MASKED:EMAIL]"):
            hit = True
            assert built.mask_report.mask_counts.get("EMAIL") == 1
    assert hit  # at least one lead cut the address into a new finding


def test_s2_the_same_holds_for_a_size_limit_cut() -> None:
    """The cut point of a size-limit cut does not depend on where the address sits, so scanning
    the address position finds the lead that makes the cut fall inside it."""
    hit = False
    for lead in range(520, 600):
        message = "x" * lead + " a@example.com " + "y" * 600
        ev, cluster, judged = vitest_run(message=message, stack="")
        built = builder(max_chars=1_200, failure_message_chars=20_000).build(
            cluster, evidence=ev, judged=judged
        )
        again, report = SANITIZER.sanitize_pack(built.pack)
        assert again == built.pack and report.mask_count == 0, lead
        assert built.size_chars <= 1_200
        assert any(r.reason == "size_limit" for r in built.reductions)
        hit = hit or "[MASKED:EMAIL]" in built.pack.evidence[0].text
    assert hit


# ---- N-1: no start of a mask marker is left at a cut
@pytest.mark.parametrize("tail", ["[", "[M", "[MA", "[MAS", "[MASK", "[MASKE", "[MASKED"])
def test_n1_a_cut_removes_every_partial_start_of_a_mask_marker(tail) -> None:
    for extra in ("", ":", ":E", ":EMA", ":EMAIL"):
        if extra and tail != "[MASKED":
            continue
        text = "a" * 200 + tail + extra + "AIL]" * (extra == ":EMAIL") + "tail"
        keep = 200 + len(tail + extra) + len(TRUNCATED) + 1
        cut = _cut(text, keep)
        assert cut == "a" * 200 + "\n" + TRUNCATED, (tail, extra)


def test_n1_a_complete_marker_and_ordinary_brackets_are_kept() -> None:
    keep = 200 + len("[MASKED:EMAIL]") + len(TRUNCATED) + 1
    text = "a" * 200 + "[MASKED:EMAIL]" + "z" * 50
    assert _cut(text, keep) == "a" * 200 + "[MASKED:EMAIL]\n" + TRUNCATED
    text = "a" * 200 + "x[1]" + "z" * 50
    assert _cut(text, 200 + 4 + len(TRUNCATED) + 1) == "a" * 200 + "x[1]\n" + TRUNCATED


# ---- N-2: control and bidirectional characters
@pytest.mark.parametrize("char", ["\u061c", "\u2028", "\u2029", "\u202e", "\u0085", "\u200b"])
def test_n2_clean_text_removes_what_the_validator_rejects(char) -> None:
    assert clean_text(f"a{char}b") == "ab"


def test_n2_the_pack_key_carries_no_control_characters_but_the_cluster_key_keeps_them() -> None:
    bad = "\u202e\u061c\u2028"
    ev, cluster, judged = vitest_run(name=f"opens{bad} thing")
    assert bad[0] in cluster.test_key  # the cluster's own key is not changed
    built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert built.pack.cluster.test_key.endswith("::opens thing")
    assert not any(c in built.pack.model_dump_json() for c in bad)


def test_n2_the_log_source_carries_no_control_characters() -> None:
    bad = "\u202e\u061c\u2028"
    ev, cluster, judged = vitest_run()
    ev = dataclasses.replace(
        ev,
        jobs={
            **ev.jobs,
            "Frontend": dataclasses.replace(
                ev.jobs["Frontend"],
                steps=tuple(
                    dataclasses.replace(st, name=st.name + bad) if "Vitest" in st.name else st
                    for st in ev.jobs["Frontend"].steps
                ),
            ),
        },
    )
    logs = {("Frontend", "Run Vitest" + bad): [f"FAIL {FRONT_FILE} > {FRONT_NAME}", "x"]}
    built = builder(standard_diff()).build(
        cluster, evidence=ev, judged=judged, change=CHANGE, step_logs=logs
    )
    (log,) = [e for e in built.pack.evidence if e.kind is EvidenceKind.LOG_EXCERPT]
    assert log.source == "log:Frontend/Run Vitest#L1-L2"
    assert not any(c in built.pack.model_dump_json() for c in bad)


def test_n2_a_step_cluster_key_in_the_pack_carries_no_control_characters() -> None:
    ev, judged, clusters = step_cluster_run()
    step = next(c for c in clusters if c.kind is ClusterKind.STEP)
    dirty = dataclasses.replace(step, test_key=step.test_key + "\u202e")
    built = builder(standard_diff()).build(dirty, evidence=ev, judged=judged, change=CHANGE)
    assert built.pack.cluster.test_key == step.test_key
    assert dirty.test_key != step.test_key


# ---- N-3: the intake limit also bounds log and test-source windows
def test_n3_a_huge_log_line_and_source_line_are_replaced_before_masking() -> None:
    ev, cluster, judged = vitest_run()
    texts = {FRONT_PATH: source_text().replace("expect(line20)", "z" * 5_000)}
    logs = {("Frontend", "Run Vitest"): [f"FAIL {FRONT_FILE} > {FRONT_NAME}", "q" * 5_000, "end"]}
    built = builder(FakeDiff([], texts), intake_chars=1_000).build(
        cluster, evidence=ev, judged=judged, change=CHANGE, step_logs=logs
    )
    dumped = built.pack.model_dump_json()
    assert "q" * 100 not in dumped and "z" * 100 not in dumped
    assert dumped.count(LONG_LINE) == 2
    for kind in (EvidenceKind.LOG_EXCERPT, EvidenceKind.TEST_SOURCE):
        item = ranged(built, kind)
        first, last = line_range(item.source)
        assert last - first + 1 == lines_left(item.text)


def test_n3_the_intake_limit_shortens_the_window_and_the_range_follows() -> None:
    ev, cluster, judged = vitest_run()
    texts = {FRONT_PATH: "\n".join(f"  expect(line{n}, {'x' * 80})" for n in range(1, 61))}
    texts[FRONT_PATH] = texts[FRONT_PATH].replace("(line20,", "(FAILING,")
    logs = {("Frontend", "Run Vitest"): [f"FAIL {FRONT_FILE} > {FRONT_NAME}"] + ["log " * 25] * 60}
    built = builder(FakeDiff([], texts), intake_chars=1_000, log_chars=5_000).build(
        cluster, evidence=ev, judged=judged, change=CHANGE, step_logs=logs
    )
    for kind in (EvidenceKind.LOG_EXCERPT, EvidenceKind.TEST_SOURCE):
        item = ranged(built, kind)
        first, last = line_range(item.source)
        assert last - first + 1 == lines_left(item.text) < PackLimits().log_lines
        assert len(item.text) <= 1_000
    assert "FAILING" in ranged(built, EvidenceKind.TEST_SOURCE).text


# ---- N-5: the failed case of a cluster is the one with its message; unsafe diff paths skipped
def test_n5_two_clusters_of_one_key_each_get_their_own_failure_message() -> None:
    """A duplicate testcase (DEC-024) gives two clusters with the same check and key."""
    files = passing_files()
    files[("junit-frontend-1", "vitest.xml")] = junit(
        [
            (FRONT_FILE, FRONT_NAME, "fail", "first failure text", ""),
            (FRONT_FILE, FRONT_NAME, "fail", "second failure text", ""),
        ]
    )
    ev = run_evidence(files, failing_job="Frontend")
    judged = judge(POLICY, ev)
    clusters = classify(POLICY, ev, judged).clusters
    assert len(clusters) == 2 and len({c.message_hash for c in clusters}) == 2
    texts = []
    for cluster in clusters:
        built = builder().build(cluster, evidence=ev, judged=judged)
        texts.append(built.pack.evidence[0].text)
    assert sorted(texts) == ["first failure text", "second failure text"]


@pytest.mark.parametrize(
    "path",
    ["frontend/src/a b.ts", "frontend/src/a:b.ts", "frontend\\src\\a.ts", "frontend/src/a\x01.ts"],
)
def test_n5_a_changed_path_the_pack_cannot_name_safely_gets_no_diff_item(path) -> None:
    ev, cluster, judged = vitest_run()
    diff = FakeDiff([change(path), change("frontend/src/ok.ts")], {})
    built = builder(diff).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    sources = [e.source for e in built.pack.evidence if e.kind is EvidenceKind.DIFF_HUNK]
    assert sources == ["git:aaaaaaa..bbbbbbb:frontend/src/ok.ts"]
    assert built.pack.deterministic_facts.changed_files_count == 2  # still counted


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


# ===================================================== T-107 REVISE 2 (2026-12-25)
# ---- B-2: cutting and masking a ``source`` must end, whatever the cut lands in
# A cut that lands inside the value of ``key=value`` leaves ``key=...``; the end marker is then
# read as the value, masked again, and the source is over the limit again.
B2_FRAGMENTS = {
    "token=": "token=abcdefghijklmnop",
    "password: ": "password: abcdefghijkl",
    "api_key=": "api_key=abcdefghijkl",
    "secret quoted": 'secret="abc def"',
    "authorization": "Authorization: Bearer abcdefghijklmnopqrstu",
    "pytest parameter": "case[token=abcdefgh]",
}
PARTIAL_MARKER = re.compile(r"\[(?:M(?:A(?:S(?:K(?:E(?:D(?::[A-Z_]*)?)?)?)?)?)?)?\Z")
MASK_CALL_LIMIT = 12  # a default build masks 2-4 times; a loop would exceed this at once


@pytest.fixture
def spy_on_masking(monkeypatch):
    """Turn a build that does not end into a failure: no new dependency, no timer thread."""
    calls = [0]
    original = PackBuilder._mask

    def counting(self, *args, **kwargs):
        calls[0] += 1
        if calls[0] > MASK_CALL_LIMIT:
            raise AssertionError(f"the pack is masked again and again ({calls[0]} rounds)")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(PackBuilder, "_mask", counting)
    return calls


def assert_sources_are_final(built, label) -> None:
    for src in junit_sources(built):
        assert len(src) <= SOURCE_CHARS, label
        assert not PARTIAL_MARKER.search(src.removesuffix(SOURCE_CUT)), label
    again, report = SANITIZER.sanitize_pack(built.pack)
    assert again == built.pack and report.mask_count == 0, label  # masking changes nothing
    assert len(again.model_dump_json()) == built.size_chars, label


@pytest.mark.parametrize("label", list(B2_FRAGMENTS))
def test_b2_a_key_value_in_a_test_name_cannot_make_the_source_cut_loop(label, spy_on_masking):
    fragment = B2_FRAGMENTS[label]
    most_rounds = 0
    for lead in range(100, 141):
        spy_on_masking[0] = 0
        ev, cluster, judged = vitest_run(name="t" * lead + " " + fragment + " end")
        built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
        most_rounds = max(most_rounds, spy_on_masking[0])
        assert_sources_are_final(built, (label, lead))
        assert fragment[-8:] not in built.pack.model_dump_json(), (label, lead)
    assert most_rounds > 1  # some lead really cut the source


def test_b2_the_first_candidates_step_back_and_the_last_is_a_fixed_form() -> None:
    masked = "junit:vitest.xml#" + "t" * 131 + " token=[MASKED:SECRET_KV]"  # 174 characters
    candidates = _source_candidates(masked)
    assert candidates[0].endswith("token=...")  # the plain cut: ``token=...`` is read as a value
    assert any(c.endswith("t...") and "token" not in c for c in candidates)  # stepped back
    assert candidates[-2:] == ["junit:vitest.xml#...", "junit:..."]
    assert all(len(c) <= SOURCE_CHARS and c.endswith(SOURCE_CUT) for c in candidates)
    assert all(not PARTIAL_MARKER.search(c.removesuffix(SOURCE_CUT)) for c in candidates)
    assert _source_candidates(masked, fixed_only=True) == ["junit:vitest.xml#...", "junit:..."]


def test_b2_a_cut_that_would_be_masked_again_steps_back_to_a_word_boundary() -> None:
    built = full_build()
    skeleton = (built.pack.cluster, built.pack.deterministic_facts)
    masked = "junit:vitest.xml#" + "t" * 131 + " token=[MASKED:SECRET_KV]"  # 174 characters
    item = pack_builder_module._Item(EvidenceKind.FAILURE_MESSAGE, masked, "text")
    cut, changed = builder()._cap_sources(skeleton, [item])
    assert changed
    (final,) = [i.source for i in cut]
    assert final == "junit:vitest.xml#" + "t" * 131 + SOURCE_CUT  # the key and its value are gone
    assert SANITIZER.sanitize_text(final)[0] == final
    # the plain cut is not usable: masking turns ``token=...`` back into a long source
    assert (
        SANITIZER.sanitize_text(_source_candidates(masked)[0])[0] != _source_candidates(masked)[0]
    )


def test_b2_a_name_without_a_boundary_gets_the_fixed_form(spy_on_masking) -> None:
    ev, cluster, judged = vitest_run(name="t" * 130 + "[token=abcdefghijklmnop]")
    built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
    assert_sources_are_final(built, "no boundary")
    assert set(junit_sources(built)) == {"junit:vitest.xml#..."}
    assert "token=abc" not in built.pack.model_dump_json()


def test_b2_a_cut_that_the_pack_masks_differently_still_ends_in_the_fixed_form(
    spy_on_masking,
) -> None:
    """The check of a cut ``source`` sees the source alone. A detector that also looks at the
    other fields could disagree; the number of rounds is bounded in ``_fit`` itself."""

    class ContextSanitizer:
        def sanitize_pack(self, pack):
            masked, report = SANITIZER.sanitize_pack(pack)
            if not any(e.text for e in masked.evidence):
                return masked, report  # the single-source check sees no text
            grown = [
                e.model_copy(update={"source": e.source[:-3] + "[MASKED:" + "X" * 40 + "]"})
                if e.source.startswith("junit:")
                and e.source.endswith("...")
                and not e.source.endswith("#...")
                else e
                for e in masked.evidence
            ]
            return masked.model_copy(update={"evidence": grown}), report

    ev, cluster, judged = vitest_run(name="t" * 200)
    built = PackBuilder(POLICY, ContextSanitizer(), diff_source=standard_diff()).build(
        cluster, evidence=ev, judged=judged, change=CHANGE
    )
    assert set(junit_sources(built)) == {"junit:vitest.xml#..."}
    assert spy_on_masking[0] <= SOURCE_PASSES + 3
    assert len(built.pack.model_dump_json()) == built.size_chars


# ---- S-1 (rest): a blank last line is a line of the window
def blank_window_build(shape: str, limit: int = 12_000, **limits):
    """Windows of 100-character lines whose last line (or last two) is blank."""
    src = [f"  expect(line{n}, {'x' * 80})" for n in range(1, 61)]
    src[19] = src[19].replace("expect(", "FAILING expect(")
    log = [f"FAIL {FRONT_FILE} > {FRONT_NAME}"] + ["log " * 25] * 60
    if shape == "last_blank":  # window L12-L41 / L1-L30
        src[40], log[29] = "", ""
        text = "\n".join(src)
    elif shape == "two_blank":
        src[39] = src[40] = log[28] = log[29] = ""
        text = "\n".join(src)
    else:  # file_end: a file that ends with a newline, so the window ends in an empty line
        text = "\n".join(src[:30]) + "\n"
        log = log[:25] + [""]
    ev, cluster, judged = vitest_run()
    return builder(FakeDiff([], {FRONT_PATH: text}), max_chars=limit, **limits).build(
        cluster,
        evidence=ev,
        judged=judged,
        change=CHANGE,
        step_logs={("Frontend", "Run Vitest"): log},
    )


RANGED = (EvidenceKind.LOG_EXCERPT, EvidenceKind.TEST_SOURCE)
BLANK_SHAPES = ["last_blank", "two_blank", "file_end"]


@pytest.mark.parametrize("shape", BLANK_SHAPES)
def test_s1_rest_an_uncut_window_with_blank_last_lines_is_counted_whole(shape) -> None:
    built = blank_window_build(shape, log_chars=10_000, source_chars=10_000)
    items = [e for e in built.pack.evidence if e.kind in RANGED]
    assert len(items) == 2 and not built.reductions
    for item in items:
        first, last = line_range(item.source)
        assert last - first + 1 == lines_left(item.text) and not item.text.endswith(TRUNCATED)
        assert item.text.endswith("\n")  # the blank last line is really there


@pytest.mark.parametrize("kind", RANGED)
@pytest.mark.parametrize("shape", BLANK_SHAPES)
def test_s1_rest_a_soft_cap_cut_recomputes_the_range_of_a_window_with_blank_last_lines(
    shape, kind
) -> None:
    built = blank_window_build(shape, log_chars=900, source_chars=900)
    item = ranged(built, kind)
    assert item.text.endswith(TRUNCATED)
    assert any(r.kind is kind and r.reason == "soft_cap" for r in built.reductions)
    first, last = line_range(item.source)
    assert last - first + 1 == lines_left(item.text) < 30


@pytest.mark.parametrize("kind", RANGED)
@pytest.mark.parametrize("shape", BLANK_SHAPES)
def test_s1_rest_a_size_limit_cut_recomputes_the_range_of_a_window_with_blank_last_lines(
    shape, kind
) -> None:
    cut_at = []
    for limit in range(1_000, 9_000, 50):
        built = blank_window_build(shape, limit, log_chars=10_000, source_chars=10_000)
        for item in built.pack.evidence:
            if item.kind in RANGED:
                first, last = line_range(item.source)
                assert last - first + 1 == lines_left(item.text), (limit, item.kind)
        if any(
            r.kind is kind and r.reason == "size_limit" and r.action == "truncated"
            for r in built.reductions
        ):
            cut_at.append(limit)
    assert cut_at


# ---- N-9: a cut that makes a new finding is masked again, and the source ends clean
def test_n9_a_source_cut_that_creates_a_finding_ends_without_it() -> None:
    """``a@example.com`` is not masked (reserved domain); a cut at ``a@example.co`` is an email.
    The final source has no finding, the size was measured on the final pack."""
    cut_into_it = 0
    for lead in range(115, 140):
        name = "t" * lead + " a@example.com tail"
        ev, cluster, judged = vitest_run(name=name)
        built = builder(standard_diff()).build(cluster, evidence=ev, judged=judged, change=CHANGE)
        for src in junit_sources(built):
            assert SANITIZER.detect(src) == [], lead
            assert "a@example.co" not in src.replace("a@example.com", ""), lead
            cut_into_it += len(src) < len("junit:vitest.xml#" + name)
        assert SANITIZER.detect(built.pack.model_dump_json()) == [], lead
        assert_sources_are_final(built, lead)
    assert cut_into_it  # some leads really cut the source


# ============================================ FU-013: head + tail lines, original line numbers
VITEST_STEP = ("Frontend", "Run Vitest")
FAIL_LINE = f"FAIL {FRONT_FILE} > {FRONT_NAME}"


def kept_step(key: tuple[str, str], total: int, marks: Mapping[int, str]) -> StepLines:
    """Lines 1..total of one step file (``output line <n>``, ``marks`` replace some), as
    ``parse_step_logs`` keeps them: head and tail with original numbers."""
    texts = [marks.get(n, f"output line {n}") for n in range(1, total + 1)]
    body = "".join(f"2026-01-01T00:00:00.0Z {t}\n" for t in texts)
    return parse_step_logs({key: body})[key]


def log_item(built):
    (log,) = [e for e in built.pack.evidence if e.kind is EvidenceKind.LOG_EXCERPT]
    return log


def assert_numbers_match_text(log, total: int, marks: Mapping[int, str]) -> tuple[int, int]:
    first, last = line_range(log.source)
    expected = [marks.get(n, f"output line {n}") for n in range(first, last + 1)]
    assert log.text.splitlines() == expected  # every line sits at its original number
    assert 1 <= first <= last <= total
    return first, last


def vitest_long_build(total: int, marks: Mapping[int, str], **limits):
    ev, cluster, judged = vitest_run()
    logs = {VITEST_STEP: kept_step(VITEST_STEP, total, marks)}
    return builder(standard_diff(), **limits).build(
        cluster, evidence=ev, judged=judged, change=CHANGE, step_logs=logs
    )


def test_fu013_a_step_cluster_window_is_the_real_last_lines() -> None:
    ev, judged, clusters = step_cluster_run()
    step = next(c for c in clusters if c.kind is ClusterKind.STEP)
    key = ("Backend", step.test_key.split("::")[2])
    built = builder(standard_diff()).build(
        step, evidence=ev, judged=judged, change=CHANGE, step_logs={key: kept_step(key, 1000, {})}
    )
    log = log_item(built)
    assert log.source == "log:Backend/Run integration tests#L971-L1000"  # not L371-L400 (N-4)
    assert assert_numbers_match_text(log, 1000, {}) == (971, 1000)


@pytest.mark.parametrize(
    ("at", "window"),
    [
        (3000, (2992, 3021)),  # inside the tail
        (3300 - TAIL_LINES + 1, (2901, 2930)),  # first tail line: the window does not reach back
        (3295, (3271, 3300)),  # near the end
        (400, (371, 400)),  # last head line: the window does not reach forward into the tail
        (50, (42, 71)),  # inside the head, as before
    ],
)
def test_fu013_a_test_window_has_original_numbers_and_stays_in_head_or_tail(at, window) -> None:
    marks = {at: FAIL_LINE}
    log = log_item(vitest_long_build(3300, marks))
    assert assert_numbers_match_text(log, 3300, marks) == window
    assert FAIL_LINE in log.text


def test_fu013_the_first_kept_line_naming_the_test_is_still_the_centre() -> None:
    marks = {60: FAIL_LINE, 3100: FAIL_LINE}
    log = log_item(vitest_long_build(3300, marks))
    assert assert_numbers_match_text(log, 3300, marks) == (52, 81)


def test_fu013_a_test_named_only_in_the_left_out_middle_gets_no_log_window() -> None:
    built = vitest_long_build(3300, {1500: FAIL_LINE})
    assert EvidenceKind.LOG_EXCERPT not in kinds(built)


def test_fu013_a_step_window_never_spans_the_gap() -> None:
    ev, judged, clusters = step_cluster_run()
    step = next(c for c in clusters if c.kind is ClusterKind.STEP)
    key = ("Backend", step.test_key.split("::")[2])
    kept = StepLines(["a1", "a2", "a3", "z9", "z10"], [1, 2, 3, 9, 10])
    built = builder(standard_diff()).build(
        step, evidence=ev, judged=judged, change=CHANGE, step_logs={key: kept}
    )
    log = log_item(built)
    assert log.source.endswith("#L9-L10") and log.text == "z9\nz10"


def test_fu013_a_cut_tail_window_keeps_its_original_first_number() -> None:
    marks = {3000 + i: "w" * 300 for i in range(1, 25)} | {3000: FAIL_LINE}
    log = log_item(vitest_long_build(3300, marks, log_chars=1_100))
    first, last = line_range(log.source)
    assert log.text.endswith(TRUNCATED)
    assert first == 2992 and last - first + 1 == lines_left(log.text)


def test_fu013_the_classifier_reads_an_environment_signature_in_the_tail() -> None:
    ev, judged, clusters = step_cluster_run()
    step = next(c for c in clusters if c.kind is ClusterKind.STEP)
    key = ("Backend", step.test_key.split("::")[2])
    assert step.rule is None  # without a log nothing decides this step
    signature = "server did not become ready in 60s"
    in_tail = {key: kept_step(key, 3000, {2990: signature})}
    in_middle = {key: kept_step(key, 3000, {1500: signature})}
    (tail_step,) = [
        c
        for c in classify(POLICY, ev, judged, step_logs=in_tail).clusters
        if c.test_key == step.test_key
    ]
    (middle_step,) = [
        c
        for c in classify(POLICY, ev, judged, step_logs=in_middle).clusters
        if c.test_key == step.test_key
    ]
    assert tail_step.rule is not None and tail_step.rule.startswith("env:")
    assert middle_step.rule is None  # the left-out middle is not read (bounded, DEC-044)


# ---- REV-037 SF-1: a window that starts at the first output line keeps L1
@pytest.mark.parametrize(("total", "at", "window"), [(23, 3, (1, 23)), (3300, 5, (1, 30))])
def test_fu013_a_window_near_the_first_line_starts_at_line_1(total, at, window) -> None:
    marks = {at: FAIL_LINE}
    log = log_item(vitest_long_build(total, marks))
    assert log.source.endswith(f"#L{window[0]}-L{window[1]}")
    assert assert_numbers_match_text(log, total, marks) == window
    assert log.text.splitlines()[0] == "output line 1"  # the first printed line is in the window


# ============================================== FU-018 PEM key cut by the log window (DEC-052)
def test_a_private_key_cut_by_the_log_window_does_not_reach_the_pack() -> None:
    """The window is cut before masking: here it starts inside the key body, so the BEGIN line
    is not in the pack. No body line may survive and the ``#L`` range must stay exact."""
    import base64
    import random

    data = base64.b64encode(random.Random(7).randbytes(2350)).decode("ascii")
    key_body = [
        data[i : i + 64] for i in range(0, len(data), 64)
    ]  # 49 lines, longer than the window
    dash = "-" * 5
    end = f"{dash}END RSA PRIVATE KEY{dash}"
    ev, judged, clusters = step_cluster_run()
    step = next(c for c in clusters if c.kind is ClusterKind.STEP)
    lines = [f"line {i}" for i in range(1, 81)] + [f"{dash}BEGIN RSA PRIVATE KEY{dash}"]
    lines += key_body + [end, "Error: exit 1"]  # the 30-line tail starts in the body
    logs = {("Backend", step.test_key.split("::")[2]): lines}
    built = builder(standard_diff()).build(
        step, evidence=ev, judged=judged, change=CHANGE, step_logs=logs
    )
    (log,) = [e for e in built.pack.evidence if e.kind is EvidenceKind.LOG_EXCERPT]
    assert log.source == f"log:Backend/Run integration tests#L{len(lines) - 29}-L{len(lines)}"
    rows = log.text.split("\n")
    assert len(rows) == 30 and rows[-1] == "Error: exit 1"
    assert rows[:-1] == ["[MASKED:PRIVATE_KEY]"] * 29  # body tail + END, line by line
    dumped = built.pack.model_dump_json()
    assert not any(line in dumped for line in key_body)
    assert SANITIZER.detect(dumped) == []


@pytest.mark.parametrize(
    ("position", "tail_slice", "expected_first_row"),
    [
        ("head-begin-without-end", 28, "line 1"),
        ("middle-body-only", 45, "[MASKED:PRIVATE_KEY]"),
    ],
)
def test_a_private_key_window_head_and_middle_do_not_reach_the_pack(
    position: str, tail_slice: int, expected_first_row: str
) -> None:
    """DEC-052 window boundaries: BEGIN without END (rule 2) and body only (rule 4)."""
    import base64
    import random

    data = base64.b64encode(random.Random(11).randbytes(2350)).decode("ascii")
    key_body = [data[i : i + 64] for i in range(0, len(data), 64)]
    dash = "-" * 5
    ev, judged, clusters = step_cluster_run()
    step = next(c for c in clusters if c.kind is ClusterKind.STEP)
    lines = ["line 1", f"{dash}BEGIN RSA PRIVATE KEY{dash}", *key_body[:tail_slice]]
    logs = {("Backend", step.test_key.split("::")[2]): lines}
    built = builder(standard_diff()).build(
        step, evidence=ev, judged=judged, change=CHANGE, step_logs=logs
    )
    (log,) = [e for e in built.pack.evidence if e.kind is EvidenceKind.LOG_EXCERPT]
    assert log.source == f"log:Backend/Run integration tests#L{len(lines) - 29}-L{len(lines)}"
    rows = log.text.split("\n")
    assert len(rows) == 30, position
    assert rows[0] == expected_first_row and rows[1:] == ["[MASKED:PRIVATE_KEY]"] * 29
    dumped = built.pack.model_dump_json()
    assert not any(line in dumped for line in key_body)
    assert SANITIZER.detect(dumped) == []
