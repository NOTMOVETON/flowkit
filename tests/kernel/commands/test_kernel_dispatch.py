import ast
import json
from pathlib import Path

import pytest

from flowkit.kernel import api
from flowkit.kernel.errors import CODES

HUMAN = {"init", "allow", "revoke", "allow-path", "revoke-path", "setup-git", "sync", "install", "uninstall",
         "approve", "unapprove", "upgrade", "config"}
AGENT = {"status", "extensions", "validate", "connect", "disconnect", "settings"}


def test_the_table_lists_the_commands_with_their_audience():
    table = {command.name: command.audience for command in api.COMMANDS}
    assert {name for name, audience in table.items() if audience == "human"} == HUMAN
    assert {name for name, audience in table.items() if audience == "agent"} == AGENT


@pytest.mark.parametrize("command", api.COMMANDS, ids=lambda command: command.name)
def test_declarations_are_complete(command):
    assert command.description.endswith(".")
    assert set(command.positional) <= set(command.arguments["properties"])
    json.dumps(command.arguments)


@pytest.mark.parametrize("name", sorted(HUMAN))
def test_human_commands_refuse_an_agent(project, name):
    project.fails(name, "human_required", human=False)


def test_unknown_command_and_arguments(project):
    project.fails("fly", "unknown_command")
    project.fails("connect", "schema_validation", extension="sample")
    project.fails("status", "schema_validation", extra=1)


def test_project_is_required_and_discovered(project, tmp_path, monkeypatch):
    assert api.dispatch("status", {}, root=tmp_path / "elsewhere")["error"]["code"] == "project_not_found"
    assert api.dispatch("status", {})["error"]["code"] == "project_not_found"
    assert api.dispatch("status", {}, root=tmp_path / "none")["error"]["code"] == "invalid_path"
    (project.root / "deep/er").mkdir(parents=True)
    monkeypatch.chdir(project.root / "deep/er")
    assert api.dispatch("status", {})["root"] == str(project.root)


def test_declared_commands_of_later_phases(project):
    project.fails("setup-git", "not_implemented")
    project.fails("upgrade", "not_implemented", extension="sample")


def test_every_raised_code_is_listed():
    raised = set()
    for path in Path(api.__file__).parent.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "KernelError":
                if isinstance(node.args[0], ast.Constant):
                    raised.add(node.args[0].value)
            if isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "fail":
                raised.add(node.args[0].value)
    assert raised == set(CODES)
