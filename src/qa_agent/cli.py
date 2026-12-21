"""CLI entry point (`qa-agent`).

Subcommand seam: each area may provide `qa_agent/<area>/cli.py` exposing
`register(subparsers)`. It adds its parsers and sets `set_defaults(func=handler)`,
where `handler(args) -> int`. This module never needs editing when an area is added.
"""

import argparse
import importlib

from qa_agent import __version__

AREAS = (
    "collect",
    "parsers",
    "rules",
    "evidence",
    "guardrails",
    "llm",
    "report",
    "store",
    "api",
    "web",
    "eval",
)


def _register_areas(subparsers: argparse._SubParsersAction) -> None:
    for area in AREAS:
        module_name = f"qa_agent.{area}.cli"
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name == module_name:  # area has no CLI yet; real import errors propagate
                continue
            raise
        module.register(subparsers)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qa-agent",
        description="Evidence-driven QA Agent: deterministic CI verdicts, verified LLM analysis.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    _register_areas(parser.add_subparsers(dest="command", metavar="<command>"))
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return 0
    return int(func(args))
