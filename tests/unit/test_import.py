import importlib

import pytest

PACKAGES = [
    "qa_agent",
    "qa_agent.cli",
    "qa_agent.domain",
    "qa_agent.parsers",
    "qa_agent.collect",
    "qa_agent.rules",
    "qa_agent.guardrails",
    "qa_agent.evidence",
    "qa_agent.llm",
    "qa_agent.report",
    "qa_agent.store",
    "qa_agent.api",
    "qa_agent.web",
    "qa_agent.eval",
]


@pytest.mark.parametrize("name", PACKAGES)
def test_package_imports(name: str) -> None:
    assert importlib.import_module(name)


def test_cli_main_returns_zero() -> None:
    from qa_agent.cli import main

    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
