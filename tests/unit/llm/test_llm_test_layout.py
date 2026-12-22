"""Test-suite layout guard: LLM tests must not import from ``conftest``.

``conftest`` is a module name shared by several test directories; importing it by name
resolves to whichever directory was collected first, so collection then depends on
the order of paths given to pytest. Shared constants live in ``llm_fixtures``.
"""

from __future__ import annotations

import ast
from pathlib import Path

HERE = Path(__file__).resolve().parent


def test_no_llm_test_module_imports_conftest_by_name():
    offenders = []
    for path in sorted(HERE.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module == "conftest":
                offenders.append(path.name)
            if isinstance(node, ast.Import) and any(a.name == "conftest" for a in node.names):
                offenders.append(path.name)
    assert offenders == []
