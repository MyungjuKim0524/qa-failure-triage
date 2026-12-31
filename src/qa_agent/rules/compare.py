"""Pure CI run comparator (T-303, REQ-006, AC-016..018, DEC-051).

Deterministic and pure: no I/O, no clock, no network, no parser imports. Never modifies
``RunVerdict`` or ``CheckResult`` (DEC-001). Compares two runs using the Judge outputs and
the per-check test-case statuses extracted by ``rules.judge.used_check_cases``.

Rules (``compare-1``)
- Run-level comparability (fail closed):
  1. Both runs must have the same non-empty repository.
  2. Both runs must be judged with the same policy version and identical check definitions.
  3. The base run's Judge verdict must be ``PASS`` (strictly enforced; ``UNSTABLE``/``FAIL``/
     ``BLOCKED`` bases are rejected as ``INCOMPARABLE(base_not_pass)``).
  4. ``base.run_id != target.run_id`` (``same_run``).
  5. Chronological order: timezone-aware ISO-8601 ``base.created_at < target.created_at``.
  If any condition fails, ``comparison_verdict = INCOMPARABLE`` and no check/case diff is emitted.
- Check-level comparability (per policy check, sorted by ``check_id``):
  - Base check ``NOT_RUN``/``N/A`` (possible under a ``PASS`` base only for non-required checks)
    or absent cases -> ``base_check_unusable``, no case comparison, contributes
    ``INCOMPARABLE_PARTIAL``.
  - Base check has evidence and target check is ``NOT_RUN``/``N/A`` (or absent cases) ->
    ``check_not_run_in_target`` (no case expansion into ``DISAPPEARED``).
  - Both have evidence -> classify every key in ``base_keys | target_keys``.
- Case classification (P=PASSED, F=FAILED/ERROR, S=SKIPPED, None=absent):
  - ``NEW_FAILURE``: (P/S/None) -> F (``base_absent=True`` when base is None)
  - ``PERSISTENT_FAILURE``: F -> F
  - ``RESOLVED``: F -> P
  - ``DISAPPEARED``: (P/F/S) -> None
  - ``NEW_SKIP``: (P/F) -> S (F -> S catches failures hidden by skipping)
  - ``ADDED``: None -> (P/S)
  - Remaining (P -> P, S -> S, S -> P): counted in ``unchanged`` only.
- Comparison verdict priority (DEC-051):
  ``INCOMPARABLE`` > ``REGRESSION`` > ``INCOMPARABLE_PARTIAL`` > ``CHANGED`` > ``SAME``.
  ``REGRESSION`` triggers when any required check has >= 1 ``NEW_FAILURE``, ``DISAPPEARED``, or
  ``NEW_SKIP``.
- Gate verdict composition (DEC-051 D4-B):
  - Judge ``FAIL`` / ``BLOCKED`` -> keep Judge verdict.
  - Judge ``PASS`` / ``UNSTABLE`` + ``REGRESSION`` -> ``BLOCKED``
    (reason ``compare:<check>:<kind>:<n>``).
  - Judge ``PASS`` / ``UNSTABLE`` + ``INCOMPARABLE*`` -> keep Judge verdict + warning.
  - Otherwise -> keep Judge verdict.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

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
from qa_agent.rules.judge import JudgeResult

RULE_VERSION = "compare-1"

# Run-level incomparability reason codes
REPO_MISSING = "repo_missing"
REPO_MISMATCH = "repo_mismatch"
POLICY_VERSION_MISMATCH = "policy_version_mismatch"
POLICY_CHECKS_MISMATCH = "policy_checks_mismatch"
BASE_NOT_PASS = "base_not_pass"
SAME_RUN = "same_run"
CREATED_AT_MISSING = "created_at_missing"
CREATED_AT_INVALID = "created_at_invalid"
BASE_NOT_OLDER_THAN_TARGET = "base_not_older_than_target"

# Check-level notes
CHECK_NOT_RUN_IN_TARGET = "check_not_run_in_target"
BASE_CHECK_UNUSABLE = "base_check_unusable"

INCOMPARABLE_WARNING = "비교 불가: 테스트 누락을 확인하지 못함"

REGRESSION_KINDS: tuple[CaseChangeKind, ...] = (
    CaseChangeKind.NEW_FAILURE,
    CaseChangeKind.DISAPPEARED,
    CaseChangeKind.NEW_SKIP,
)

_ALL_KINDS: tuple[CaseChangeKind, ...] = tuple(sorted(CaseChangeKind, key=lambda k: k.value))


@dataclass(frozen=True)
class RunSnapshot:
    """Pure input representing one judged run and its per-check test-case statuses."""

    ref: RunRef
    judged: JudgeResult
    cases_by_check: Mapping[str, Mapping[str, TestStatus]]


def _zero_counts() -> dict[CaseChangeKind, int]:
    return {kind: 0 for kind in _ALL_KINDS}


def _is_failure(status: TestStatus | None) -> bool:
    return status in (TestStatus.FAILED, TestStatus.ERROR)


def classify_case(base: TestStatus | None, target: TestStatus | None) -> CaseChangeKind | None:
    """Classify one test key's transition from ``base`` to ``target``, or None if unchanged."""
    if base is None and target is None:
        return None
    if target is None:
        return CaseChangeKind.DISAPPEARED
    if _is_failure(target):
        if _is_failure(base):
            return CaseChangeKind.PERSISTENT_FAILURE
        return CaseChangeKind.NEW_FAILURE
    if base is None:
        return CaseChangeKind.ADDED
    if target is TestStatus.SKIPPED:
        if base is TestStatus.PASSED or _is_failure(base):
            return CaseChangeKind.NEW_SKIP
        return None  # S -> S
    # target is PASSED
    if _is_failure(base):
        return CaseChangeKind.RESOLVED
    return None  # P -> P, S -> P


def _parse_iso_aware(value: str) -> datetime | None:
    """Parse an ISO-8601 timestamp requiring an explicit timezone offset (e.g. Z or +00:00)."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed


def _check_run_comparability(base: RunSnapshot, target: RunSnapshot) -> list[str]:
    reasons: list[str] = []
    if not base.ref.repo or not target.ref.repo:
        reasons.append(REPO_MISSING)
    elif base.ref.repo != target.ref.repo:
        reasons.append(REPO_MISMATCH)

    if base.judged.verdict.policy_version != target.judged.verdict.policy_version:
        reasons.append(POLICY_VERSION_MISMATCH)
    else:
        base_defs = sorted((c.check_id, c.required) for c in base.judged.checks)
        target_defs = sorted((c.check_id, c.required) for c in target.judged.checks)
        if base_defs != target_defs:
            reasons.append(POLICY_CHECKS_MISMATCH)

    if base.judged.verdict.verdict is not Verdict.PASS:
        reasons.append(BASE_NOT_PASS)

    if base.ref.run_id == target.ref.run_id:
        reasons.append(SAME_RUN)

    if not base.ref.created_at or not target.ref.created_at:
        reasons.append(CREATED_AT_MISSING)
    else:
        base_dt = _parse_iso_aware(base.ref.created_at)
        target_dt = _parse_iso_aware(target.ref.created_at)
        if base_dt is None or target_dt is None:
            reasons.append(CREATED_AT_INVALID)
        elif not (base_dt < target_dt):
            reasons.append(BASE_NOT_OLDER_THAN_TARGET)

    return reasons


def compute_gate(
    judge_verdict: Verdict,
    comparison_verdict: ComparisonVerdict,
    regression_reasons: Sequence[str] = (),
) -> GateDecision:
    """Compose the gate verdict without altering the Judge verdict (DEC-051 D4-B)."""
    if judge_verdict in (Verdict.FAIL, Verdict.BLOCKED):
        return GateDecision(
            judge_verdict=judge_verdict,
            comparison_verdict=comparison_verdict,
            gate_verdict=judge_verdict,
            reasons=tuple(regression_reasons),
            warning=None,
        )
    if comparison_verdict is ComparisonVerdict.REGRESSION:
        return GateDecision(
            judge_verdict=judge_verdict,
            comparison_verdict=comparison_verdict,
            gate_verdict=Verdict.BLOCKED,
            reasons=tuple(regression_reasons),
            warning=None,
        )
    if comparison_verdict in (
        ComparisonVerdict.INCOMPARABLE,
        ComparisonVerdict.INCOMPARABLE_PARTIAL,
    ):
        return GateDecision(
            judge_verdict=judge_verdict,
            comparison_verdict=comparison_verdict,
            gate_verdict=judge_verdict,
            reasons=(),
            warning=INCOMPARABLE_WARNING,
        )
    return GateDecision(
        judge_verdict=judge_verdict,
        comparison_verdict=comparison_verdict,
        gate_verdict=judge_verdict,
        reasons=(),
        warning=None,
    )


def _ref_from_snapshot(snapshot: RunSnapshot) -> RunRef:
    """Ensure ``RunRef`` verdict and policy_version always reflect the authoritative Judge."""
    return RunRef(
        run_id=snapshot.ref.run_id,
        repo=snapshot.ref.repo,
        head_sha=snapshot.ref.head_sha,
        created_at=snapshot.ref.created_at,
        policy_version=snapshot.judged.verdict.policy_version,
        verdict=snapshot.judged.verdict.verdict,
        input_digest=snapshot.ref.input_digest,
    )


def compare_runs(base: RunSnapshot, target: RunSnapshot) -> RunComparison:
    """Compare ``target`` against ``base`` deterministically (``compare-1``)."""
    base_ref = _ref_from_snapshot(base)
    target_ref = _ref_from_snapshot(target)
    target_verdict = target.judged.verdict.verdict

    run_reasons = _check_run_comparability(base, target)
    if run_reasons:
        gate = compute_gate(target_verdict, ComparisonVerdict.INCOMPARABLE)
        return RunComparison(
            rule_version=RULE_VERSION,
            base=base_ref,
            target=target_ref,
            comparison_verdict=ComparisonVerdict.INCOMPARABLE,
            reasons=tuple(run_reasons),
            checks=(),
            counts=_zero_counts(),
            unchanged=0,
            gate=gate,
        )

    base_checks = {c.check_id: c for c in base.judged.checks}
    target_checks = {c.check_id: c for c in target.judged.checks}

    check_results: list[CheckComparison] = []
    total_counts = _zero_counts()
    total_unchanged = 0
    check_reasons: list[str] = []
    regression_reasons: list[str] = []
    has_partial_incomparable = False
    has_any_change = False

    for check_id in sorted(base_checks):
        b_chk = base_checks[check_id]
        t_chk = target_checks[check_id]
        b_cases = base.cases_by_check.get(check_id)
        t_cases = target.cases_by_check.get(check_id)

        if b_chk.status in (CheckStatus.NOT_RUN, CheckStatus.NA) or b_cases is None:
            has_partial_incomparable = True
            check_reasons.append(f"check:{check_id}:{BASE_CHECK_UNUSABLE}")
            check_results.append(
                CheckComparison(
                    check_id=check_id,
                    required=b_chk.required,
                    base_status=b_chk.status,
                    target_status=t_chk.status,
                    status=CheckComparisonStatus.BASE_CHECK_UNUSABLE,
                    note=BASE_CHECK_UNUSABLE,
                    base_case_count=0,
                    target_case_count=len(t_cases) if t_cases is not None else 0,
                    unchanged=0,
                    counts=_zero_counts(),
                    changes=(),
                )
            )
            continue

        if t_chk.status in (CheckStatus.NOT_RUN, CheckStatus.NA) or t_cases is None:
            has_any_change = True
            check_reasons.append(f"check:{check_id}:{CHECK_NOT_RUN_IN_TARGET}")
            check_results.append(
                CheckComparison(
                    check_id=check_id,
                    required=b_chk.required,
                    base_status=b_chk.status,
                    target_status=t_chk.status,
                    status=CheckComparisonStatus.CHECK_NOT_RUN_IN_TARGET,
                    note=CHECK_NOT_RUN_IN_TARGET,
                    base_case_count=len(b_cases),
                    target_case_count=0,
                    unchanged=0,
                    counts=_zero_counts(),
                    changes=(),
                )
            )
            continue

        counts = _zero_counts()
        changes: list[CaseChange] = []
        unchanged = 0
        for key in sorted(set(b_cases) | set(t_cases)):
            b_status = b_cases.get(key)
            t_status = t_cases.get(key)
            kind = classify_case(b_status, t_status)
            if kind is None:
                unchanged += 1
                continue
            counts[kind] += 1
            changes.append(
                CaseChange(
                    check_id=check_id,
                    kind=kind,
                    test_key=key,
                    base_status=b_status,
                    target_status=t_status,
                    base_absent=(kind is CaseChangeKind.NEW_FAILURE and b_status is None),
                )
            )

        changes.sort(key=lambda c: (c.check_id, c.kind.value, c.test_key))
        if changes:
            has_any_change = True
        for kind in _ALL_KINDS:
            total_counts[kind] += counts[kind]
        total_unchanged += unchanged

        if b_chk.required:
            for kind in sorted(REGRESSION_KINDS, key=lambda k: k.value):
                if counts[kind] > 0:
                    regression_reasons.append(f"compare:{check_id}:{kind.value}:{counts[kind]}")

        check_results.append(
            CheckComparison(
                check_id=check_id,
                required=b_chk.required,
                base_status=b_chk.status,
                target_status=t_chk.status,
                status=CheckComparisonStatus.COMPARED,
                note=None,
                base_case_count=len(b_cases),
                target_case_count=len(t_cases),
                unchanged=unchanged,
                counts=counts,
                changes=tuple(changes),
            )
        )

    if regression_reasons:
        comparison_verdict = ComparisonVerdict.REGRESSION
    elif has_partial_incomparable:
        comparison_verdict = ComparisonVerdict.INCOMPARABLE_PARTIAL
    elif has_any_change:
        comparison_verdict = ComparisonVerdict.CHANGED
    else:
        comparison_verdict = ComparisonVerdict.SAME

    gate = compute_gate(target_verdict, comparison_verdict, regression_reasons)
    return RunComparison(
        rule_version=RULE_VERSION,
        base=base_ref,
        target=target_ref,
        comparison_verdict=comparison_verdict,
        reasons=tuple([*check_reasons, *regression_reasons]),
        checks=tuple(check_results),
        counts=total_counts,
        unchanged=total_unchanged,
        gate=gate,
    )
