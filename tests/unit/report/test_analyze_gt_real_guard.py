"""``qa-agent analyze --llm bemyagent`` refuses GT-REAL runs (FU-011 ①, DEC-038 G, DEC-037).

GT-REAL is the test split: a backup run whose ``ROLE.txt`` is FAIL or RERUN. The CLI refuses it
before the be-myagent provider is made (so before the key and address are read and no request
can be made), with exit 2 and a message that names the run id and the reason only. A missing,
unreadable or unknown ROLE is refused too (fail closed). The evaluation harness (T-207b) opens
the refusal only through the ``allow_gt_real`` argument of ``analyze_run``; the CLI has no
option for it. ``--llm none`` and ``--llm fake`` do not look at the ROLE.

REVISE 1 (REV-027): ``llm="fake"`` takes a FakeProvider only (B-1), a collected run without a
ROLE stays refused (SF-1, mutation X05), and only ``allow_gt_real=True`` opens the refusal
(N-1).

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
from qa_agent.llm import BeMyAgentProvider, FakeProvider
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


def test_a_store_run_without_a_role_is_refused_like_a_collected_run(
    tmp_path: Path, stand_in, capsys
) -> None:
    """REV-027 SF-1 (mutation X05): a run collected again from GitHub has ``collection.json``
    and no ``ROLE.txt``, even when it is a GT-REAL run. A missing ROLE stays refused for that
    layout too (fail closed): the reason the gate does not trust a missing ROLE."""
    store_root = tmp_path / "store"
    import_backup(_backup(tmp_path, "FAIL").parent.parent, RawStore(store_root))
    run_dir = store_root / "runs" / str(rf.RUN_ID)
    (run_dir / "ROLE.txt").unlink()  # the shape of a collected run
    assert (run_dir / "collection.json").is_file() and not (run_dir / "ROLE.txt").exists()
    out = tmp_path / "out"
    assert _live(run_dir, out, "--sanitizer-config", str(SANITIZER)) == 2
    assert capsys.readouterr().err == MISSING
    assert stand_in.made == [] and not out.exists()
    provider = FakeProvider(fake_answer)  # the library path refuses it as well
    kw = {"policy_path": POLICY, "sanitizer_config": SANITIZER, "environ": {}}
    with pytest.raises(UsageError, match="missing or unreadable"):
        analyze_run(run_dir, out, llm="bemyagent", provider=provider, **kw)
    assert provider.payloads == [] and not out.exists()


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


@pytest.mark.parametrize("flag", ["false", "true", 1, "yes", [True]], ids=repr)
def test_only_the_bool_true_opens_the_refusal(tmp_path: Path, flag: object) -> None:
    """REV-027 N-1: a harness that passes a setting string (or any other truthy value) through
    does not open the GT-REAL refusal; only ``allow_gt_real=True`` does."""
    run_dir = _backup(tmp_path, "FAIL")
    provider = FakeProvider(fake_answer)
    kw = {"policy_path": POLICY, "sanitizer_config": SANITIZER, "environ": {}}
    with pytest.raises(UsageError, match="GT-REAL"):
        analyze_run(
            run_dir, tmp_path / "a", llm="bemyagent", provider=provider, allow_gt_real=flag, **kw
        )
    assert provider.payloads == [] and not (tmp_path / "a").exists()


SYN_URL = "https://bemyagent.synthetic.invalid/agent/v1/run"  # synthetic, never resolved
SYN_KEY = "synthkey-fu011-revise-0000-not-real"


class _NotFake:
    """A provider that is not a FakeProvider (records what it would send, no network)."""

    release_version = "v-not-fake"

    def __init__(self) -> None:
        self.payloads: list[str] = []

    def transmit(self, payload: str):
        self.payloads.append(payload)
        return fake_answer(payload)


@pytest.mark.parametrize("role", ["FAIL", "SYNTHETIC"])
@pytest.mark.parametrize("allow_gt_real", [False, True])
def test_fake_mode_takes_the_fake_provider_only(
    tmp_path: Path, role: str, allow_gt_real: bool
) -> None:
    """REV-027 B-1: ``llm="fake"`` with the be-myagent provider skipped the ROLE gate and sent
    the GT-REAL pack while the summary said ``llm: fake``. The mode now has to match the
    provider: it is refused before the output folder is checked or made, for every ROLE and
    whatever the harness flag says. Synthetic address and key; ``transmit`` is a recorder, so
    nothing is attempted (the httpx client is only created and closed)."""
    run_dir = _backup(tmp_path, role)
    real = BeMyAgentProvider(url=SYN_URL, api_key=SYN_KEY, release_version="v-test")
    sent: list[str] = []

    def record(payload: str):
        sent.append(payload)
        return fake_answer(payload)

    real.transmit = record  # type: ignore[method-assign]
    other = _NotFake()
    kw = {"policy_path": POLICY, "sanitizer_config": SANITIZER, "environ": {}}
    try:
        for provider in (real, other):
            out = tmp_path / f"out-{type(provider).__name__}"
            with pytest.raises(UsageError, match="--llm fake uses the fake provider only"):
                analyze_run(
                    run_dir, out, llm="fake", provider=provider, allow_gt_real=allow_gt_real, **kw
                )
            assert not out.exists()
    finally:
        real.close()
    assert sent == [] and other.payloads == []


def test_fake_mode_still_takes_a_fake_provider_subclass(tmp_path: Path) -> None:
    """The B-1 check accepts FakeProvider and its subclasses (the tests' recording fakes)."""

    class Recording(FakeProvider):
        pass

    run_dir = _backup(tmp_path, "FAIL")
    provider = Recording(fake_answer)
    kw = {"policy_path": POLICY, "sanitizer_config": SANITIZER, "environ": {}}
    result = analyze_run(run_dir, tmp_path / "out", llm="fake", provider=provider, **kw)
    assert result.provider_calls == len(provider.payloads) == 1
    assert result.summary["llm"] == "fake"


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
