import sys
import types

import pytest

from qa_agent.cli import main


def test_area_register_is_called_and_dispatched(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = types.ModuleType("qa_agent.collect.cli")

    def register(subparsers) -> None:  # noqa: ANN001
        p = subparsers.add_parser("ping")
        p.set_defaults(func=lambda args: 7)

    fake.register = register  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "qa_agent.collect.cli", fake)
    assert main(["ping"]) == 7


def test_areas_without_cli_are_skipped(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "usage: qa-agent" in capsys.readouterr().out


def test_broken_area_cli_is_not_silently_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = types.ModuleType("qa_agent.rules.cli")
    monkeypatch.setitem(sys.modules, "qa_agent.rules.cli", fake)  # no register attribute
    with pytest.raises(AttributeError):
        main([])
