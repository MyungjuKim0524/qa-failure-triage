"""config/sanitizer.toml loading: config can only add protection, errors fail closed."""

import pytest
from guardrail_corpus import CONFIG_PATH

from qa_agent.guardrails.sanitizer import (
    Sanitizer,
    SanitizerConfigError,
    load_secret_env_names,
)


def test_repo_config_names_project_secret_env_vars():
    assert load_secret_env_names(CONFIG_PATH) == [
        "QA_GITHUB_TOKEN",
        "QA_BEMYAGENT_API_KEY",
        "QA_DATABASE_URL",
    ]


def test_env_values_are_masked_and_unset_names_ignored():
    env = {"QA_BEMYAGENT_API_KEY": "fixture-env-key-0010", "UNRELATED": "fixture-other-0011"}
    s = Sanitizer.from_config(CONFIG_PATH, environ=env)
    masked, report = s.sanitize_text("k=fixture-env-key-0010 o=fixture-other-0011")
    assert "fixture-env-key-0010" not in masked
    assert "fixture-other-0011" in masked  # not configured, and no other detector applies
    assert report.mask_counts == {"SECRET_ENV_VALUE": 1}


def test_short_configured_secret_fails_closed_without_echoing_value():
    with pytest.raises(SanitizerConfigError) as exc:
        Sanitizer.from_config(CONFIG_PATH, environ={"QA_GITHUB_TOKEN": "short7x"})
    assert "short7x" not in str(exc.value)


@pytest.mark.parametrize(
    "body",
    [
        "version = 1\n[secret_env]\nnames = ['X']\n[detectors]\nemail = false\n",
        "version = 1\n[secret_env]\nnames = ['X']\nreserved_domains = ['corp.example']\n",
        "version = 2\n",
        "version = true\n[secret_env]\nnames = ['X']\n",  # bool must not pass as 1
        "[secret_env]\nnames = ['X']\n",
        "version = 1\n[secret_env]\nnames = ['lower-case']\n",
        "version = 1\n[secret_env]\nnames = 'X'\n",
        "not toml ===",
    ],
)
def test_invalid_config_is_rejected(tmp_path, body):
    path = tmp_path / "sanitizer.toml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(SanitizerConfigError):
        Sanitizer.from_config(path, environ={})


def test_missing_config_is_rejected(tmp_path):
    with pytest.raises(SanitizerConfigError):
        Sanitizer.from_config(tmp_path / "absent.toml", environ={})
