"""docs/cli.md lists every command the parser has, and names every option of each one."""

from __future__ import annotations

import argparse
from pathlib import Path

from kg_poc.cli import _parser

CLI_DOC = (Path(__file__).resolve().parents[2] / "docs" / "cli.md").read_text(encoding="utf-8")


def _leaves(
    parser: argparse.ArgumentParser, path: tuple[str, ...] = ()
) -> list[tuple[tuple[str, ...], argparse.ArgumentParser]]:
    subs = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    if not subs:
        return [(path, parser)]
    found = []
    for name, child in subs[0].choices.items():
        found.extend(_leaves(child, (*path, name)))
    return found


def test_every_command_the_parser_has_is_in_the_cli_reference() -> None:
    missing = [
        " ".join(path)
        for path, _ in _leaves(_parser())
        if f"`./run.sh {' '.join(path)}`" not in CLI_DOC and f"`uv run kgpoc {' '.join(path)}`" not in CLI_DOC
    ]
    assert not missing, f"add to docs/cli.md (run the generator): {missing}"


def test_every_option_of_every_command_is_named_in_the_cli_reference() -> None:
    missing = []
    for path, parser in _leaves(_parser()):
        for action in parser._actions:
            if isinstance(action, argparse._HelpAction):
                continue
            for flag in action.option_strings:
                if flag not in CLI_DOC:
                    missing.append(f"{' '.join(path)} {flag}")
    assert not missing, missing
