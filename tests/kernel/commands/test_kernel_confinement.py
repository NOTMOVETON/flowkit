"""An agent cannot choose a destination outside the project, whatever paths it gives a command."""

import pytest

from flowkit.kernel import api

AGENT = [command for command in api.COMMANDS if command.audience == "agent"]
# Values with which the other arguments of a command let it go as far as possible.
USUAL = {"instance": "a", "address": "a", "folder": "b", "extension": "sample", "target": "works.x", "note": "n",
         "path": "n.md", "paths": ["n.md"], "ref": "n", "from": "a", "relation": "about", "targets": ["n"],
         "changes": ["title=X"], "place": "before", "other": "works.y", "operation": "record", "request_id": "r",
         "inputs": {"name": "x"}, "id": "x", "name": "depth", "query": "text", "old": "a", "new": "c", "token": "t",
         "work": "x", "timeout": 0, "outputs": {}, "problem": {"code": "x", "message": "x"}, "pointer": "/x"}


def is_text(schema):
    return "enum" not in schema and (schema.get("type") in (None, "string") or (
        schema.get("type") == "array" and is_text(schema.get("items", {}))))


CASES = [(command, name) for command in AGENT for name, schema in command.arguments["properties"].items()
         if is_text(schema)]


def everything(folder, inside):
    return {path: path.read_bytes() if path.is_file() else None for path in folder.rglob("*")
            if not path.is_relative_to(inside) and not path.is_symlink()}


@pytest.fixture
def surrounded(sample, tmp_path, flowkit_home):
    """A project with a link that leads out of it to files worth changing."""
    sample.ok("connect", extension="sample", folder="a")
    sample.ok("config", key="search.external", value=False)
    sample.write("a/n.md", "Text\n")
    sample.ok("register", instance="a", paths=["n.md"])
    for name in ("x", "y"):
        sample.ok("set", instance="a", target=f"works.{name}", changes=[f"title={name}"])
    outside = tmp_path / "outside"
    outside.mkdir()
    for name in ("n.md", "map.yaml", "works.yaml"):
        (outside / name).write_text("format: 1\n")
    (sample.root / "a/out").symlink_to(outside)
    return sample, [str(outside), str(outside / "n.md"), str(outside / "map.yaml"), "../../outside/n.md",
                    "../outside", "out/n.md", "a/out/new", "out", str(flowkit_home / "config/config.yaml")]


@pytest.mark.parametrize(("command", "argument"), CASES, ids=lambda item: getattr(item, "name", item))
def test_agents_cannot_choose_paths_outside_the_project(surrounded, tmp_path, command, argument, user):
    project, hostile = surrounded
    properties = command.arguments["properties"]
    args = {name: USUAL[name] for name in {*command.arguments["required"], argument} if name in USUAL}
    # Two commands have fixed destinations of their own under the user's FlowKit folders. A path
    # passed as content must not change anything else, even in those folders.
    permitted = set()
    if command.name == "feedback.add":
        args.update(words="Quote", expected="Before", actual="After", target="sample")
        folder = user.data / "feedback"
        permitted = {folder, folder / ".lock", folder / "sample"}
        permitted.update(folder / "sample" / f"{n}.json" for n in range(1, 2 * len(hostile) + 1))
    if command.name == "extension-rules":
        folder = user.config / "rules"
        permitted = {folder, folder / "sample.yaml", folder / "sample.yaml.lock"}
    before = everything(tmp_path, project.root)
    for value in hostile:
        given = [value] if properties[argument].get("type") == "array" else value
        for extra in ({}, {"force": True} if "force" in properties else {}):
            project.call(command.name, human=False, **{**args, argument: given, **extra})
    after = everything(tmp_path, project.root)
    assert {path: data for path, data in after.items() if path not in permitted} == before


def test_commands_for_tools_are_not_for_agents(sample):
    assert {command.name for command in api.COMMANDS if command.audience == "tool"} == {"merge-file", "note-status"}
