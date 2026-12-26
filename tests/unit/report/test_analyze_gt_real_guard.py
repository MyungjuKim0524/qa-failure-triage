"""``qa-agent analyze --llm bemyagent`` refuses GT-REAL runs (FU-011 ①, DEC-038 G, DEC-037).

GT-REAL is the test split: a backup run whose ``ROLE.txt`` is FAIL or RERUN. The CLI refuses it
before the be-myagent provider is made (so before the key and address are read and no request
can be made), with exit 2 and a message that names the run id and the reason only. A missing,
unreadable or unknown ROLE is refused too (fail closed). The evaluation harness (T-207b) opens
the refusal only through the ``allow_gt_real`` argument of ``analyze_run``; the CLI has no
option for it. ``--llm none`` and ``--llm fake`` do not look at the ROLE.

Synthetic run folders only (the real archive part is skipped where the archive is absent). No
network: the be-myagent provider is replaced by a recording stand-in.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest
import run_folders as rf

import qa_agent.report.cli as cli_mod
from qa_agent.cli import main
from qa_agent.collect.importer import import_backup
from qa_agent.collect.raw_store import MANIFEST_NAME, RawStore
from qa_agent.llm import FakeProvider
from qa_agent.report.cli import UsageError, analyze_run, fake_answer

ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "config" / "policy.academy.toml"
SANITIZER = ROOT / "config" / "sanitizer.toml"
ARCHIVE = Path(os.environ.get("QA_EVIDENCE_ARCHIVE", r"D:\QA_agent\evidence-archive"))
LIVE_ENV = ("QA_BEMYAGENT_URL", "QA_BEMYAGENT_API_KEY")


class StandIn:
    """Replaces ``BeMyAgentProvider``: records whether a provider was made (no network)."""

    made: list[FakeProvider] = []

    @classmethod
    def from_env(cls, *, release_version: str, **_: object) -> FakeProvider:
        provider = FakeProvider(fake_answer, release_version=release_version)
        cls.made.append(provider)
        return provider


@pytest.fixture
def stand_in(monkeypatch) -> type[StandIn]:
    for name in LIVE_ENV:
        monkeypatch.delenv(name, raising=False)
    StandIn.made = []
    monkeypatch.setattr(cli_mod, "BeMyAgentProvider", StandIn)
    return StandIn


def _backup(tmp_path: Path, role: str | None, name: str = "archive") -> Path:
    spec = rf.failing_spec()
    spec.role = role
    return rf.make_backup(tmp_path / name, spec)


def _live(run_dir: Path, out: Path, *extra: str) -> int:
    return main(
        [
            "analyze",
            "--run-dir",
            str(run_dir),
            "--out",
            str(out),
            "--llm",
            "bemyagent",
            "--release-version",
            "v-test",
            "--policy",
            str(POLICY),
            *extra,
        ]
    )


def _no_key_config(tmp_path: Path) -> Path:
    path = tmp_path / "sanitizer-nokey.toml"
    path.write_text('version = 1\n\n[secret_env]\nnames = ["QA_GITHUB_TOKEN"]\n', encoding="utf-8")
    return path


# ------------------------------------------------------------------- refused (CLI)
@pytest.mark.parametrize("role", ["FAIL", "RERUN"])
def test_a_gt_real_role_is_refused_before_the_provider_is_made(
    tmp_path: Path, stand_in, role: str, capsys
) -> None:
    run_dir = _backup(tmp_path, role)
    out = tmp_path / "out"
    # A config without the key: the ROLE refusal comes first, before the key masking check.
    assert _live(run_dir, out, "--sanitizer-config", str(_no_key_config(tmp_path))) == 2
    captured = capsys.readouterr()
    assert stand_in.made == []  # no provider, so no key or address read and no request
    assert not out.exists()  # no output folder
    assert captured.out == ""
    err = captured.err
    assert err.startswith(f"error: run {rf.RUN_ID}: ") and err.count("\n") == 1
    assert "GT-REAL" in err and role in err
    assert str(tmp_path) not in err and "QA_BEMYAGENT" not in err  # no path, no variable


MISSING = (
    f"error: run {rf.RUN_ID}: refusing --llm bemyagent: ROLE.txt is missing or unreadable"
    " (fail closed, DEC-038 G)\n"
)
UNKNOWN = (
    f"error: run {rf.RUN_ID}: refusing --llm bemyagent: ROLE.txt holds no known role"
    " (fail closed, DEC-038 G)\n"
)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (None, MISSING),
        ("fail", UNKNOWN),
        ("PROBE_X", UNKNOWN),
        ("", UNKNOWN),
        ("FAIL RERUN", UNKNOWN),
        ("SYNTHETIC" * 10, UNKNOWN),
        ("\ufeffFAIL", UNKNOWN),
        ("PRÖBE", UNKNOWN),
        ("PROBE" + " " * 80, UNKNOWN),  # only the first bytes are read: refused, not guessed
    ],
    ids=[
        "missing",
        "lower-case",
        "unknown",
        "empty",
        "two-words",
        "too-long",
        "bom",
        "non-ascii",
        "padded-past-the-bound",
    ],
)
def test_a_missing_or_unknown_role_is_refused_fail_closed(
    tmp_path: Path, stand_in, content: str | None, message: str, capsys
) -> None:
    """The file content is never shown: the message is one of two fixed texts."""
    run_dir = _backup(tmp_path, content)
    out = tmp_path / "out"
    assert _live(run_dir, out, "--sanitizer-config", str(SANITIZER)) == 2
    assert capsys.readouterr().err == message
    assert stand_in.made == [] and not out.exists()


def test_an_unreadable_role_file_is_refused(tmp_path: Path, stand_in, capsys) -> None:
    run_dir = _backup(tmp_path, None)
    (run_dir / "ROLE.txt").mkdir()  # not a readable file
    assert _live(run_dir, tmp_path / "out", "--sanitizer-config", str(SANITIZER)) == 2
    assert capsys.readouterr().err == MISSING
    assert stand_in.made == [] and not (tmp_path / "out").exists()


def test_a_gt_real_run_imported_into_a_store_is_refused_too(
    tmp_path: Path, stand_in, capsys
) -> None:
    """A RawStore copy of the backup (``collection.json`` layout) keeps ``ROLE.txt``."""
    store_root = tmp_path / "store"
    import_backup(_backup(tmp_path, "FAIL").parent.parent, RawStore(store_root))
    run_dir = store_root / "runs" / str(rf.RUN_ID)
    assert _live(run_dir, tmp_path / "out", "--sanitizer-config", str(SANITIZER)) == 2
    assert "GT-REAL" in capsys.readouterr().err
    assert stand_in.made == []


def test_the_cli_has_no_option_that_opens_the_refusal(capsys) -> None:
    """The harness flag is a function argument only (not typed by hand on the command line)."""
    with pytest.raises(SystemExit):
        main(["analyze", "--help"])
    usage = capsys.readouterr().out.lower()
    assert "--run-dir" in usage
    assert not [w for w in ("allow", "gt-real", "gt_real", "split") if w in usage]


# ------------------------------------------------------------------ allowed (CLI)
@pytest.mark.parametrize("role", ["SYNTHETIC", "PROBE", "BASE_BEFORE", "BASE_AFTER", "BASE_LATEST"])
def test_a_synthetic_probe_or_base_role_is_sent(
    tmp_path: Path, stand_in, role: str, capsys
) -> None:
    run_dir = _backup(tmp_path, role)
    assert _live(run_dir, tmp_path / "out", "--sanitizer-config", str(SANITIZER)) == 0
    assert "provider calls 1" in capsys.readouterr().out
    (provider,) = stand_in.made
    assert len(provider.payloads) == 1


def test_a_role_with_a_crlf_ending_is_read(tmp_path: Path, stand_in) -> None:
    run_dir = _backup(tmp_path, None)
    data = b"PROBE\r\n"
    (run_dir / "ROLE.txt").write_bytes(data)
    root = run_dir.parent.parent  # keep the synthetic manifest valid for the added file
    lines = (root / MANIFEST_NAME).read_text(encoding="utf-8").splitlines()
    lines.append(f"{hashlib.sha256(data).hexdigest()} *runs/{rf.RUN_ID}/ROLE.txt")
    (root / MANIFEST_NAME).write_bytes(("\n".join(sorted(lines)) + "\n").encode())
    assert _live(run_dir, tmp_path / "out", "--sanitizer-config", str(SANITIZER)) == 0


@pytest.mark.parametrize("mode", ["none", "fake"])
@pytest.mark.parametrize("role", ["FAIL", "RERUN", None, "unknown"])
def test_none_and_fake_modes_do_not_look_at_the_role(
    tmp_path: Path, mode: str, role: str | None
) -> None:
    run_dir = _backup(tmp_path, role)
    out = tmp_path / "out"
    args = ["analyze", "--run-dir", str(run_dir), "--out", str(out), "--llm", mode]
    assert main([*args, "--policy", str(POLICY), "--sanitizer-config", str(SANITIZER)]) == 0
    assert (out / "report.md").is_file()


# ------------------------------------------------------------- analyze_run (library)
def test_analyze_run_refuses_gt_real_unless_the_harness_flag_is_set(tmp_path: Path) -> None:
    run_dir = _backup(tmp_path, "FAIL")
    provider = FakeProvider(fake_answer)
    kw = {"policy_path": POLICY, "sanitizer_config": SANITIZER, "environ": {}}
    with pytest.raises(UsageError, match="GT-REAL"):
        analyze_run(run_dir, tmp_path / "a", llm="bemyagent", provider=provider, **kw)
    assert provider.payloads == [] and not (tmp_path / "a").exists()
    # T-207b evaluation harness: explicit function argument.
    result = analyze_run(
        run_dir, tmp_path / "b", llm="bemyagent", provider=provider, allow_gt_real=True, **kw
    )
    assert result.provider_calls == 1 and len(provider.payloads) == 1


def test_the_harness_flag_does_not_change_none_or_fake(tmp_path: Path) -> None:
    run_dir = _backup(tmp_path, "FAIL")
    kw = {"policy_path": POLICY, "sanitizer_config": SANITIZER, "environ": {}}
    a = analyze_run(run_dir, tmp_path / "a", **kw)
    b = analyze_run(run_dir, tmp_path / "b", allow_gt_real=True, **kw)
    report = "report.md"
    assert (tmp_path / "a" / report).read_bytes() == (tmp_path / "b" / report).read_bytes()
    assert a.provider_calls == b.provider_calls == 0


# --------------------------------------------------------------- real archive (local)
archive = pytest.mark.skipif(
    not (ARCHIVE / MANIFEST_NAME).is_file(),
    reason="evidence-archive/ is not present on this machine (it is outside Git)",
)
GT_REAL_RUNS = [50028571454, 50083115790, 50087821169, 50130672035, 50690726798, 50027729111]


@archive
@pytest.mark.parametrize("run", GT_REAL_RUNS)
def test_every_real_gt_real_run_is_refused(tmp_path: Path, stand_in, run: int, capsys) -> None:
    out = tmp_path / "out"
    assert _live(ARCHIVE / "runs" / str(run), out, "--sanitizer-config", str(SANITIZER)) == 2
    err = capsys.readouterr().err
    assert err.startswith(f"error: run {run}: ") and "GT-REAL" in err
    assert stand_in.made == [] and not out.exists()


@archive
def test_the_real_probe_run_is_allowed(tmp_path: Path, stand_in, capsys) -> None:
    out = tmp_path / "out"
    assert _live(ARCHIVE / "runs" / "46344944384", out, "--sanitizer-config", str(SANITIZER)) == 0
    assert "provider calls 0" in capsys.readouterr().out  # PROBE has no cluster
    (provider,) = stand_in.made
    assert provider.payloads == []
