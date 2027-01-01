"""Project and instance entries: their parts, order and memory."""

import os

from kernel_contexts import DEMO, STUDY, ordered


def test_project_entry_parts_in_order(lab):
    declared = lab.root.joinpath("flowkit.yaml").read_text()
    lab.write("flowkit.yaml", declared.replace("research]", "research, broken]"))
    text = lab.text()
    ordered(text, "# Working with FlowKit", "# Project", f"Root: `{lab.root}`", "The example project publishes",
            "## Project instructions", "Keep the example reproducible.", "## Instances",
            "- `code` — demo@1.0.0 — Current design work", "- `code.tools` — demo@1.0.0 — Independent experiments",
            "- `research` — study@1.0.0 — Shared evidence", "- `broken` — unknown extension — disabled: broken has no instance.yaml")
    assert "Discuss before you design" not in text and "Record decisions" not in text
    assert len(text) < 6000


def test_empty_project_and_working_extension(bare, make_method):
    assert "None yet." in bare.text()
    folder = make_method({**DEMO, "skills": {"one": {"description": "One", "instructions": {"text": "Do."}}}})
    folder.rename(bare.root / "method")
    bare.write("flowkit.yaml", "format: 2\nextensions: {demo: {path: method}}\ninstances: [a]\n")
    bare.instance("a", "description: |\n  First line\n  " + "long " * 100 + "\n")
    line = next(line for line in bare.text().splitlines() if line.startswith("- `a`"))
    assert line.startswith("- `a` — demo@1.0.0 (working folder) — First line long") and line.endswith("…")
    assert "Extension: demo@1.0.0, working folder" in bare.text("a")


def test_instance_entry_parts_in_order(lab):
    lab.write("code/map.yaml", "format: 1\nfolders:\n  decisions: {about: Accepted decisions}\nfiles: {}\n")
    text = lab.text("code")
    ordered(text, "# Working with FlowKit", "The example project publishes", "# code", "Extension: demo@1.0.0",
            f"Folder: `{lab.root}/code`", "Contains: `code.tools`.", "Current design work",
            "Discuss before you design.", "## Rules of `code`", "Record decisions in the lab documentation.",
            "## What it works on", f"- Code: `{lab.root}/src`", f"- Repository rules: `{lab.root}/src/AGENTS.md`",
            "## Repository rules", "Treat this checkout as read-only.", "## Folders",
            "- `decisions` — Accepted decisions", "## Skills", "- `code.discuss` — Choose a direction",
            "- `code.architecture`", "## Other extensions", "- `ext:study` — Answer questions with evidence")
    assert "## Instances" not in text


def test_a_nested_instance_does_not_inherit_rules(lab):
    for text in (lab.text("code.tools"), lab.text("code.tools.discuss", session="other")):
        assert "Lies inside: `code`. Their rules do not apply here." in text
        assert "Record decisions" not in text
        assert "Treat this checkout" not in text


def test_facts_that_cannot_be_used_are_explained(lab):
    lab.instance("code", "project: {docs: ../none}\n")
    ordered(lab.text("code"), "## What it works on", "- Not available: project docs names ../none, which does not exist")


def test_an_unreadable_map_does_not_close_the_instance(lab):
    lab.write("code/map.yaml", "folders: [")
    ordered(lab.text("code"), "The map cannot be read", "## Skills")


def test_repository_rules_follow_the_working_directory(lab, tmp_path):
    rules = "Treat this checkout as read-only."
    inside = lab.root / "src/deep"
    inside.mkdir()
    assert rules not in lab.text("code", cwd=str(lab.root / "src"))
    text = lab.text("code.discuss", cwd=str(inside))
    assert rules not in text and "Repository rules: `" in text
    assert rules in lab.text("code", cwd=str(lab.root))
    assert rules in lab.text("code")
    (tmp_path / "link").symlink_to(inside)
    assert rules not in lab.text("code", cwd=str(tmp_path / "link"))
    lab.fails("open", "invalid_path", address="code", cwd="src")
    lab.fails("open", "invalid_path", address="code", cwd="/a\0b")


def test_entry_parts_are_remembered_separately(lab):
    lab.text(ack=True)
    # The project entry of a skill consists of the same slots, without the list of instances.
    text = lab.text("code.discuss", ack=True)
    assert "Working with FlowKit" not in text and "The example project" not in text and "## Instances" not in text
    ordered(text, "# code", "Discuss before you design.", "# code.discuss")
    lab.instance("code", "description: Current design work\nrules: Ask first.\n")
    text = lab.text("code.discuss", ack=True)
    ordered(text, "# code.discuss", "### Rules of the instance `code`", "Ask first.")
    assert "Discuss before you design." not in text and "## Skills" not in text


def test_what_was_asked_for_is_given_again(lab):
    first = lab.text(ack=True)
    assert lab.text(ack=True) == first
    instance = lab.text("code", ack=True)
    assert "Working with FlowKit" not in instance
    assert lab.text("code") == instance
    skill = lab.text("research.check", ack=True)
    assert lab.text("research.check", ack=True) == skill[skill.index("# research.check"):]


def test_unconfirmed_and_foreign_deliveries_do_not_count(lab):
    first = lab.ok("open", address="code.discuss")
    assert lab.ok("open", address="code.discuss")["text"] == first["text"]
    assert lab.ok("ack", token=first["token"], session="other")["acknowledged"] is False
    assert lab.ok("ack", token=first["token"])["acknowledged"] is True
    assert lab.ok("ack", token=first["token"])["acknowledged"] is False
    warm = lab.ok("open", address="code.discuss")
    assert len(warm["text"]) < len(first["text"])
    assert lab.ok("ack", token=warm["token"])["acknowledged"] is True
    assert lab.ok("open", address="code.discuss", full=True)["text"] == first["text"]
    assert lab.ok("reset") == {"ok": True, "reset": True}
    assert lab.ok("open", address="code.discuss")["text"] == first["text"]


def test_an_open_never_leaves_the_selected_project(lab, tmp_path, monkeypatch):
    """A subagent whose folder belongs to another project still gets only the project of its caller."""
    other = lab.root.parent / "foreign"
    foreign = type(lab)(other)
    foreign.ok("init", description="A private foreign project")
    foreign.write("flowkit.yaml", "format: 2\ndescription: A private foreign project\ninstructions: Foreign rule\n")
    monkeypatch.chdir(other)
    for address in (None, "code", "code.discuss"):
        text = lab.text(address, cwd=str(other), session="subagent")
        assert "oreign" not in text and str(lab.root) in text
    lab.fails("open", "unknown_instance", address="foreign")
    lab.fails("open", "unknown_instance", address="research.check", **{"from": "foreign"})
    # What one project delivered says nothing about another.
    lab.text(ack=True, session="subagent")
    assert "Working with FlowKit" in foreign.text(session="subagent")
    assert os.path.exists(other / ".flowkit/store.sqlite3")


def test_core_entry_is_not_repeated_for_an_instance_of_core(bare):
    bare.ok("connect", extension="core", folder="guide")
    assert bare.text("guide").count("# Working with FlowKit") == 1


def test_a_placeholder_in_an_entry_is_a_mistake(bare, make_method):
    manifest = {**STUDY, "entry": "start", "assemblies": {"start": {"text": "Do {{task.question}}"}}, "skills": {
        "one": {"description": "One", "instructions": {"text": "Do."}}}}
    bare.fails("install", "invalid_template", source=str(make_method(manifest)))
