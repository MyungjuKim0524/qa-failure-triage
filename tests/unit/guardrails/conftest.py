"""Fixtures for input guardrail tests (synthetic data only)."""

import pytest
from guardrail_corpus import PACK_DIR

from qa_agent.domain.models import EvidencePack


@pytest.fixture
def pack01() -> EvidencePack:
    return EvidencePack.model_validate_json(
        (PACK_DIR / "pack-01-product-defect.json").read_text(encoding="utf-8")
    )
