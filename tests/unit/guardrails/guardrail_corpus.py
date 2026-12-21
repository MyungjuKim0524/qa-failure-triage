"""Synthetic corpus loader and paths for input guardrail tests."""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CORPUS_PATH = ROOT / "tests" / "fixtures" / "guardrails" / "corpus.json"
PACK_DIR = ROOT / "tests" / "fixtures" / "packs"
CONFIG_PATH = ROOT / "config" / "sanitizer.toml"

# Uppercase + digits so the filler satisfies every token alphabet (incl. AWS ids).
_FILLER = "SYNTHETIC0FAKE1TOKEN2VALUE3FIXTURE4NOT5A6REAL7SECRET8X9"
_FAKE = re.compile(r"\{\{FAKE:([A-Za-z_-]*):([0-9]+)\}\}")


def expand(text: str) -> str:
    """Expand {{FAKE:<prefix>:<n>}} to <prefix> + n deterministic filler characters."""

    def repl(m: re.Match[str]) -> str:
        n = int(m.group(2))
        return m.group(1) + "".join(itertools.islice(itertools.cycle(_FILLER), n))

    return _FAKE.sub(repl, text)


def load_corpus() -> dict:
    raw = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    for case in raw["cases"]:
        case["text"] = expand(case["text"])
        case["secrets"] = [expand(s) for s in case["secrets"]]
    return raw


CORPUS = load_corpus()


def corpus_environ() -> dict[str, str]:
    env: dict[str, str] = {}
    for case in CORPUS["cases"]:
        for name, value in case.get("env", {}).items():
            assert env.setdefault(name, value) == value, f"conflicting env value for {name}"
    return env

