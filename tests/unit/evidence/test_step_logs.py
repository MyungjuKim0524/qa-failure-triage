"""Per-step output lines from a combined CI log (T-105) and from per-step files (FU-012)."""

from qa_agent.evidence.step_logs import (
    MAX_LINE_CHARS,
    MAX_LINES_PER_STEP,
    UNKNOWN_STEP,
    parse_combined_log,
    parse_step_logs,
)

TS = "2026-12-17T10:06:54.1234567Z"


def line(job: str, step: str, text: str) -> str:
    return f"{job}\t{step}\t{TS} {text}"


def test_lines_are_grouped_by_job_and_step_without_timestamps() -> None:
    log = "\n".join(
        [
            line("E2E", "Seed", "seeding 3 rows"),
            line("E2E", "Seed", "done"),
            line("Backend", "Tests", "1 failed"),
        ]
    )
    parsed = parse_combined_log(log)
    assert parsed[("E2E", "Seed")] == ("seeding 3 rows", "done")
    assert parsed[("Backend", "Tests")] == ("1 failed",)


def test_the_echoed_command_block_is_dropped_but_the_output_after_it_is_kept() -> None:
    log = "\n".join(
        [
            line("E2E", "Run", "##[group]Run ./wait.sh"),
            line("E2E", "Run", '\x1b[36;1m  echo "::error::server did not become ready"\x1b[0m'),
            line("E2E", "Run", "shell: /usr/bin/bash -e {0}"),
            line("E2E", "Run", "env:"),
            line("E2E", "Run", "##[endgroup]"),
            line("E2E", "Run", "##[error]Process completed with exit code 1."),
        ]
    )
    assert parse_combined_log(log)[("E2E", "Run")] == (
        "##[error]Process completed with exit code 1.",
    )


def test_a_group_that_is_not_a_command_echo_is_kept() -> None:
    log = "\n".join(
        [
            line("E2E", "Run", "##[group]Installing"),
            line("E2E", "Run", "installed"),
            line("E2E", "Run", "##[endgroup]"),
        ]
    )
    assert "installed" in parse_combined_log(log)[("E2E", "Run")]


def test_echo_blocks_of_different_steps_do_not_leak_into_each_other() -> None:
    log = "\n".join(
        [
            line("A", "s1", "##[group]Run x"),
            line("B", "s2", "output of b"),  # interleaved line of another job
            line("A", "s1", "echo hidden"),
            line("A", "s1", "##[endgroup]"),
            line("A", "s1", "visible"),
        ]
    )
    parsed = parse_combined_log(log)
    assert parsed[("B", "s2")] == ("output of b",)
    assert parsed[("A", "s1")] == ("visible",)


def test_unattributed_lines_are_skipped() -> None:
    log = "\n".join([line("E2E", UNKNOWN_STEP, "did not become ready"), "no tabs here", ""])
    assert parse_combined_log(log) == {}


def test_a_leading_bom_and_ansi_codes_are_removed() -> None:
    log = f"E2E\tRun\t\ufeff{TS} \x1b[31mred text\x1b[0m"
    assert parse_combined_log(log)[("E2E", "Run")] == ("red text",)


def test_output_is_bounded() -> None:
    long_line = line("J", "S", "x" * (MAX_LINE_CHARS * 3))
    many = "\n".join(line("J", "S", f"l{i}") for i in range(MAX_LINES_PER_STEP + 50))
    parsed = parse_combined_log(long_line + "\n" + many)
    lines = parsed[("J", "S")]
    assert len(lines) == MAX_LINES_PER_STEP
    assert len(lines[0]) == MAX_LINE_CHARS


def test_korean_text_survives() -> None:
    log = line("E2E", "Run", "분석 화면에서 이동할 수 있다")
    assert parse_combined_log(log)[("E2E", "Run")] == ("분석 화면에서 이동할 수 있다",)


# ---------------------------------------------------------------- FU-012: one file per step
def step_file(*texts: str) -> str:
    """A collected step file (GitHub log zip member): ``<timestamp> <text>``, BOM first."""
    return "\ufeff" + "\n".join(f"{TS} {t}" for t in texts) + "\n"


def test_step_files_give_the_lines_the_combined_log_gives() -> None:
    steps = {
        ("E2E", "Run"): [
            "##[group]Run ./wait.sh",
            '\x1b[36;1m  echo "::error::server did not become ready"\x1b[0m',
            "##[endgroup]",
            "\x1b[31mserver did not become ready\x1b[0m",
            "##[error]Process completed with exit code 1.",
        ],
        ("E2E", "Seed"): ["##[group]Installing", "installed", "##[endgroup]", "분석 화면"],
        ("Backend", "Tests"): ["x" * (MAX_LINE_CHARS + 5)]
        + [f"l{i}" for i in range(MAX_LINES_PER_STEP + 3)],
    }
    combined = "\n".join(line(job, step, t) for (job, step), texts in steps.items() for t in texts)
    combined = combined.replace(f"\t{TS}", f"\t\ufeff{TS}", 1)  # the BOM of the first file
    per_step = parse_step_logs({key: step_file(*texts) for key, texts in steps.items()})
    assert per_step == parse_combined_log(combined)
    assert per_step[("E2E", "Run")] == (
        "server did not become ready",
        "##[error]Process completed with exit code 1.",
    )


def test_the_echoed_command_block_of_a_step_file_is_not_read() -> None:
    text = step_file(
        "##[group]Run ./wait.sh",
        'echo "::error::server did not become ready"',
        "shell: /usr/bin/bash -e {0}",
        "##[endgroup]",
        "##[error]Process completed with exit code 1.",
    )
    lines = parse_step_logs({("E2E", "Run"): text})[("E2E", "Run")]
    assert lines == ("##[error]Process completed with exit code 1.",)
    assert not any("did not become ready" in x for x in lines)


def test_an_echo_block_left_open_in_one_step_file_does_not_hide_the_next_one() -> None:
    parsed = parse_step_logs(
        {("J", "a"): step_file("##[group]Run x", "hidden"), ("J", "b"): step_file("shown")}
    )
    assert ("J", "a") not in parsed
    assert parsed[("J", "b")] == ("shown",)


def test_step_file_output_is_bounded() -> None:
    text = step_file("y" * (MAX_LINE_CHARS * 3), *(f"l{i}" for i in range(MAX_LINES_PER_STEP * 2)))
    lines = parse_step_logs({("J", "S"): text})[("J", "S")]
    assert len(lines) == MAX_LINES_PER_STEP
    assert max(len(x) for x in lines) == MAX_LINE_CHARS


def test_step_file_keys_without_a_known_step_are_skipped() -> None:
    texts = {("", "S"): step_file("a"), ("J", ""): step_file("b"), ("J", UNKNOWN_STEP): "c"}
    assert parse_step_logs(texts) == {}
    assert parse_step_logs({("J", "S"): ""}) == {}
