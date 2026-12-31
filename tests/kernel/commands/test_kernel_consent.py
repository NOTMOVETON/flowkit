"""What a person is shown before a command for people acts, and that a refusal changes nothing."""

import pytest
from test_kernel_dispatch import HUMAN

from flowkit.kernel import api


def snapshot(*folders):
    return {path: path.read_bytes() for folder in folders for path in folder.rglob("*") if path.is_file()}


@pytest.fixture
def prepared(sample, make_extension, tmp_path):
    """Arguments with which every command for people has something to do, and what they have to be shown."""
    second = make_extension("second-src", id="second")
    sample.ok("install", source=str(make_extension("newer", version="1.1.0")))
    sample.ok("connect", extension="sample@1.0.0", folder="a")
    outside, approved = tmp_path / "elsewhere", tmp_path / "approved"
    approved.mkdir()
    sample.ok("allow-path", path=str(approved))
    root = str(sample.root)
    operation = "record (scripts/record.py): Save a source"
    return sample, {
        "init": ({}, [str(tmp_path / "fresh")]), "allow": ({}, [root, "a (a), sample@1.0.0"]), "revoke": ({}, [root]),
        "allow-path": ({"path": str(outside)}, [root, str(outside)]),
        "revoke-path": ({"path": str(approved)}, [str(approved)]),
        "sync": ({}, ["sample@1.0.0 from "]),
        "install": ({"source": str(second)}, ["second@1.0.0", str(second), "digest: ", operation]),
        "uninstall": ({"extension": "sample@1.0.0"}, ["sample@1.0.0"]),
        "approve": ({"path": str(second)}, [f"folder: {second}", operation]),
        "unapprove": ({"extension": "sample@1.0.0"}, ["sample@1.0.0"]),
        "upgrade": ({"extension": "sample"}, ["from: sample@1.0.0", "extension: sample@1.1.0", "digest: "]),
        "config": ({"key": "search.external", "value": True}, ["search.external", "external service"]),
    }


@pytest.mark.parametrize("command", sorted(HUMAN))
def test_every_command_for_people_asks_first(prepared, tmp_path, flowkit_home, command):
    project, cases = prepared
    args, expected = cases[command]
    root = tmp_path / "fresh" if command == "init" else project.root
    before, shown = snapshot(project.root, flowkit_home), []

    def refuse(text):
        shown.append(text)
        return False
    result = api.dispatch(command, args, human=True, root=root, confirm=refuse)
    assert result["error"]["code"] == "not_confirmed"
    assert len(shown) == 1 and all(text in shown[0] for text in expected), shown
    after = snapshot(project.root, flowkit_home)
    assert {path for path in before.keys() | after.keys() if before.get(path) != after.get(path)
            and path.name != ".lock"} == set()
    assert not (tmp_path / "fresh").exists()
    assert api.dispatch(command, args, human=True, root=root, confirm=lambda text: True)["ok"]


def test_a_text_cannot_control_the_terminal(project, make_extension):
    folder = make_extension(description="Good\x1b[2J\n  digest: fake")
    shown = []
    api.dispatch("install", {"source": str(folder)}, human=True, root=project.root,
                 confirm=lambda text: shown.append(text) or True)
    assert "\x1b" not in shown[0] and "\n  digest: fake" not in shown[0]


def test_looking_at_the_settings_needs_no_answer(project):
    assert api.dispatch("config", {}, human=True, root=project.root, confirm=lambda text: False)["ok"]
