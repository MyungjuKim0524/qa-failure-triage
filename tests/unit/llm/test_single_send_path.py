"""Static checks: the only way to a provider is TriageAnalyzer -> guarded_send (T-109a).

If one of these fails because a new caller was added, route that caller through
TriageAnalyzer instead of widening the allow-list.
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[3] / "src" / "qa_agent"
NETWORK_MODULES = {"collect/github_client.py", "llm/bemyagent.py"}


def modules():
    for path in sorted(SRC.rglob("*.py")):
        yield path.relative_to(SRC).as_posix(), ast.parse(path.read_text(encoding="utf-8"))


def enclosing_functions(tree: ast.AST) -> dict[ast.AST, str]:
    """Node -> name of the innermost enclosing function (ast.walk visits outer first)."""
    owner: dict[ast.AST, str] = {}
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef):
            for node in ast.walk(fn):
                if node is not fn:
                    owner[node] = fn.name
    return owner


def test_transmit_is_called_only_by_the_analyzer_send_step():
    callers = []
    for name, tree in modules():
        owner = enclosing_functions(tree)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "transmit"
            ):
                callers.append((name, owner.get(node)))
    assert callers == [("llm/analysis.py", "_transmit")]


def test_analyzer_send_step_is_used_only_as_guarded_send_argument():
    uses = []
    for name, tree in modules():
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr == "_transmit":
                uses.append((name, tree, node))
    assert len(uses) == 1
    name, tree, attr = uses[0]
    calls = [
        call
        for call in ast.walk(tree)
        if isinstance(call, ast.Call)
        and isinstance(call.func, ast.Name)
        and call.func.id == "guarded_send"
        and any(kw.arg == "send" and kw.value is attr for kw in call.keywords)
    ]
    assert name == "llm/analysis.py" and len(calls) == 1


def test_http_clients_live_only_in_adapter_modules():
    importers = set()
    for name, tree in modules():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(
                a.name.split(".")[0] in {"httpx", "requests", "urllib3", "http"} for a in node.names
            ):
                importers.add(name)
            if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in {
                "httpx",
                "requests",
                "urllib3",
                "http",
            }:
                importers.add(name)
    assert importers <= NETWORK_MODULES
    assert "llm/bemyagent.py" in importers
