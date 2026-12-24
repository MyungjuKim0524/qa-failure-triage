"""AC-034: every synthetic corpus case is fully masked (PRIV-001)."""

import random

import pytest
from guardrail_corpus import CONFIG_PATH, CORPUS, corpus_environ

from qa_agent.guardrails.detectors import MARKER_RE, DetectorKind
from qa_agent.guardrails.sanitizer import Sanitizer

CASES = CORPUS["cases"]
KEEP = CORPUS["keep"]

# PRIV-001 targets -> detector kinds that must have normal and variant cases.
REQUIRED_KINDS = {k.value for k in DetectorKind}


@pytest.fixture(scope="module")
def sanitizer() -> Sanitizer:
    return Sanitizer.from_config(CONFIG_PATH, environ=corpus_environ())


def test_corpus_covers_every_kind_with_normal_and_variant():
    for kind in REQUIRED_KINDS:
        variants = {c["variant"] for c in CASES if c["kind"] == kind}
        assert {"normal", "variant"} <= variants, kind


def test_corpus_ids_unique_and_secrets_present_in_text():
    ids = [c["id"] for c in CASES] + [k["id"] for k in KEEP]
    assert len(ids) == len(set(ids))
    for case in CASES:
        assert case["secrets"], case["id"]
        for secret in case["secrets"]:
            assert secret in case["text"], case["id"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_case_fully_masked(sanitizer, case):
    masked, report = sanitizer.sanitize_text(case["text"])
    for secret in case["secrets"]:
        assert secret not in masked, case["id"]
    assert sanitizer.detect(masked) == [], case["id"]
    if case["kind"] != "MIXED":
        assert report.mask_counts.get(case["kind"], 0) >= 1, (case["id"], report.mask_counts)
    assert f"[MASKED:{case['kind']}]" in masked or case["kind"] == "MIXED"


@pytest.mark.parametrize("case", KEEP, ids=lambda c: c["id"])
def test_keep_cases_unchanged(sanitizer, case):
    masked, report = sanitizer.sanitize_text(case["text"])
    assert masked == case["text"]
    assert report.mask_count == 0


@pytest.mark.parametrize("seed", range(25))
def test_random_mix_never_leaks(sanitizer, seed):
    """Property-style check: corpus secrets embedded among keep text and random
    separators never survive sanitizing, and nothing remains for the residual check."""
    rng = random.Random(seed)
    picked = rng.sample(CASES, k=6)
    fillers = [k["text"] for k in rng.sample(KEEP, k=3)]
    seps = [" ", "\n", " | ", "\t", " :: "]
    parts = [c["text"] for c in picked] + fillers
    rng.shuffle(parts)
    text = "".join(p + rng.choice(seps) for p in parts)
    masked, _ = sanitizer.sanitize_text(text)
    for case in picked:
        for secret in case["secrets"]:
            assert secret not in masked, (seed, case["id"])
    assert sanitizer.detect(masked) == []


def test_each_marker_written_counts_once(sanitizer):
    """FU-006 count rule: overlapping findings become one marker, counted once under
    the marker's kind, so the reported total equals the markers written."""
    for case in CASES + KEEP:
        before = len(MARKER_RE.findall(case["text"]))
        masked, report = sanitizer.sanitize_text(case["text"])
        assert report.mask_count == len(MARKER_RE.findall(masked)) - before, case["id"]
        for kind, n in report.mask_counts.items():
            assert masked.count(f"[MASKED:{kind}]") >= n, case["id"]


def test_sanitizing_is_idempotent(sanitizer):
    for case in CASES:
        once, _ = sanitizer.sanitize_text(case["text"])
        twice, report = sanitizer.sanitize_text(once)
        assert twice == once, case["id"]
        assert report.mask_count == 0
