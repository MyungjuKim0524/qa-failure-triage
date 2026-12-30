"""Reverse import check of the rules package (T-110 handoff to T-112, DEC-001, AC-024).

The Judge and Classifier decide the verdict and the rule categories, so they must not be able
to read an LLM result or a guardrail decision. Two checks:

1. Static: no module of ``qa_agent.rules`` imports the LLM, guardrail, collection, evidence,
   report, eval, store, API, web or CLI packages. Relative imports and ``from pkg import name``
   are resolved to absolute names.
2. Loaded: importing every rules module in a fresh interpreter leaves none of those packages in
   ``sys.modules`` (an indirect import counts too).

Recorded exception (BL-014): ``rules/judge.py`` imports the JUnit byte parsers of
``qa_agent.parsers`` (``parse_bytes``; no file, network or clock access). It is allowed for
``judge.py`` only; any other rules module importing ``parsers`` fails here.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
RULES_DIR = ROOT / "src" / "qa_agent" / "rules"
PACKAGE = "qa_agent.rules"
FORBIDDEN = (
    "qa_agent.llm",
    "qa_agent.guardrails",
    "qa_agent.collect",
    "qa_agent.evidence",
    "qa_agent.report",
    "qa_agent.eval",
    "qa_agent.store",
    "qa_agent.api",
    "qa_agent.web",
    "qa_agent.cli",
    "httpx",
)
BL014 = "qa_agent.parsers"
BL014_ALLOWED_IN = {"judge.py"}


def _under(name: str, package: str) -> bool:
    return name == package or name.startswith(package + ".")


def imported_names(tree: ast.AST, package: str = PACKAGE) -> list[str]:
    names: list[str] = []
    parts = package.split(".")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = ".".join(parts[: max(0, len(parts) - (node.level - 1))]) if node.level else ""
            module = ".".join(x for x in (base, node.module) if x)
            names += [module] if module else []
            names += [".".join(x for x in (module, a.name) if x) for a in node.names]
    return names


def violations(source: str, filename: str) -> list[str]:
    found = []
    for name in imported_names(ast.parse(source)):
        if any(_under(name, banned) for banned in FORBIDDEN):
            found.append(name)
        elif _under(name, BL014) and filename not in BL014_ALLOWED_IN:
            found.append(name)
    return found


def _modules() -> list[Path]:
    return sorted(RULES_DIR.glob("*.py"))


def test_rules_modules_are_the_known_ones() -> None:
    names = [p.name for p in _modules()]
    assert names == [
        "__init__.py",
        "classify.py",
        "compare.py",
        "judge.py",
        "normalize.py",
        "policy.py",
    ]


@pytest.mark.parametrize("path", _modules(), ids=lambda p: p.name)
def test_rules_import_no_adapter(path: Path) -> None:
    assert violations(path.read_text(encoding="utf-8"), path.name) == []


@pytest.mark.parametrize(
    ("source", "filename"),
    [
        ("from qa_agent.llm import analysis", "judge.py"),
        ("from ..llm import analysis", "classify.py"),
        ("from qa_agent import guardrails", "judge.py"),
        ("import qa_agent.guardrails.validator as v", "policy.py"),
        ("from .. import report", "classify.py"),
        ("from qa_agent.evidence.pack_builder import PackBuilder", "judge.py"),
        ("import httpx", "normalize.py"),
        ("from qa_agent.parsers import junit_pytest", "classify.py"),  # BL-014 is judge only
        ("from qa_agent.parsers import junit_pytest", "compare.py"),  # BL-014 is judge only
        ("from ..parsers.safe_xml import parse", "policy.py"),
    ],
)
def test_checker_catches(source: str, filename: str) -> None:
    assert violations(source, filename) != [], source


@pytest.mark.parametrize(
    ("source", "filename"),
    [
        ("from qa_agent.parsers import junit_pytest", "judge.py"),
        ("from ..parsers.junit_common import JUnitResult", "judge.py"),
        ("from qa_agent.domain.models import Verdict", "classify.py"),
        ("from .policy import Policy", "classify.py"),
        ("import re", "normalize.py"),
    ],
)
def test_checker_passes(source: str, filename: str) -> None:
    assert violations(source, filename) == [], source


def test_importing_the_rules_loads_no_adapter() -> None:
    modules = [f"{PACKAGE}.{p.stem}" for p in _modules() if p.stem != "__init__"]
    code = (
        "import importlib, json, sys\n"
        f"for m in {modules!r}: importlib.import_module(m)\n"
        "print(json.dumps([sys.modules['qa_agent'].__file__, sorted(sys.modules)]))\n"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True, cwd=ROOT
    )
    origin, loaded = json.loads(out.stdout)
    assert Path(origin).resolve().is_relative_to((ROOT / "src").resolve())
    assert [m for m in loaded for banned in FORBIDDEN if _under(m, banned)] == []
    ours = {m for m in loaded if _under(m, "qa_agent")}
    allowed = ("qa_agent.domain", "qa_agent.rules", BL014)  # plus the top package itself
    assert {m for m in ours if m != "qa_agent" and not any(_under(m, a) for a in allowed)} == set()
    assert any(_under(m, BL014) for m in ours)  # the recorded exception is real (BL-014)
