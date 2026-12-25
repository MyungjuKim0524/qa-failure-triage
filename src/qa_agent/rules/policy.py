"""Required-check policy (TOML) for the Judge (T-104, REQ-004).

The policy is the only source of "what must have run". It is read with the standard library
``tomllib`` and validated strictly: unknown keys, duplicate check ids, unsafe artifact or file
names and a policy without any required check are all rejected, so a typo in the file cannot
silently weaken the verdict.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qa_agent.domain.models import Tool

_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
_MODULE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_./-]*$")
_TOP_KEYS = frozenset({"policy", "check"})
_POLICY_KEYS = frozenset({"version", "workflow"})
_CHECK_KEYS = frozenset(
    {
        "id",
        "job",
        "tool",
        "artifact",
        "file",
        "required",
        "required_modules",
        "test_step",
        "non_environment_steps",
        "source_root",
    }
)
_CHECK_REQUIRED_KEYS = frozenset({"id", "job", "tool", "artifact", "file", "required"})


class PolicyError(ValueError):
    """The policy file is missing, malformed or internally inconsistent."""


@dataclass(frozen=True)
class CheckPolicy:
    """One check: a JUnit ``file`` inside the artifact ``<artifact>-<attempt>`` of ``job``."""

    id: str
    job: str
    tool: Tool
    artifact: str
    file: str
    required: bool
    required_modules: tuple[str, ...] = ()
    # Classifier only (T-105): the step that runs this check's tests, and steps before it whose
    # failure is a code or quality finding (lint, generated-doc check) rather than environment.
    # Both are matched as case-insensitive substrings of the CI step name.
    test_step: str | None = None
    non_environment_steps: tuple[str, ...] = ()
    # PackBuilder only (T-107): the repository directory the test tool runs in (``backend``,
    # ``frontend``, ``frontend/e2e``). JUnit class names are relative to it, so it turns them
    # into repository paths. ``""`` = the repository root. No effect on any status or verdict.
    source_root: str = ""

    def module_matches(self, test_key: str, module: str) -> bool:
        """Whether a test key (``<classname>::<name>``) belongs to a policy module.

        pytest classnames are dotted module paths (``tests.test_x`` or ``tests.test_x.TestY``),
        so ``tests/test_x.py`` matches ``tests.test_x`` and its nested classes but not
        ``tests.test_x_other``. Other tools use the file path as classname and match exactly.
        """
        classname, sep, _ = test_key.partition("::")
        if not sep:
            return False
        if self.tool is Tool.PYTEST:
            dotted = module.removesuffix(".py").replace("/", ".")
            return classname == dotted or classname.startswith(dotted + ".")
        return classname == module


@dataclass(frozen=True)
class Policy:
    version: str
    workflow: str
    checks: tuple[CheckPolicy, ...]

    @property
    def required_jobs(self) -> frozenset[str]:
        return frozenset(c.job for c in self.checks if c.required)


def _expect_keys(table: dict[str, Any], allowed: frozenset[str], where: str) -> None:
    unknown = sorted(set(table) - allowed)
    if unknown:
        raise PolicyError(f"{where}: unknown keys {unknown}")


def _text(table: dict[str, Any], key: str, where: str) -> str:
    value = table.get(key)
    if not isinstance(value, str) or not value.strip():
        raise PolicyError(f"{where}: '{key}' must be a non-empty string")
    return value


def _check(raw: Any, index: int) -> CheckPolicy:
    where = f"check[{index}]"
    if not isinstance(raw, dict):
        raise PolicyError(f"{where}: must be a table")
    _expect_keys(raw, _CHECK_KEYS, where)
    missing = sorted(_CHECK_REQUIRED_KEYS - set(raw))
    if missing:
        raise PolicyError(f"{where}: missing keys {missing}")
    check_id = _text(raw, "id", where)
    where = f"check '{check_id}'"
    if not _NAME.fullmatch(check_id):
        raise PolicyError(f"{where}: unsafe id")
    try:
        tool = Tool(_text(raw, "tool", where))
    except ValueError as exc:
        raise PolicyError(f"{where}: unknown tool") from exc
    artifact = _text(raw, "artifact", where)
    file = _text(raw, "file", where)
    for key, value in (("artifact", artifact), ("file", file)):
        if not _NAME.fullmatch(value):
            raise PolicyError(f"{where}: '{key}' must be a plain name (no path separators)")
    required = raw["required"]
    if not isinstance(required, bool):
        raise PolicyError(f"{where}: 'required' must be true or false")
    modules = raw.get("required_modules", [])
    if not isinstance(modules, list) or not all(isinstance(m, str) for m in modules):
        raise PolicyError(f"{where}: 'required_modules' must be a list of strings")
    for module in modules:
        if not _MODULE.fullmatch(module) or ".." in module.split("/"):
            raise PolicyError(f"{where}: unsafe module path")
    if len(set(modules)) != len(modules):
        raise PolicyError(f"{where}: duplicate required module")
    test_step = raw.get("test_step")
    if test_step is not None and (not isinstance(test_step, str) or not test_step.strip()):
        raise PolicyError(f"{where}: 'test_step' must be a non-empty string")
    quality = raw.get("non_environment_steps", [])
    if (
        not isinstance(quality, list)
        or not all(isinstance(q, str) and q.strip() for q in quality)
        or len(set(quality)) != len(quality)
    ):
        raise PolicyError(f"{where}: 'non_environment_steps' must be a list of distinct strings")
    source_root = raw.get("source_root", "")
    if not isinstance(source_root, str) or (
        source_root
        and (
            not _MODULE.fullmatch(source_root)
            or source_root.endswith("/")
            or {"", ".", ".."} & set(source_root.split("/"))
        )
    ):
        raise PolicyError(f"{where}: 'source_root' must be a safe relative directory")
    return CheckPolicy(
        id=check_id,
        job=_text(raw, "job", where),
        tool=tool,
        artifact=artifact,
        file=file,
        required=required,
        required_modules=tuple(modules),
        test_step=test_step,
        non_environment_steps=tuple(quality),
        source_root=source_root,
    )


def parse_policy(text: str) -> Policy:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise PolicyError(f"policy is not valid TOML: {exc}") from exc
    _expect_keys(data, _TOP_KEYS, "policy file")
    header = data.get("policy")
    if not isinstance(header, dict):
        raise PolicyError("policy file: missing [policy] table")
    _expect_keys(header, _POLICY_KEYS, "[policy]")
    raw_checks = data.get("check")
    if not isinstance(raw_checks, list) or not raw_checks:
        raise PolicyError("policy file: at least one [[check]] is required")
    checks = tuple(_check(raw, i) for i, raw in enumerate(raw_checks))
    ids = [c.id for c in checks]
    if len(set(ids)) != len(ids):
        raise PolicyError("policy file: duplicate check id")
    if not any(c.required for c in checks):
        raise PolicyError("policy file: at least one required check is needed")
    return Policy(
        version=_text(header, "version", "[policy]"),
        workflow=_text(header, "workflow", "[policy]"),
        checks=checks,
    )


def load_policy(path: Path) -> Policy:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PolicyError(f"cannot read policy file: {path.name}") from exc
    return parse_policy(text)
