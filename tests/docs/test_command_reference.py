"""The command reference has to match the command table of the kernel."""

from __future__ import annotations

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from flowkit.kernel import api

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "gen_command_reference.py"


def _generator():
    spec = spec_from_file_location("gen_command_reference", SCRIPT)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_reference_is_up_to_date():
    generator = _generator()
    pages = {name: generator.on_disk(name) for name in generator.generated()}
    old = [name for name, text in pages.items() if generator.render(name, text) != text]
    assert old == [], "Run scripts/gen_command_reference.py."


def test_every_page_belongs_to_a_group():
    generator = _generator()
    assert {page.name for page in generator.REFERENCE.glob("*.md")} == set(generator.generated())


def test_every_command_is_described_once_and_listed():
    pages = _generator().generated()
    index = pages.pop("index.md")
    names = [command.name for command in api.COMMANDS]
    assert [name for name in names if sum(f"## `{name}`\n" in f"\n{text}" for text in pages.values()) != 1] == []
    assert [name for name in names if f"[`{name}`](" not in index] == []


def test_the_head_of_a_page_survives():
    generator = _generator()
    head = "# Written by hand\n\nWith a text.\n\n"
    page = generator.render("notes.md", f"{head}{generator.MARK}\n\nold text\n")
    assert page.startswith(head + generator.MARK) and "old text" not in page
