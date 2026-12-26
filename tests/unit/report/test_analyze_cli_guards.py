"""``qa-agent analyze`` guard wiring (T-112 REVISE 1, REV-024 SF-1..3 and nits N-1/2/5/6).

These tests fix the CLI wiring that the review mutations showed was not covered:

- SF-1: the default path (``environ=None`` -> ``os.environ``) masks configured secret env values
  and detector-pattern secrets before anything is sent, logged or reported.
- SF-2: one output folder holds one run in one mode; the run folder and its root are read only.
- SF-3: the AC-024 snapshot check stops the run when the verdict path changes in the LLM stage.

Synthetic values only (no real secret, address or person). No network: the LLM is
``FakeProvider`` on the production analysis path (``guarded_send`` and the Validator included).
"""

from __future__ import annotations

import dataclasses
import io
import json
import sys
from pathlib import Path

import pytest
import run_folders as rf

import qa_agent.report.cli as cli_mod
from qa_agent.cli import main
from qa_agent.domain.models import AnalysisOutcome, Category, Verdict
from qa_agent.guardrails.sanitizer import Sanitizer
from qa_agent.llm import ClusterAnalysis, FakeProvider
from qa_agent.report.cli import (
    AnalyzeError,
    UsageError,
    analyze_run,
    fake_answer,
    provider_call_count,
)

ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "config" / "policy.academy.toml"
SANITIZER = ROOT / "config" / "sanitizer.toml"

# Synthetic secrets. ENV_VALUE matches no built-in detector, so only the configured secret env
# variable (QA_GITHUB_TOKEN in config/sanitizer.toml) can mask it.
ENV_VALUE = "zq8Rw3Lp5Tn7Vx2Ky9Mb"
URL_PASSWORD = "Synth-Pass-4821"
EMAIL = "jane.synthetic@mail-synth.co.kr"
DB_URL = f"postgresql://synth_user:{URL_PASSWORD}@db.synth.invalid:5432/app"
SECRETS = (ENV_VALUE, URL_PASSWORD, EMAIL)
OTHER_SECRET_ENV = ("QA_BEMYAGENT_API_KEY", "QA_DATABASE_URL", "QA_BEMYAGENT_URL")


def cli(*args: str) -> int:
    return main(["analyze", *args, "--policy", str(POLICY), "--sanitizer-config", str(SANITIZER)])


def run(run_dir: Path, out: Path, **kw):
    kw.setdefault("policy_path", POLICY)
    kw.setdefault("sanitizer_config", SANITIZER)
    kw.setdefault("environ", {})
    return analyze_run(run_dir, out, **kw)


def _files(root: Path) -> list[tuple[Path, bytes]]:
    return sorted((p.relative_to(root), p.read_bytes()) for p in root.rglob("*") if p.is_file())


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def failing(tmp_path: Path) -> Path:
    return rf.make_backup(tmp_path / "archive", rf.failing_spec())


@pytest.fixture
def secret_env(monkeypatch) -> None:
    """A synthetic value for one configured secret variable; the others are unset, so no value
    from the machine is read."""
    for name in OTHER_SECRET_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("QA_GITHUB_TOKEN", ENV_VALUE)


class RecordingFake(FakeProvider):
    """The ``--llm fake`` provider, kept so the test can read what it received."""

    made: list[FakeProvider] = []

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        RecordingFake.made.append(self)


def _secret_spec() -> rf.RunSpec:
    """The unclassified (LLM target) vitest failure carries the secrets in its test name,
    failure message, stack and step output."""
    spec = rf.failing_spec()
    case = spec.files["vitest.xml"][1]
    case.name = f"SamplePage > sends {ENV_VALUE} to {EMAIL}"
    case.failure = f"login failed for {DB_URL} token {ENV_VALUE} mail {EMAIL}"
    spec.log_lines = [f"Error: token {ENV_VALUE} rejected for {EMAIL} at {DB_URL}"]
    return spec


# ------------------------------------------------------------------ SF-1 input masking
def test_cli_default_path_masks_secret_env_values_and_detector_secrets(
    tmp_path: Path, secret_env, monkeypatch, capsys
) -> None:
    """REV-024 SF-1: ``main(["analyze", ...])`` passes no ``environ``, so the PackBuilder and
    the TriageAnalyzer read the secret values from ``os.environ`` (mutations K03, K04, K04b)."""
    assert Sanitizer.from_secret_values(()).detect(ENV_VALUE) == []  # only the env rule masks it
    RecordingFake.made = []
    monkeypatch.setattr(cli_mod, "FakeProvider", RecordingFake)
    analyzer_kwargs: list[dict] = []
    real_analyzer = cli_mod.TriageAnalyzer

    def recording_analyzer(*args, **kwargs):
        analyzer_kwargs.append(kwargs)
        return real_analyzer(*args, **kwargs)

    monkeypatch.setattr(cli_mod, "TriageAnalyzer", recording_analyzer)
    run_dir = rf.make_backup(tmp_path / "archive", _secret_spec())
    raw = b"".join(data for _, data in _files(tmp_path / "archive"))
    assert all(s.encode() in raw for s in SECRETS)  # the run folder really holds them

    out = tmp_path / "out"
    assert cli("--run-dir", str(run_dir), "--out", str(out), "--llm", "fake") == 0
    captured = capsys.readouterr()

    (pack_log,) = _jsonl(out / "logs" / "pack-build.jsonl")
    counts = pack_log["mask_counts"]
    assert counts.get("SECRET_ENV_VALUE", 0) >= 1
    assert counts.get("URL_CREDENTIALS", 0) >= 1
    assert counts.get("EMAIL", 0) >= 1
    assert pack_log["sanitizer_fixed_point"] is True
    (audit,) = _jsonl(out / "logs" / "transmission-audit.jsonl")
    assert audit["decision"] == "ALLOWED" and audit["residual_count"] == 0
    assert audit["pack_sha256"] == pack_log["pack_sha256"]  # the PackBuilder pack was sent

    (provider,) = RecordingFake.made
    assert len(provider.payloads) == 1
    texts = {"payload": provider.payloads[0], "stdout": captured.out, "stderr": captured.err}
    for path in out.rglob("*"):
        if path.is_file():
            texts[str(path.relative_to(out))] = path.read_text(encoding="utf-8")
    assert {"report.md", "summary.json"} <= set(texts)
    assert {str(Path("logs") / n) for n in ("analysis.jsonl", "pack-build.jsonl")} <= set(texts)
    leaks = {name: [s for s in SECRETS if s in text] for name, text in texts.items()}
    assert leaks == {name: [] for name in texts}
    assert "[MASKED:SECRET_ENV_VALUE]" in provider.payloads[0]
    # REV-026 R-2 (mutation K04b): the analyzer's second line of defence (guarded_send) reads
    # os.environ too; T-110 handoff defaults.
    (kwargs,) = analyzer_kwargs
    assert "environ" in kwargs and kwargs["environ"] is None
    assert "validator" in kwargs and kwargs["validator"] is None


def test_none_mode_default_path_masks_the_pack_and_the_report(
    tmp_path: Path, secret_env, capsys
) -> None:
    run_dir = rf.make_backup(tmp_path / "archive", _secret_spec())
    out = tmp_path / "out"
    assert cli("--run-dir", str(run_dir), "--out", str(out)) == 0
    captured = capsys.readouterr()
    (pack_log,) = _jsonl(out / "logs" / "pack-build.jsonl")
    assert pack_log["mask_counts"].get("SECRET_ENV_VALUE", 0) >= 1
    texts = [captured.out, captured.err] + [
        p.read_text(encoding="utf-8") for p in out.rglob("*") if p.is_file()
    ]
    assert not [s for s in SECRETS for t in texts if s in t]


# ------------------------------------------------------------- SF-2 output folder hygiene
def test_a_used_output_folder_is_refused_and_left_as_it_was(
    failing: Path, tmp_path: Path, capsys
) -> None:
    """REV-024 SF-2 (a): the same run in another mode, or another run, may not add records to a
    folder that already holds a run's logs (the transmission audit has no run id)."""
    out = tmp_path / "out"
    run(failing, out, llm="fake", provider=FakeProvider(fake_answer))
    before = _files(out)
    assert len(_jsonl(out / "logs" / "transmission-audit.jsonl")) == 1

    with pytest.raises(UsageError, match="not empty"):
        run(failing, out)  # same run, --llm none
    other = rf.RunSpec(files=rf.failing_spec().files, run_id=rf.RUN_ID + 1)
    other_dir = rf.make_backup(tmp_path / "archive2", other)
    with pytest.raises(UsageError, match="not empty"):
        run(other_dir, out, llm="fake", provider=FakeProvider(fake_answer))
    assert cli("--run-dir", str(failing), "--out", str(out), "--llm", "fake") == 2
    err = capsys.readouterr().err
    assert "not empty" in err and str(out) in err
    assert _files(out) == before  # nothing added, nothing removed


def test_an_existing_empty_output_folder_is_used(failing: Path, tmp_path: Path) -> None:
    out = tmp_path / "empty"
    out.mkdir()
    assert run(failing, out).report_path == out / "report.md"


def test_an_output_path_that_is_a_file_is_refused(failing: Path, tmp_path: Path) -> None:
    out = tmp_path / "out.txt"
    out.write_text("x", encoding="utf-8")
    with pytest.raises(UsageError, match="not a folder"):
        run(failing, out)


@pytest.mark.parametrize(
    "where", ["run", "run/out", "root", "root/reports", "root/runs", "root/runs/9000002"]
)
def test_output_in_the_run_folder_or_its_root_is_refused(
    failing: Path, tmp_path: Path, where: str, capsys
) -> None:
    """REV-024 SF-2 (b): the run folder and its root are read only, even when they are not
    named evidence-archive and not in a Git work tree."""
    root = failing.parent.parent
    base, _, rest = where.partition("/")
    out = (failing if base == "run" else root).joinpath(*rest.split("/") if rest else ())
    before = _files(root)
    existed = out.exists()
    assert cli("--run-dir", str(failing), "--out", str(out), "--llm", "fake") == 2
    assert "root or inside it" in capsys.readouterr().err
    assert _files(root) == before
    assert out.exists() is existed  # no output folder is created


def test_output_in_the_root_is_refused_through_another_spelling(
    failing: Path, tmp_path: Path
) -> None:
    root = failing.parent.parent
    out = root / "runs" / ".." / "reports"
    with pytest.raises(UsageError, match="root or inside it"):
        run(failing, out)
    assert not (root / "reports").exists()


def _link_dir(link: Path, target: Path) -> None:
    """A directory symlink; on Windows without the symlink privilege, a junction (the same
    resolve() behaviour). Skips when neither can be made."""
    try:
        link.symlink_to(target, target_is_directory=True)
        return
    except OSError as exc:
        if sys.platform != "win32":
            pytest.skip(f"cannot create a directory symlink here ({type(exc).__name__})")
    try:
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    except (ImportError, OSError) as exc:
        pytest.skip(
            "no symlink privilege on this Windows account and no junction"
            f" ({type(exc).__name__}); the Linux CI runs this test"
        )


def test_output_in_the_real_root_is_refused_when_the_run_folder_is_reached_through_a_link(
    failing: Path, tmp_path: Path, capsys
) -> None:
    """REV-026 R-3 (mutation N06): the root is the resolved run folder's root, so a link to the
    backup does not make its real root writable."""
    real_root = failing.parent.parent
    linked_root = tmp_path / "linked-archive"
    _link_dir(linked_root, real_root)
    linked_run = linked_root / "runs" / str(rf.RUN_ID)
    assert linked_run.resolve() == failing.resolve()
    before = _files(real_root)
    for out in (real_root / "reports", real_root / "runs" / "x"):
        with pytest.raises(UsageError, match="root or inside it"):
            run(linked_run, out)
        assert cli("--run-dir", str(linked_run), "--out", str(out)) == 2
        assert "root or inside it" in capsys.readouterr().err
        assert not out.exists()
    assert _files(real_root) == before
    # The link itself is still a valid --run-dir with an output outside the backup.
    assert run(linked_run, tmp_path / "ok").report_path.is_file()


def test_output_in_a_collected_store_is_refused(failing: Path, tmp_path: Path) -> None:
    """A RawStore run (``collection.json``) is read in place; its store root is read only."""
    from qa_agent.collect.importer import import_backup
    from qa_agent.collect.raw_store import RawStore

    store_root = tmp_path / "store"
    import_backup(failing.parent.parent, RawStore(store_root), run_ids=[rf.RUN_ID])
    run_dir = store_root / "runs" / str(rf.RUN_ID)
    before = _files(store_root)
    with pytest.raises(UsageError, match="root or inside it"):
        run(run_dir, store_root / "reports")
    assert _files(store_root) == before


def test_usage_errors_create_no_output_folder(tmp_path: Path, capsys) -> None:
    """Every refusal happens before the output folder is made (a folder that is not a run)."""
    (tmp_path / "root" / "runs" / "5").mkdir(parents=True)
    out = tmp_path / "out"
    assert cli("--run-dir", str(tmp_path / "root" / "runs" / "5"), "--out", str(out)) == 2
    assert "not a run folder" in capsys.readouterr().err
    assert not out.exists()


# ----------------------------------------------------------- SF-3 AC-024 snapshot check
def _live(name: str):
    """The live object ``name`` of the running ``analyze_run`` (reached through the stack)."""
    frame = sys._getframe()
    while frame is not None:
        if frame.f_code.co_name == "analyze_run":
            return frame.f_locals[name]
        frame = frame.f_back
    raise AssertionError("analyze_run is not on the stack")


def _change_classification(payload: str):
    cluster = _live("classification").clusters[0]
    object.__setattr__(cluster, "category", Category.PRODUCT_DEFECT)
    return fake_answer(payload)


def _change_verdict(payload: str):
    object.__setattr__(_live("judged").verdict, "verdict", Verdict.PASS)
    return fake_answer(payload)


def _change_check_reason(payload: str):
    object.__setattr__(_live("judged").checks[2], "reason", "llm_says_pass")
    return fake_answer(payload)


@pytest.mark.parametrize(
    "script",
    [_change_classification, _change_verdict, _change_check_reason],
    ids=lambda f: f.__name__,
)
def test_a_verdict_path_change_during_the_llm_stage_stops_the_run(tmp_path: Path, script) -> None:
    """REV-024 SF-3 (mutation K06): the real Classification / RunVerdict / CheckResult objects
    are changed while the provider runs; the snapshot comparison must refuse to report."""
    run_dir = rf.make_backup(tmp_path / "archive", rf.failing_spec(env_failure=True))
    out = tmp_path / "out"
    with pytest.raises(AnalyzeError, match="verdict path changed"):
        run(run_dir, out, llm="fake", provider=FakeProvider(script))
    assert not (out / "report.md").exists()
    assert not (out / "summary.json").exists()


def test_the_cli_exits_1_when_the_verdict_path_changes(
    failing: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(cli_mod, "_provider", lambda mode, rv: FakeProvider(_change_verdict))
    out = tmp_path / "out"
    assert cli("--run-dir", str(failing), "--out", str(out), "--llm", "fake") == 1
    assert "verdict path changed" in capsys.readouterr().err
    assert not (out / "report.md").exists() and not (out / "summary.json").exists()


# --------------------------------------------------------------------------- nits
def test_an_unexpected_error_names_its_type_only(
    failing: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    """REV-024 N-2: no traceback (it would show source paths), no message (it may quote
    evidence); exit 1."""

    def broken(run_dir, out, **kw):
        raise RuntimeError(f"synthetic message {ENV_VALUE}")

    monkeypatch.setattr(cli_mod, "analyze_run", broken)
    assert cli("--run-dir", str(failing), "--out", str(tmp_path / "o")) == 1
    captured = capsys.readouterr()
    assert captured.err == "error: unexpected error (RuntimeError)\n"
    assert ENV_VALUE not in captured.out + captured.err


def test_a_summary_line_the_console_cannot_encode_keeps_exit_0(
    failing: Path, tmp_path: Path, monkeypatch
) -> None:
    """REV-026 R-4: the report is written; a cp949 console and a character outside it in the
    ``--out`` path must not turn that into exit 1 (the character is shown escaped)."""
    raw = io.BytesIO()
    console = io.TextIOWrapper(raw, encoding="cp949", errors="strict", newline="\n")
    monkeypatch.setattr(sys, "stdout", console)
    out = tmp_path / "out-\U0001f600"
    assert cli("--run-dir", str(failing), "--out", str(out)) == 0
    console.flush()
    line = raw.getvalue().decode("cp949")
    assert line.startswith(f"run {rf.RUN_ID}: verdict FAIL") and line.endswith("\n")
    assert "out-\\U0001f600" in line
    assert (out / "report.md").is_file() and (out / "summary.json").is_file()


def test_a_broken_stdout_after_the_report_keeps_exit_0(
    failing: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    """REV-026 R-4: a closed pipe while printing the summary line is not an analysis failure."""

    class BrokenPipe(io.StringIO):
        def write(self, text: str) -> int:
            raise BrokenPipeError(32, "synthetic broken pipe")

    monkeypatch.setattr(sys, "stdout", BrokenPipe())
    out = tmp_path / "out"
    assert cli("--run-dir", str(failing), "--out", str(out)) == 0
    assert capsys.readouterr().err == "warning: the summary line could not be printed\n"
    assert (out / "report.md").is_file() and (out / "summary.json").is_file()


def test_a_closed_stdout_after_the_report_keeps_exit_0(
    failing: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    """REV-027 N-4 (mutation X09): writing to a closed stdout raises ValueError, not OSError."""
    closed = io.StringIO()
    closed.close()
    monkeypatch.setattr(sys, "stdout", closed)
    out = tmp_path / "out"
    assert cli("--run-dir", str(failing), "--out", str(out)) == 0
    assert capsys.readouterr().err == "warning: the summary line could not be printed\n"
    assert (out / "report.md").is_file() and (out / "summary.json").is_file()


def test_no_stdout_at_all_skips_the_summary_line_with_exit_0(
    failing: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    """REV-027 N-3: without a console (``pythonw``) ``sys.stdout`` is None; the line is skipped
    quietly, as ``print(file=None)`` did before REV-026 R-4."""
    monkeypatch.setattr(sys, "stdout", None)
    out = tmp_path / "out"
    assert cli("--run-dir", str(failing), "--out", str(out)) == 0
    assert capsys.readouterr().err == ""
    assert (out / "report.md").is_file() and (out / "summary.json").is_file()


@pytest.mark.parametrize("mode", ["none", "fake"])
def test_a_normal_run_prints_one_summary_line_and_nothing_on_stderr(
    failing: Path, tmp_path: Path, mode: str, capsys
) -> None:
    """REV-027 N-4 (mutation X10): the warning is only for a stdout that fails."""
    out = tmp_path / "out"
    assert cli("--run-dir", str(failing), "--out", str(out), "--llm", mode) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.startswith(f"run {rf.RUN_ID}: verdict FAIL · ")
    assert captured.out.count("\n") == 1 and captured.out.endswith("\n")


def test_a_provider_that_breaks_the_analyzer_ends_with_exit_1(
    failing: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(cli_mod, "_provider", lambda mode, rv: FakeProvider(lambda p: "text"))
    out = tmp_path / "out"
    assert cli("--run-dir", str(failing), "--out", str(out), "--llm", "fake") == 1
    err = capsys.readouterr().err
    assert err.startswith("error: unexpected error (") and "Traceback" not in err
    assert not (out / "report.md").exists()


def test_fixed_point_is_false_for_a_pack_that_still_holds_a_secret(
    failing: Path, tmp_path: Path
) -> None:
    """REV-024 N-5 (mutation K29): the flag is not always true."""
    result = run(failing, tmp_path / "out")
    (built,) = result.packs.values()
    sanitizer = Sanitizer.from_config(SANITIZER, {})
    assert cli_mod._fixed_point(sanitizer, built.pack) is True
    first, *rest = built.pack.evidence
    raw = built.pack.model_copy(
        update={"evidence": [first.model_copy(update={"text": f"connect {DB_URL}"}), *rest]}
    )
    assert cli_mod._fixed_point(sanitizer, raw) is False


def test_call_count_skips_attempts_the_input_guardrail_blocked(
    failing: Path, tmp_path: Path
) -> None:
    """REV-024 N-1 (mutation K12): a blocked attempt made no request; retries do count."""
    result = run(failing, tmp_path / "out", llm="fake", provider=FakeProvider(fake_answer))
    (analysis,) = result.analyses.values()
    (sent,) = analysis.attempts
    blocked = dataclasses.replace(sent, outcome=AnalysisOutcome.BLOCKED_BY_GUARDRAIL)
    invalid = dataclasses.replace(sent, outcome=AnalysisOutcome.PROVIDER_INVALID)
    mixed = ClusterAnalysis(outcome=None, output=None, attempts=(blocked, invalid, sent))
    only_blocked = ClusterAnalysis(outcome=None, output=None, attempts=(blocked,))
    assert provider_call_count({"a": mixed, "b": only_blocked}) == 2
    assert provider_call_count({"a": only_blocked}) == 0
    assert provider_call_count({}) == 0
    assert provider_call_count({"a": analysis}) == result.provider_calls == 1


def _config_without_key(tmp_path: Path) -> Path:
    path = tmp_path / "sanitizer-nokey.toml"
    path.write_text(
        'version = 1\n\n[secret_env]\nnames = ["QA_GITHUB_TOKEN", "QA_DATABASE_URL"]\n',
        encoding="utf-8",
    )
    return path


def test_bemyagent_needs_the_key_in_the_sanitizer_config(
    failing: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    """REV-024 N-6 (T-109b N-3 rule): checked before the provider reads its settings, and no
    output folder is made."""
    for name in ("QA_BEMYAGENT_URL", "QA_BEMYAGENT_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    out = tmp_path / "o"
    args = ["analyze", "--run-dir", str(failing), "--out", str(out), "--llm", "bemyagent"]
    args += ["--release-version", "v-test", "--policy", str(POLICY)]
    assert main([*args, "--sanitizer-config", str(_config_without_key(tmp_path))]) == 2
    err = capsys.readouterr().err
    assert "QA_BEMYAGENT_API_KEY" in err and "[secret_env]" in err
    assert "QA_BEMYAGENT_URL" not in err  # refused before the provider settings were read
    assert not out.exists()

    broken = tmp_path / "broken.toml"
    broken.write_text("version = [\n", encoding="utf-8")
    assert main([*args, "--sanitizer-config", str(broken)]) == 2
    assert "could not be loaded" in capsys.readouterr().err
    assert not out.exists()


def test_bemyagent_mode_of_analyze_run_checks_the_config_too(failing: Path, tmp_path: Path) -> None:
    stand_in = FakeProvider(fake_answer)  # no network: the check comes before any request
    with pytest.raises(UsageError, match="QA_BEMYAGENT_API_KEY"):
        run(
            failing,
            tmp_path / "o",
            llm="bemyagent",
            provider=stand_in,
            sanitizer_config=_config_without_key(tmp_path),
        )
    assert stand_in.payloads == [] and not (tmp_path / "o").exists()
    result = run(failing, tmp_path / "ok", llm="bemyagent", provider=stand_in)
    assert result.provider_calls == 1  # the shipped config lists the key


def test_synthetic_manifest_uses_lf(failing: Path) -> None:
    """REV-024 N-13: GNU ``sha256sum -c`` reads the synthetic backup manifest."""
    assert b"\r" not in (failing.parent.parent / "MANIFEST.sha256").read_bytes()
