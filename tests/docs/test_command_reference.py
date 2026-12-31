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
    current = generator.REFERENCE.read_text(encoding="utf-8")
    assert generator.render(current) == current, "Run scripts/gen_command_reference.py."


def test_every_command_is_described():
    text = _generator().generated()
    assert [command.name for command in api.COMMANDS if f"### `{command.name}`\n" not in text] == []
