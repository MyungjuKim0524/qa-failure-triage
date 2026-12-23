"""Policy TOML loading and validation (T-104, REQ-004)."""

from pathlib import Path

import pytest

from qa_agent.domain.models import Tool
from qa_agent.rules.policy import PolicyError, load_policy, parse_policy

POLICY_FILE = Path(__file__).resolve().parents[3] / "config" / "policy.academy.toml"

BASE = """
[policy]
version = "t-1"
workflow = "CI"

[[check]]
id = "unit"
job = "Backend"
tool = "pytest"
artifact = "junit-backend"
file = "unit.xml"
required = true
"""


def test_shipped_policy_describes_the_four_required_checks() -> None:
    policy = load_policy(POLICY_FILE)
    assert policy.version == "academy-2"
    assert [c.id for c in policy.checks] == [
        "pytest-unit",
        "pytest-postgres",
        "vitest",
        "playwright",
    ]
    assert all(c.required for c in policy.checks)
    assert policy.required_jobs == {"Backend", "Frontend", "E2E"}
    postgres = policy.checks[1]
    assert postgres.required_modules == (
        "tests/test_auth_rbac_integration.py",
        "tests/test_postgres_integration.py",
    )
    assert postgres.tool is Tool.PYTEST


def test_minimal_policy_parses() -> None:
    policy = parse_policy(BASE)
    assert policy.checks[0].required_modules == ()
    assert policy.checks[0].test_step is None
    assert policy.checks[0].non_environment_steps == ()


def test_shipped_policy_declares_a_test_step_for_every_check() -> None:
    """Classifier settings (T-105): without ``test_step`` the position rule cannot apply."""
    policy = load_policy(POLICY_FILE)
    assert {c.id: c.test_step for c in policy.checks} == {
        "pytest-unit": "unit tests",
        "pytest-postgres": "integration tests",
        "vitest": "Vitest",
        "playwright": "Playwright E2E",
    }
    assert all("lint" in c.non_environment_steps for c in policy.checks if c.id != "playwright")


def test_classifier_settings_parse() -> None:
    text = BASE.replace(
        "required = true",
        'required = true\ntest_step = "unit tests"\nnon_environment_steps = ["lint", "docs"]',
    )
    check = parse_policy(text).checks[0]
    assert check.test_step == "unit tests"
    assert check.non_environment_steps == ("lint", "docs")


@pytest.mark.parametrize(
    ("extra", "fragment"),
    [
        ('test_step = ""', "test_step"),
        ("test_step = 3", "test_step"),
        ('non_environment_steps = "lint"', "non_environment_steps"),
        ('non_environment_steps = ["lint", "lint"]', "non_environment_steps"),
        ('non_environment_steps = ["lint", ""]', "non_environment_steps"),
    ],
)
def test_invalid_classifier_settings_are_rejected(extra: str, fragment: str) -> None:
    with pytest.raises(PolicyError, match=fragment):
        parse_policy(BASE.replace("required = true", f"required = true\n{extra}"))


@pytest.mark.parametrize(
    ("mutation", "fragment"),
    [
        (lambda t: t + "\n[extra]\nx = 1\n", "unknown keys"),
        (lambda t: t.replace('workflow = "CI"', 'workflow = "CI"\nfoo = 1'), "unknown keys"),
        (lambda t: t.replace("required = true", "required = true\nfoo = 1"), "unknown keys"),
        (lambda t: t.replace("required = true", 'required = "yes"'), "true or false"),
        (lambda t: t.replace('tool = "pytest"', 'tool = "jest"'), "unknown tool"),
        (lambda t: t.replace('artifact = "junit-backend"', 'artifact = "../x"'), "plain name"),
        (lambda t: t.replace('file = "unit.xml"', 'file = "a/b.xml"'), "plain name"),
        (lambda t: t.replace("required = true", "required = false"), "required check"),
        (lambda t: t + "\n[[check]]" + t.split("[[check]]")[1], "duplicate check id"),
        (
            lambda t: t.replace("required = true", 'required = true\nrequired_modules = "x.py"'),
            "list of strings",
        ),
        (
            lambda t: t.replace(
                "required = true", 'required = true\nrequired_modules = ["../x.py"]'
            ),
            "unsafe module",
        ),
        (
            lambda t: t.replace(
                "required = true", 'required = true\nrequired_modules = ["a.py", "a.py"]'
            ),
            "duplicate required module",
        ),
        (lambda t: t.replace('job = "Backend"\n', ""), "missing keys"),
        (lambda t: t.replace('version = "t-1"', ""), "'version'"),
        (lambda t: t.split("[[check]]")[0], "at least one [[check]]"),
        (lambda t: "[[check]" + t, "not valid TOML"),
    ],
)
def test_invalid_policy_is_rejected(mutation, fragment: str) -> None:
    with pytest.raises(PolicyError, match=fragment.replace("[", r"\[")):
        parse_policy(mutation(BASE))


def test_missing_policy_file_is_an_error_without_path_echo(tmp_path: Path) -> None:
    with pytest.raises(PolicyError, match="cannot read policy file"):
        load_policy(tmp_path / "nope.toml")


@pytest.mark.parametrize(
    ("tool", "key", "module", "expected"),
    [
        (Tool.PYTEST, "tests.test_x::test_a", "tests/test_x.py", True),
        (Tool.PYTEST, "tests.test_x.TestK::test_a", "tests/test_x.py", True),
        (Tool.PYTEST, "tests.test_x_other::test_a", "tests/test_x.py", False),
        (Tool.PYTEST, "tests.test_y::test_a", "tests/test_x.py", False),
        (Tool.PYTEST, "test_a", "tests/test_x.py", False),
        (Tool.VITEST, "src/a.test.tsx::renders", "src/a.test.tsx", True),
        (Tool.VITEST, "src/a.test.tsx.bak::renders", "src/a.test.tsx", False),
    ],
)
def test_module_matching(tool: Tool, key: str, module: str, expected: bool) -> None:
    check = parse_policy(BASE).checks[0]
    check = type(check)(**{**check.__dict__, "tool": tool})
    assert check.module_matches(key, module) is expected


def test_source_root_defaults_to_the_repository_root_and_parses() -> None:
    assert parse_policy(BASE).checks[0].source_root == ""
    text = BASE.replace("required = true", 'required = true\nsource_root = "frontend/e2e"')
    assert parse_policy(text).checks[0].source_root == "frontend/e2e"


def test_shipped_policy_roots_match_where_each_tool_runs() -> None:
    policy = load_policy(Path(__file__).resolve().parents[3] / "config" / "policy.academy.toml")
    assert {c.id: c.source_root for c in policy.checks} == {
        "pytest-unit": "backend",
        "pytest-postgres": "backend",
        "vitest": "frontend",
        "playwright": "frontend/e2e",
    }
    assert policy.version == "academy-2"  # PackBuilder-only key: no verdict rule changed


@pytest.mark.parametrize(
    "value",
    ['"../x"', '"/abs"', '"a//b"', '"a/./b"', '"a/"', '"a b"', '"C:\\\\x"', "3", '"a/../b"'],
)
def test_unsafe_source_roots_are_rejected(value: str) -> None:
    with pytest.raises(PolicyError, match="source_root"):
        parse_policy(BASE.replace("required = true", f"required = true\nsource_root = {value}"))
