"""CLI entry point (`qa-agent`). Subcommands are added in later tasks."""

import argparse

from qa_agent import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qa-agent",
        description="Evidence-driven QA Agent: deterministic CI verdicts, verified LLM analysis.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return 0
