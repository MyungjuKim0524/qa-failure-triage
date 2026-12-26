"""PackBuilder: one failure cluster -> the sanitized, size-bounded Evidence Pack (T-107).

Requirements: REQ-007, AC-019 (allow-listed fields, size limit, no whole raw log), AC-020 (every
evidence item has a unique ``ref`` and a source location). Pure apart from the injected
``DiffSource`` (change diff and test source, read-only) and the injected Sanitizer. Nothing is
sent anywhere; the result goes through ``guarded_send`` like any other pack (DEC-006).

Facts vs. evidence
- ``deterministic_facts`` come only from the Judge and Classifier results (check status, attempt
  statuses, the changed-file count). No LLM result is read here (DEC-001, AC-024).
- Evidence is untrusted text: failure message and stack of the failed case, diff hunks of the most
  relevant changed files, a window of the step log, a window of the test source.

``cluster.test_key`` (decision of T-107, DEC-026 follow-up)
- The parser key ``classname::name`` stays the key everywhere else (cluster key, goldens).
  The pack shows ``<tool>::<file>::<classname>::<name>`` so the Validator can accept the test file
  as a suspected file. ``<file>`` is the repository path derived from the class name and the
  policy ``source_root``, and it is filled only when the file exists at the head commit (checked
  through ``DiffSource.file_text``). Otherwise the segment is empty (``<tool>::::...``). A step
  cluster keeps its ``step::<job>::<step>`` key: it has no test file.

Size limit (AC-019)
- The limit applies to the **masked** pack: ``len(pack.model_dump_json())`` after the Sanitizer,
  which is the string ``guarded_send`` serializes. A mask marker can be longer than the value it
  replaces (``a@b.co`` -> ``[MASKED:EMAIL]``), so measuring before masking would not bound it.
- Masking happens first, on whole evidence texts; trimming works on the masked text afterwards, so
  cutting can never leave a partial secret behind. After every cut the pack is sanitized and
  measured again.
- When the pack is too large, in this order and until it fits: cut ``test_source``, then
  ``log_excerpt``, then ``diff_hunk`` items (lowest ranked file first), then ``stack_excerpt``, then
  ``failure_message`` (never dropped). Each is cut as far as needed; an item that would fall below
  ``min_item_chars`` is dropped instead. Refs are assigned after the last cut (E1..En in a fixed
  kind order), so a dropped item leaves no ref behind.
- The JUnit ``source`` carries the whole test name into masking; only the masked ``source`` is cut
  (to ``SOURCE_CHARS``, with a fixed end marker), never the raw name.
- A cut log or test-source item gets its ``#L<start>-L<end>`` range recomputed from the lines that
  are left, so the range always describes the text (AC-020).

Log line numbers (FU-013, DEC-044, DEC-038 F)
- ``#L<start>-L<end>`` of a log excerpt is the original number in the step's printed output
  (``StepLines.numbers``; a plain sequence counts from 1). The window stays inside the head or
  the tail of a long step, never across the lines left out between them. A step cluster's window
  is the last ``log_lines`` lines, which are the step's real last lines. A test cluster still
  centers on the first kept line naming the test.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from qa_agent.collect.diff_source import ChangedFile, DiffSource
from qa_agent.domain.models import (
    AttemptFact,
    Category,
    CheckStatus,
    DeterministicFacts,
    EvidenceItem,
    EvidenceKind,
    EvidencePack,
    PackCluster,
    TestStatus,
    Tool,
)
from qa_agent.evidence.step_logs import StepLines
from qa_agent.guardrails.input_gate import PackSanitizer
from qa_agent.guardrails.sanitizer import SanitizeReport
from qa_agent.rules.classify import ClusterKind, FailureCluster
from qa_agent.rules.judge import FailedCase, JudgeResult, RunEvidence
from qa_agent.rules.normalize import failure_text, message_hash
from qa_agent.rules.policy import CheckPolicy, Policy

KEY_SEPARATOR = "::"
TRUNCATED = "[TRUNCATED]"
LONG_LINE = "[LINE TOO LONG, OMITTED]"
SOURCE_CHARS = 160  # longest JUnit ``source`` (after masking)
SOURCE_CUT = "..."  # fixed end marker of a ``source`` that was cut
SOURCE_PASSES = 3  # cut-and-mask rounds in ``_fit`` before a ``source`` is forced to the fixed form
SOURCE_BACKOFFS = 6  # word boundaries tried before the fixed form

ALLOWED_CATEGORIES: tuple[Category, ...] = (
    Category.PRODUCT_DEFECT,
    Category.TEST_DEFECT,
    Category.ENVIRONMENT,
    Category.FLAKY,
    Category.TO_INVESTIGATE,
)

StepKey = tuple[str, str]  # (job name, step name), as in ``evidence.step_logs``


class PackBuildError(Exception):
    """The pack cannot be built within the rules (unknown check, skeleton over the limit, ...)."""


# --------------------------------------------------------------------------- limits
@dataclass(frozen=True)
class PackLimits:
    """Size settings. ``max_chars`` is the AC-019 limit on the masked, serialized pack."""

    max_chars: int = 12_000
    failure_message_chars: int = 1_500
    stack_chars: int = 2_000
    stack_lines: int = 40
    diff_files: int = 3
    diff_chars_per_file: int = 1_800
    log_lines: int = 30
    log_chars: int = 1_800
    source_lines: int = 30
    source_chars: int = 1_800
    min_item_chars: int = 120
    # Raw text taken in before masking (whole lines only); a generous bound so one huge diff, log
    # or source file cannot slow the Sanitizer. The real limits above are applied to the masked
    # text.
    intake_chars: int = 20_000

    def __post_init__(self) -> None:
        for name, value in self.__dict__.items():
            if type(value) is not int or value < 1:
                raise ValueError(f"PackLimits.{name} must be a positive integer")
        if self.max_chars < 1_000:
            raise ValueError("PackLimits.max_chars must be at least 1000")


@dataclass(frozen=True)
class ChangeRange:
    """The commits whose difference is the change under test (``base`` None = no base)."""

    base: str | None
    head: str


@dataclass(frozen=True)
class Reduction:
    """One item cut or dropped to meet the limit (kept outside the pack)."""

    kind: EvidenceKind
    source: str
    action: Literal["truncated", "dropped"]
    reason: Literal["soft_cap", "size_limit"]


@dataclass(frozen=True)
class BuiltPack:
    pack: EvidencePack  # masked; ``size_chars`` <= the limit
    mask_report: SanitizeReport  # masks over everything collected (before any cut)
    size_chars: int  # len(pack.model_dump_json()), the number the limit applies to
    unmasked_size_chars: int  # the full candidate pack before masking and before any cut
    masked_full_size_chars: int  # the full candidate pack after masking, before any cut
    reductions: tuple[Reduction, ...]
    notes: tuple[str, ...]


# ----------------------------------------------------------------------- text hygiene
# ANSI colour codes reach the pack in three shapes: a real ESC sequence, the caret form that
# ``gh run view --log`` prints (``^[[90m``), and, in JUnit (XML cannot hold ESC), the bare
# remains (``[22m``). A colour code glued to a path makes it a different token, so the path
# would not count as a source of the pack (T-110 handoff).
_ANSI = re.compile(
    r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC (titles, hyperlinks)
    r"|\x1b\[[0-9;?]*[ -/]*[@-~]"  # real CSI
    r"|\x1b[@-Z\\-_]"  # other two-byte ESC sequences
    r"|\^\[\[[0-9;?]*[A-Za-z]"  # caret notation of a CSI
    r"|\[\d{1,3}(?:;\d{1,3})*m(?!\])"  # CSI whose ESC was dropped (SGR only)
)
# C0 except tab/newline, DEL, C1, zero-width, line/paragraph separators and bidirectional controls
# (the Validator rejects U+061C, so it must not reach the pack either).
_CONTROL = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]"
)


def clean_text(text: str) -> str:
    """Evidence text without ANSI codes and control characters; newlines normalized to LF."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _ANSI.sub("", text)
    return _CONTROL.sub("", text)


def _bounded_lines(lines: Sequence[str], max_chars: int) -> list[str]:
    """The head of ``lines`` that fits ``max_chars``, as whole lines.

    Never cuts inside a line: a cut before masking could leave the front half of a secret that
    no detector recognizes. A line longer than ``max_chars`` is replaced by a marker.
    """
    out: list[str] = []
    size = 0
    for line in lines:
        if len(line) > max_chars:
            line = LONG_LINE
        if out and size + len(line) + 1 > max_chars:
            break
        out.append(line)
        size += len(line) + 1
    return out


def _lines_within(text: str, max_lines: int, max_chars: int) -> str:
    """The head of ``text`` as whole lines within both limits (see ``_bounded_lines``)."""
    return "\n".join(_bounded_lines(text.splitlines()[:max_lines], max_chars))


def _strip_control(text: str) -> str:
    """``text`` without control and bidirectional characters (nothing else is touched)."""
    return _CONTROL.sub("", text)


def _cap_source(source: str) -> str:
    """A (masked) ``source`` cut to ``SOURCE_CHARS``, never leaving half a mask marker."""
    if len(source) <= SOURCE_CHARS:
        return source
    body = _PARTIAL_MARKER.sub("", source[: SOURCE_CHARS - len(SOURCE_CUT)])
    return body + SOURCE_CUT


def _source_candidates(source: str, *, fixed_only: bool = False) -> list[str]:
    """Cuts of an over-long masked ``source`` to try, most informative first.

    The plain cut, then cuts that step back one word at a time (a cut that lands inside the value
    of ``key=value`` leaves ``key=...``, and the end marker itself is then read as the value), then
    the fixed form ``junit:<file>#...`` (the test name is in ``cluster.test_key``), then
    ``junit:...``. Every candidate is at most ``SOURCE_CHARS`` long and the list is finite, so
    choosing one cannot loop, whatever the detectors do with the text.
    """
    room = SOURCE_CHARS - len(SOURCE_CUT)
    out: list[str] = []
    if not fixed_only:
        out.append(_cap_source(source))
        body = _PARTIAL_MARKER.sub("", source[:room])
        for _ in range(SOURCE_BACKOFFS):
            space = body.rstrip().rfind(" ")
            if space < 0:
                break
            body = _PARTIAL_MARKER.sub("", body[:space].rstrip())
            out.append(body + SOURCE_CUT)
    head = source[: source.find("#") + 1] or "junit:"
    out.append(_PARTIAL_MARKER.sub("", head[:room]) + SOURCE_CUT)
    out.append("junit:" + SOURCE_CUT)
    return out


# The start of a mask marker at the very end of a cut text: ``[``, ``[M`` ... ``[MASKED:EMA``.
_PARTIAL_MARKER = re.compile(r"\[(?:M(?:A(?:S(?:K(?:E(?:D(?::[A-Z_]*)?)?)?)?)?)?)?\Z")


def _cut(text: str, keep: int) -> str:
    """``text`` cut to about ``keep`` characters plus the truncation marker.

    Cuts at a line end when that keeps at least half, and never leaves half of a mask marker.
    """
    text = text.removesuffix("\n" + TRUNCATED)
    body = text[: max(keep - len(TRUNCATED) - 1, 0)]
    newline = body.rfind("\n")
    if newline >= len(body) // 2:
        body = body[:newline]
    body = _PARTIAL_MARKER.sub("", body)
    return f"{body}\n{TRUNCATED}" if body else TRUNCATED


# ------------------------------------------------------------------ test key / file path
_SAFE_PATH = re.compile(r"^[^\s:\\\x00-\x1f\x7f]+$")
_IDENT = re.compile(r"^[A-Za-z0-9_]+$")
_FILE_EXT = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,9}\Z")


def _split_key(test_key: str) -> tuple[str, str]:
    """(classname, name) of a parser key ``classname::name``; classname is '' when absent."""
    classname, sep, name = test_key.partition(KEY_SEPARATOR)
    return (classname, name) if sep else ("", test_key)


def derive_test_file(check: CheckPolicy, test_key: str) -> str | None:
    """Repository path of the test file, from the class name and the policy ``source_root``.

    pytest: ``tests.test_x`` -> ``<root>/tests/test_x.py`` (the first CamelCase part starts a test
    class and ends the module path). vitest/playwright: the class name is the file path. The
    result is a candidate only; the caller checks that it exists at the head commit.
    """
    classname, _ = _split_key(test_key)
    if not classname:
        return None
    if check.tool is Tool.PYTEST:
        parts: list[str] = []
        for part in classname.split("."):
            if not _IDENT.fullmatch(part) or part[:1].isupper():
                break
            parts.append(part)
        if not parts:
            return None
        relative = "/".join(parts) + ".py"
    else:
        relative = classname
    segments = relative.split("/")
    if (
        relative.startswith("/")
        or {"", ".", ".."} & set(segments)
        or not _SAFE_PATH.fullmatch(relative)
        or not _FILE_EXT.search(relative)
    ):
        return None
    return f"{check.source_root}/{relative}" if check.source_root else relative


def pack_test_key(tool: Tool, file: str, parser_key: str) -> str:
    """``<tool>::<file>::<classname>::<name>``; ``file`` may be empty (no verified file)."""
    return f"{tool.value}{KEY_SEPARATOR}{file}{KEY_SEPARATOR}{parser_key}"


# ------------------------------------------------------------------ evidence candidates
_SPAN = re.compile(r"#L\d+-L\d+\Z")


@dataclass(frozen=True)
class _Item:
    kind: EvidenceKind
    source: str
    text: str
    # (first line, last line) the text covers, when ``source`` ends in ``#L<first>-L<last>``
    span: tuple[int, int] | None = None


def _body_lines(text: str) -> int:
    """Lines of ``text`` without the truncation marker line (0 for a marker-only text).

    A blank last line counts: ``"a\n"`` is two lines, the second one empty.
    """
    if text == TRUNCATED:
        return 0
    body = text.removesuffix("\n" + TRUNCATED)
    return body.count("\n") + 1 if body else 0


def _recut(item: _Item, text: str) -> _Item:
    """``item`` with a new (cut) text; the line range is recomputed from the lines left.

    A range is only recomputed while it matches the text (masking can merge several lines into
    one marker, and then there is no line-to-line mapping to keep).
    """
    if item.span is None:
        return replace(item, text=text)
    first, last = item.span
    if _body_lines(item.text) != last - first + 1:
        return replace(item, text=text)
    last = first + max(_body_lines(text), 1) - 1
    return replace(
        item, text=text, source=_SPAN.sub(f"#L{first}-L{last}", item.source), span=(first, last)
    )


# Output order of evidence (refs are assigned in this order) and the order they are shed in.
_OUTPUT_ORDER = (
    EvidenceKind.FAILURE_MESSAGE,
    EvidenceKind.STACK_EXCERPT,
    EvidenceKind.DIFF_HUNK,
    EvidenceKind.LOG_EXCERPT,
    EvidenceKind.TEST_SOURCE,
)
_SHED_ORDER = (
    EvidenceKind.TEST_SOURCE,
    EvidenceKind.LOG_EXCERPT,
    EvidenceKind.DIFF_HUNK,
    EvidenceKind.STACK_EXCERPT,
    EvidenceKind.FAILURE_MESSAGE,
)


def _search_term(tool: Tool, name: str) -> str:
    """The part of a test name that is likely to appear in the test source and the step log."""
    if tool is Tool.PYTEST:
        return name.split("[", 1)[0]
    separator = " > " if tool is Tool.VITEST else " › "
    return name.rsplit(separator, 1)[-1]


def _window(lines: Sequence[str], center: int, size: int) -> tuple[int, int]:
    """1-based inclusive (start, end) of ``size`` lines around line ``center`` (1-based)."""
    start = max(1, center - 8)
    end = min(len(lines), start + size - 1)
    start = max(1, min(start, end - size + 1))
    return start, end


def _line_numbers(lines: Sequence[str]) -> tuple[int, ...]:
    """Original line numbers of step log lines: ``StepLines.numbers``, else 1..n (FU-013)."""
    if isinstance(lines, StepLines):
        return lines.numbers
    return tuple(range(1, len(lines) + 1))


def _segment_of(numbers: Sequence[int], index: int) -> tuple[int, int]:
    """(lo, hi) kept-line indices, hi exclusive, of the consecutive run that holds ``index``.

    Consecutive means consecutive original numbers; between head and tail of a long step the
    numbers jump, and a log window never spans that gap (DEC-044).
    """
    lo = index
    while lo > 0 and numbers[lo - 1] + 1 == numbers[lo]:
        lo -= 1
    hi = index + 1
    while hi < len(numbers) and numbers[hi - 1] + 1 == numbers[hi]:
        hi += 1
    return lo, hi


def _find_line(lines: Sequence[str], needle: str) -> int | None:
    if not needle:
        return None
    for number, line in enumerate(lines, start=1):
        if needle in line:
            return number
    return None


def _stack_line(text: str, file: str) -> int | None:
    """The line the failure text points at in ``file`` (``<basename>:<line>``), if any."""
    basename = file.rsplit("/", 1)[-1]
    match = re.search(re.escape(basename) + r":(\d+)", text)
    return int(match.group(1)) if match else None


_DOC = re.compile(r"(?:^|/)docs?/|\.(?:md|txt|rst)$", re.IGNORECASE)
_NOISE = re.compile(
    r"(?:^|/)(?:package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock)$"
    r"|\.(?:snap|svg|min\.js|map|lock)$",
    re.IGNORECASE,
)


def _rank_changes(
    files: Sequence[ChangedFile], failure: str, test_file: str, source_root: str
) -> list[ChangedFile]:
    """Changed files, most relevant to the failure first (deterministic, ties by path)."""

    def score(f: ChangedFile) -> int:
        basename = f.path.rsplit("/", 1)[-1]
        s = 0
        if f.path in failure:
            s += 4
        elif len(basename) >= 4 and basename in failure:
            s += 3
        if test_file and f.path == test_file:
            s += 3
        if source_root and f.path.startswith(source_root.split("/")[0] + "/"):
            s += 1
        if _DOC.search(f.path):
            s -= 2
        if _NOISE.search(f.path):
            s -= 3
        return s

    return sorted(files, key=lambda f: (-score(f), f.path))


def _hunks(patch: str, max_lines: int, max_chars: int) -> str:
    """Whole hunks from the start of a patch while they fit; a first hunk that does not is cut."""
    parts = re.split(r"(?m)^(?=@@ )", patch)
    out = ""
    for part in parts:
        if not part:
            continue
        if out and len(out) + len(part) > max_chars:
            break
        out += part
    return _lines_within(out or patch, max_lines, max_chars)


# ----------------------------------------------------------------------- the builder
class PackBuilder:
    def __init__(
        self,
        policy: Policy,
        sanitizer: PackSanitizer,
        *,
        diff_source: DiffSource | None = None,
        limits: PackLimits | None = None,
    ) -> None:
        self._policy = policy
        self._sanitizer = sanitizer
        self._diff = diff_source
        self._limits = limits or PackLimits()

    # ---- public
    def build(
        self,
        cluster: FailureCluster,
        *,
        evidence: RunEvidence,
        judged: JudgeResult,
        change: ChangeRange | None = None,
        step_logs: Mapping[StepKey, Sequence[str]] | None = None,
        base_status: TestStatus | None = None,
    ) -> BuiltPack:
        notes: list[str] = []
        check = self._check_of(cluster, judged)
        failed = self._failed_case(cluster, judged)

        changed: list[ChangedFile] = []
        if change is not None and change.base and self._diff is not None:
            try:
                changed = self._diff.changed_files(change.base, change.head)
            except Exception as exc:  # the message may quote repository content
                raise PackBuildError(
                    f"change diff unavailable ({type(exc).__name__}); refusing to report "
                    "changed_files_count 0 for an unknown change"
                ) from None
        elif change is None or not change.base:
            notes.append("no_base_commit")
        else:
            notes.append("no_diff_source")

        test_file, source_text = self._test_file(cluster, check, change, notes)
        failure_blob = ""
        items: list[_Item] = []
        if failed is not None:
            items, failure_blob = self._junit_items(cluster, check, failed)
        items += self._diff_items(changed, change, failure_blob, test_file or "", check)
        items += self._log_items(cluster, check, evidence, step_logs or {})
        items += self._source_items(cluster, test_file, source_text, failure_blob, change)

        facts = DeterministicFacts(
            check_status=self._check_status(cluster, check, judged),
            attempts=self._attempts(cluster, check, evidence, judged, failed),
            base_status=base_status,
            changed_files_count=len(changed),
        )
        # A step cluster's own tool is the job's first check tool (T-105 handoff); the owning
        # check, when the cluster has one, names the tool that failed.
        tool = (
            check.tool if check is not None and cluster.kind is ClusterKind.STEP else cluster.tool
        )
        # The key shown in the pack has no control or bidirectional characters; the cluster's own
        # key (clustering, goldens) is not changed.
        shown_key = _strip_control(cluster.test_key)
        key = (
            shown_key
            if cluster.kind is ClusterKind.STEP
            else pack_test_key(cluster.tool, test_file or "", shown_key)
        )
        skeleton = (
            PackCluster(test_key=key, tool=tool, occurrences=cluster.occurrences),
            facts,
        )
        return self._fit(skeleton, items, notes)

    # ---- facts
    def _check_of(self, cluster: FailureCluster, judged: JudgeResult) -> CheckPolicy | None:
        if cluster.check_id is None:
            return None
        for check in self._policy.checks:
            if check.id == cluster.check_id:
                return check
        raise PackBuildError(f"cluster refers to an unknown check {cluster.check_id!r}")

    def _check_status(
        self, cluster: FailureCluster, check: CheckPolicy | None, judged: JudgeResult
    ) -> CheckStatus:
        results = {c.check_id: c for c in judged.checks}
        if check is not None:
            return results[check.id].status
        # A step cluster no check claims: the job named in its key, worst check status first.
        _, job, _ = (cluster.test_key.split(KEY_SEPARATOR, 2) + ["", ""])[:3]
        in_job = [results[c.id] for c in self._policy.checks if c.job == job and c.id in results]
        for result in in_job:
            if result.status is not CheckStatus.PASS:
                return result.status
        if in_job:
            return in_job[0].status
        raise PackBuildError("cannot tell which check the cluster belongs to")

    @staticmethod
    def _failed_case(cluster: FailureCluster, judged: JudgeResult) -> FailedCase | None:
        if cluster.kind is ClusterKind.STEP:
            return None
        for f in judged.failed_cases:
            case = f.case
            if (
                f.check_id == cluster.check_id
                and case.result.tool is cluster.tool
                and case.result.test_key == cluster.test_key
                and message_hash(
                    failure_text(case.failure_type, case.failure_message, case.failure_text)
                )
                == cluster.message_hash
            ):
                return f
        return None

    @staticmethod
    def _attempts(
        cluster: FailureCluster,
        check: CheckPolicy | None,
        evidence: RunEvidence,
        judged: JudgeResult,
        failed: FailedCase | None,
    ) -> list[AttemptFact]:
        for candidate in judged.flaky:
            if (
                candidate.check_id == cluster.check_id
                and candidate.test_key == cluster.test_key
                and candidate.tool is cluster.tool
            ):
                return list(candidate.attempts)
        if failed is None or check is None:
            return []
        used = evidence.jobs[check.job].attempt if check.job in evidence.jobs else 1
        prefix = f"check:{check.id}:evidence_from_attempt:"
        for reason in judged.verdict.reasons:
            if reason.startswith(prefix) and reason[len(prefix) :].isdigit():
                used = int(reason[len(prefix) :])
        return [AttemptFact(n=used, status=failed.case.result.status)]

    # ---- evidence: junit
    def _junit_items(
        self, cluster: FailureCluster, check: CheckPolicy | None, failed: FailedCase
    ) -> tuple[list[_Item], str]:
        case = failed.case
        file = check.file if check is not None else "junit.xml"
        _, name = _split_key(cluster.test_key)
        # The class name is left out of the source: it is a path relative to the tool's root,
        # and the repository path of the file is already in ``cluster.test_key``. The whole name
        # goes in: it is cut only after masking (``_cap_source``), never before.
        source = f"junit:{file}#{clean_text(name)}"
        intake = self._limits.intake_chars
        header = _lines_within(
            clean_text(": ".join(p for p in (case.failure_type, case.failure_message) if p)),
            200,
            intake,
        )
        stack = clean_text(case.failure_text or "").strip()
        out: list[_Item] = []
        if header.strip():
            out.append(_Item(EvidenceKind.FAILURE_MESSAGE, source, header.strip()))
        if stack and stack != header.strip():
            out.append(
                _Item(
                    EvidenceKind.STACK_EXCERPT,
                    source,
                    _lines_within(stack, self._limits.stack_lines, self._limits.intake_chars),
                )
            )
        return out, f"{header}\n{stack}"

    # ---- evidence: diff
    def _diff_items(
        self,
        changed: Sequence[ChangedFile],
        change: ChangeRange | None,
        failure: str,
        test_file: str,
        check: CheckPolicy | None,
    ) -> list[_Item]:
        if change is None or not change.base:
            return []
        ranked = _rank_changes(changed, failure, test_file, check.source_root if check else "")
        out: list[_Item] = []
        for f in ranked:
            if len(out) >= self._limits.diff_files:
                break
            if not f.patch or not _SAFE_PATH.fullmatch(f.path):
                continue
            patch = clean_text(f.patch)
            text = _hunks(patch, 10_000, self._limits.diff_chars_per_file)
            out.append(
                _Item(
                    EvidenceKind.DIFF_HUNK,
                    f"git:{change.base[:7]}..{change.head[:7]}:{f.path}",
                    text,
                )
            )
        return out

    # ---- evidence: log
    def _log_items(
        self,
        cluster: FailureCluster,
        check: CheckPolicy | None,
        evidence: RunEvidence,
        step_logs: Mapping[StepKey, Sequence[str]],
    ) -> list[_Item]:
        located = self._log_step(cluster, check, evidence)
        if located is None:
            return []
        key, name = located
        kept = step_logs.get(key, ())
        numbers = _line_numbers(kept)
        lines = [clean_text(line) for line in kept]
        label = f"{_strip_control(key[0])}/{_strip_control(key[1])}"
        if not lines:
            return []
        size = self._limits.log_lines
        # The window stays inside one run of consecutive original lines (head or tail, FU-013):
        # ``lo``/``hi`` are its kept-line indices, ``first``/``last`` 1-based within that run.
        if cluster.kind is ClusterKind.STEP:
            lo, hi = _segment_of(numbers, len(lines) - 1)  # a failed step ends in error
            first, last = max(1, hi - lo - size + 1), hi - lo
        else:
            center = _find_line(lines, _search_term(cluster.tool, name))
            if center is None:
                return []
            lo, hi = _segment_of(numbers, center - 1)
            first, last = _window(lines[lo:hi], center - lo, size)
        window = _bounded_lines(lines[lo + first - 1 : lo + last], self._limits.intake_chars)
        start = numbers[lo + first - 1]  # original number (DEC-038 F)
        end = start + len(window) - 1
        source = f"log:{label}#L{start}-L{end}"
        return [_Item(EvidenceKind.LOG_EXCERPT, source, "\n".join(window), (start, end))]

    @staticmethod
    def _log_step(
        cluster: FailureCluster, check: CheckPolicy | None, evidence: RunEvidence
    ) -> tuple[StepKey, str] | None:
        if cluster.kind is ClusterKind.STEP:
            _, job, step = (cluster.test_key.split(KEY_SEPARATOR, 2) + ["", ""])[:3]
            return ((job, step), "") if job and step else None
        if check is None or not check.test_step or check.job not in evidence.jobs:
            return None
        needle = check.test_step.casefold()
        for step in evidence.jobs[check.job].steps:
            if needle in step.name.casefold():
                return (check.job, step.name), _split_key(cluster.test_key)[1]
        return None

    # ---- evidence: test source
    def _test_file(
        self,
        cluster: FailureCluster,
        check: CheckPolicy | None,
        change: ChangeRange | None,
        notes: list[str],
    ) -> tuple[str | None, str | None]:
        """(verified repository path, its text) of the test file; (None, None) when unknown."""
        if cluster.kind is ClusterKind.STEP or check is None:
            return None, None
        path = derive_test_file(check, cluster.test_key)
        if path is None:
            notes.append("test_file_not_derived")
            return None, None
        if self._diff is None or change is None:
            notes.append("test_file_unverified")
            return None, None
        try:
            text = self._diff.file_text(change.head, path)
        except Exception as exc:
            notes.append(f"test_file_unverified:{type(exc).__name__}")
            return None, None
        if text is None:
            notes.append("test_file_not_at_head")
            return None, None
        return path, text

    def _source_items(
        self,
        cluster: FailureCluster,
        test_file: str | None,
        source_text: str | None,
        failure_blob: str,
        change: ChangeRange | None,
    ) -> list[_Item]:
        if test_file is None or source_text is None or change is None:
            return []
        lines = clean_text(source_text).split("\n")
        center = _stack_line(failure_blob, test_file)
        if center is None or center > len(lines):
            center = _find_line(lines, _search_term(cluster.tool, _split_key(cluster.test_key)[1]))
        if center is None:
            return []
        start, end = _window(lines, center, self._limits.source_lines)
        window = _bounded_lines(lines[start - 1 : end], self._limits.intake_chars)
        end = start + len(window) - 1
        source = f"git:{change.head[:7]}:{test_file}#L{start}-L{end}"
        return [_Item(EvidenceKind.TEST_SOURCE, source, "\n".join(window), (start, end))]

    # ---- masking and the size limit
    @staticmethod
    def _assemble(
        skeleton: tuple[PackCluster, DeterministicFacts], items: Sequence[_Item]
    ) -> EvidencePack:
        ordered = sorted(items, key=lambda i: _OUTPUT_ORDER.index(i.kind))  # stable
        return EvidencePack(
            cluster=skeleton[0],
            deterministic_facts=skeleton[1],
            evidence=[
                EvidenceItem(ref=f"E{n}", kind=i.kind, source=i.source, text=i.text)
                for n, i in enumerate(ordered, start=1)
            ],
            allowed_categories=list(ALLOWED_CATEGORIES),
        )

    def _mask(
        self, skeleton: tuple[PackCluster, DeterministicFacts], items: Sequence[_Item]
    ) -> tuple[list[_Item], tuple[PackCluster, DeterministicFacts], SanitizeReport, int]:
        """Mask the assembled pack; returns the masked items back, in the same order."""
        ordered = sorted(items, key=lambda i: _OUTPUT_ORDER.index(i.kind))
        masked, report = self._sanitizer.sanitize_pack(self._assemble(skeleton, ordered))
        # same order as ``ordered``; the line range of an item survives masking
        again = [
            replace(item, source=e.source, text=e.text)
            for item, e in zip(ordered, masked.evidence, strict=True)
        ]
        return (
            again,
            (masked.cluster, masked.deterministic_facts),
            report,
            len(masked.model_dump_json()),
        )

    def _fit(
        self,
        skeleton: tuple[PackCluster, DeterministicFacts],
        items: list[_Item],
        notes: list[str],
    ) -> BuiltPack:
        limits = self._limits
        raw_size = len(self._assemble(skeleton, items).model_dump_json())
        items, skeleton, report, full_size = self._mask(skeleton, items)
        reductions: list[Reduction] = []

        # soft caps, on the masked text
        caps = {
            EvidenceKind.FAILURE_MESSAGE: limits.failure_message_chars,
            EvidenceKind.STACK_EXCERPT: limits.stack_chars,
            EvidenceKind.DIFF_HUNK: limits.diff_chars_per_file,
            EvidenceKind.LOG_EXCERPT: limits.log_chars,
            EvidenceKind.TEST_SOURCE: limits.source_chars,
        }
        capped: list[_Item] = []
        for item in items:
            if len(item.text) > caps[item.kind]:
                reductions.append(Reduction(item.kind, item.source, "truncated", "soft_cap"))
                item = _recut(item, _cut(item.text, caps[item.kind]))
            capped.append(item)
        items = capped

        passes = 0
        while True:
            items, skeleton, extra, size = self._mask(skeleton, items)
            report = report.merged(extra)
            items, recapped = self._cap_sources(skeleton, items, fixed_only=passes >= SOURCE_PASSES)
            if recapped:
                passes += 1
                continue  # a cut ``source`` is masked and measured again like any other text
            if size <= limits.max_chars:
                break
            items = self._shed(items, size - limits.max_chars, reductions)
        pack = self._assemble(skeleton, items)
        return BuiltPack(
            pack=pack,
            mask_report=report,
            size_chars=size,
            unmasked_size_chars=raw_size,
            masked_full_size_chars=full_size,
            reductions=tuple(reductions),
            notes=tuple(notes),
        )

    def _is_stable_source(
        self, skeleton: tuple[PackCluster, DeterministicFacts], source: str
    ) -> bool:
        """True when masking leaves ``source`` as it is (checked with the pack's own Sanitizer)."""
        probe = _Item(EvidenceKind.FAILURE_MESSAGE, source, "")
        masked, _ = self._sanitizer.sanitize_pack(self._assemble(skeleton, [probe]))
        return masked.evidence[0].source == source

    def _cap_sources(
        self,
        skeleton: tuple[PackCluster, DeterministicFacts],
        items: list[_Item],
        *,
        fixed_only: bool = False,
    ) -> tuple[list[_Item], bool]:
        """Cut the JUnit ``source`` of every item to ``SOURCE_CHARS``; (items, anything cut).

        A cut ``source`` is used only if masking would leave it unchanged: ``key=...`` is not
        (``...`` becomes the value). Otherwise the next candidate is tried, ending in a fixed form
        (``_source_candidates``). With ``fixed_only`` the first candidate is the fixed form.
        """
        out: list[_Item] = []
        changed = False
        chosen: dict[str, str] = {}
        for item in items:
            if (
                item.kind in (EvidenceKind.FAILURE_MESSAGE, EvidenceKind.STACK_EXCERPT)
                and len(item.source) > SOURCE_CHARS
            ):
                if item.source not in chosen:
                    candidates = _source_candidates(item.source, fixed_only=fixed_only)
                    chosen[item.source] = next(
                        (c for c in candidates if self._is_stable_source(skeleton, c)),
                        candidates[-1],
                    )
                item = replace(item, source=chosen[item.source])
                changed = True
            out.append(item)
        return out, changed

    def _shed(self, items: list[_Item], over: int, reductions: list[Reduction]) -> list[_Item]:
        """Cut or drop the least valuable item that can still give something up."""
        limits = self._limits
        slack = max(16, over // 4)
        for kind in _SHED_ORDER:
            candidates = [i for i, item in enumerate(items) if item.kind is kind]
            # lowest-ranked first: diff hunks were added best-first
            for index in reversed(candidates):
                item = items[index]
                target = len(item.text) - over - slack
                if target >= limits.min_item_chars:
                    reductions.append(Reduction(kind, item.source, "truncated", "size_limit"))
                    items[index] = _recut(item, _cut(item.text, target))
                    return items
                if kind is EvidenceKind.FAILURE_MESSAGE:
                    if len(item.text) <= limits.min_item_chars:
                        continue
                    reductions.append(Reduction(kind, item.source, "truncated", "size_limit"))
                    items[index] = _recut(item, _cut(item.text, limits.min_item_chars))
                    return items
                reductions.append(Reduction(kind, item.source, "dropped", "size_limit"))
                del items[index]
                return items
        raise PackBuildError("pack skeleton alone exceeds the size limit")
