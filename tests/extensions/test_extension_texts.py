"""The form of the extensions, and texts that name only what exists."""

from __future__ import annotations

from pathlib import Path
import re

import pytest

from extension_support import FOLDERS
from flowkit.kernel import api

ENTRY_LIMIT = 1500
MANUAL_LIMIT = 9000
COMMANDS = {command.name: command for command in api.COMMANDS}
SPAN = re.compile(r"`+([^`]+)`+")


def texts() -> list[Path]:
    """All texts of the extensions that an agent reads. The folder of authoring holds the template too."""
    folders = [folder for name, folder in FOLDERS.items() if name != "template"]
    return sorted(path for folder in folders for path in folder.rglob("*") if path.suffix in (".md", ".yaml"))


def named(path: Path) -> list[tuple[str, list[str]]]:
    """The commands named in a text, each with the options written after it."""
    content = path.read_text(encoding="utf-8")
    found = [span[1] for span in SPAN.finditer(content)] + [line for line in content.splitlines()
                                                             if line.startswith("flowkit ")]
    result = []
    for text in found:
        for part in re.split(r"\bflowkit (?=[a-z])", text)[1:]:
            result.append((part.split()[0], re.findall(r"(?<!\S)--([a-z][a-z-]*)", part)))
    return result


@pytest.mark.parametrize("name", FOLDERS)
def test_every_extension_is_well_formed(place, name):
    result = place.ok("validate", human=False, folder=str(FOLDERS[name]))
    assert result["valid"] and result["description"]


@pytest.mark.parametrize("path", texts(), ids=lambda path: f"{path.parent.parent.name}-{path.parent.name}-{path.name}")
def test_texts_name_only_commands_and_options_that_exist(path):
    for command, options in named(path):
        if command == "help":
            continue
        assert command in COMMANDS, f"{path}: flowkit {command}"
        known = {name.replace("_", "-") for name in COMMANDS[command].arguments["properties"]} | {"session", "root"}
        assert set(options) <= known, f"{path}: flowkit {command} {options}"


def test_the_check_of_commands_finds_them():
    commands = {command for path in texts() for command, _ in named(path)}
    assert {"open", "register", "link", "set", "assignments.create", "call", "validate", "connect"} <= commands


@pytest.mark.parametrize("path", texts(), ids=lambda path: f"{path.parent.parent.name}-{path.parent.name}-{path.name}")
def test_texts_know_nothing_about_agent_environments(path):
    assert not re.search(r"codex|claude|anthropic|openai|gpt|mcp", path.read_text(encoding="utf-8"), re.IGNORECASE)


def test_texts_every_session_reads_stay_short():
    core = FOLDERS["core"] / "instructions"
    assert len((core / "flowkit.md").read_text(encoding="utf-8")) <= ENTRY_LIMIT
    assert len((core / "behaviour.md").read_text(encoding="utf-8")) <= ENTRY_LIMIT
    assert len((core / "use-flowkit.md").read_text(encoding="utf-8")) <= MANUAL_LIMIT
    assert len((FOLDERS["authoring"] / "instructions/overview.md").read_text(encoding="utf-8")) <= ENTRY_LIMIT
    assert len((FOLDERS["reading-list"] / "instructions/order.md").read_text(encoding="utf-8")) <= ENTRY_LIMIT
