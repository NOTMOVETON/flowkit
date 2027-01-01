"""The command ``upgrade``: migrations, the switch, and what a person should compare afterwards."""

import shlex
import subprocess

import pytest
from kernel_operations import FILES, MANIFEST

from flowkit.kernel import api
from flowkit.kernel.io import content

MIGRATE = """\
import json, sys
request = json.load(sys.stdin)
state, versions = request["state"], request["inputs"]
if any(record["text"] == "bad" for record in state["notes"].values()):
    sys.exit(1)
cards = {name: {"front": record["text"]} for name, record in state["notes"].items()}
print(json.dumps({"result": {"moved": len(cards), "folder": request["system"]["folder"], **versions},
                  "state": {"cards": cards}}))
"""
NEXT_FILES = {
    **FILES, "scripts/migrate.py": MIGRATE, "instructions/method.md": "Another method\n",
    "contracts/versions.yaml": "required: [from, to]\nproperties: {from: Old, to: New}\n",
    "contracts/moved.yaml": "properties: {moved: {type: integer}, folder: Where, from: Old, to: New}\n",
    "contracts/card.yaml": "required: [front]\nproperties: {front: The question}\n",
}
STATE = {"works": "core.works", "progress": MANIFEST["state"]["progress"],
         "cards": {"kind": "records", "fields": "contracts/card.yaml"}}
SKILLS = {"do": {"description": "Do", "instructions": ["order", "method", "part", "core.flowkit"]}}
ASSEMBLIES = {"order": "instructions/order.md", "method": "instructions/method.md", "part": ["inner"],
              "inner": {"text": "Inner"}}


def next_version(**changes) -> dict:
    migrate = {"description": "Move", "inputs": "contracts/versions.yaml", "outputs": "contracts/moved.yaml",
               "handler": "scripts/migrate.py"}
    return {"version": "1.1.0", "files": NEXT_FILES, "state": STATE, "skills": SKILLS, "assemblies": ASSEMBLIES,
            "operations": {**MANIFEST["operations"], "migrate": migrate}, "migrate": "migrate", **changes}


@pytest.fixture
def old(project, make_extension):
    """Two instances of version 1.0.0, one with replaced assemblies."""
    changes = {**MANIFEST, "skills": SKILLS, "assemblies": ASSEMBLIES, "files": FILES}
    project.ok("install", source=str(make_extension(**changes)))
    for folder in ("first", "second"):
        project.ok("connect", extension="sample", folder=folder)
        project.ok("set", instance=folder, target="notes.n", changes=[f"text=Question {folder}"])
    project.write("first/instance.yaml", "format: 1\nextension: sample\nskills:\n  do:\n    replace:\n"
                  "      method: {text: Mine}\n      order: {text: Mine}\n      part: {text: Mine}\n")
    text = project.read("flowkit.yaml")
    project.write("flowkit.yaml", "# Written by a person\n" + text)
    return project


def snapshot(workspace) -> dict[str, str]:
    return {str(path.relative_to(workspace.root)): path.read_text() for path in sorted(workspace.root.rglob("*"))
            if path.is_file() and ".flowkit" not in path.parts}


def test_all_instances_move_and_the_project_switches(old, make_extension):
    old.ok("install", source=str(make_extension("next", **next_version())))
    result = old.ok("upgrade", extension="sample")
    assert (result["from"], result["to"], result["status"]) == ("1.0.0", "1.1.0", "upgraded")
    assert result["instances"][0] == {"instance": "first", "migrated": True, "result": {
        "moved": 1, "folder": f"{old.root}/first", "from": "1.0.0", "to": "1.1.0"}}
    assert result["replacements_to_review"] == [{"instance": "first", "skill": "do", "assembly": "method"}]
    assert "layout_changes" not in result and result["code_approved"] is True
    for folder in ("first", "second"):
        assert old.yaml(f"{folder}/state/cards.yaml") == {"n": {"front": f"Question {folder}"}}
        assert (old.root / folder / "state/notes.yaml").exists()  # nothing is lost
    text = old.read("flowkit.yaml")
    assert text.startswith("# Written by a person\n") and "version: 1.1.0" in text and text.count("next") == 1
    installed = old.ok("install", source=str(make_extension("next", **next_version())))
    assert old.yaml("flowkit.yaml")["extensions"]["sample"]["digest"] == installed["digest"]
    assert {item["extension"] for item in old.status()["instances"]} == {"sample@1.1.0"}
    assert old.ok("upgrade", extension="sample")["status"] == "unchanged"


def test_a_failing_migration_switches_nothing(old, make_extension):
    old.ok("install", source=str(make_extension("next", **next_version())))
    old.ok("set", instance="second", target="notes.n", changes=["text=bad"])
    before = snapshot(old)
    error = old.fails("upgrade", "upgrade_failed", extension="sample")
    [failed] = error["details"]["instances"]
    assert failed["instance"] == "second" and failed["problem"]["code"] == "handler_failed"
    assert snapshot(old) == before


def test_state_that_does_not_fit_the_new_version_stops_the_switch(old, make_extension):
    contract = {**FILES, "contracts/note.yaml": "required: [title]\nproperties: {title: The title}\n"}
    old.ok("install", source=str(make_extension("next", version="2.0.0", **{
        **MANIFEST, "files": contract, "skills": SKILLS, "assemblies": ASSEMBLIES})))
    error = old.fails("upgrade", "upgrade_failed", extension="sample", to="2.0.0")
    assert [item["problem"]["code"] for item in error["details"]["instances"]] == ["schema_validation"] * 2
    assert old.status()["instances"][0]["extension"] == "sample@1.0.0"


def test_local_rules_that_do_not_fit_stop_the_switch(old, make_extension):
    skills = {"do": {"description": "Do", "instructions": ["method"]}}
    old.ok("install", source=str(make_extension("next", **next_version(skills=skills))))
    error = old.fails("upgrade", "upgrade_failed", extension="sample")
    [failed] = error["details"]["instances"]
    assert (failed["instance"], failed["problem"]["code"]) == ("first", "invalid_replacement")


def test_a_failed_write_puts_the_state_back(old, make_extension, monkeypatch):
    old.ok("install", source=str(make_extension("next", **next_version())))
    before = snapshot(old)
    real = content.write_bytes

    def write(root, path, data, **options):
        if path == "flowkit.yaml":
            raise OSError(28, "No space left on device")
        real(root, path, data, **options)

    monkeypatch.setattr(content, "write_bytes", write)
    old.fails("upgrade", "file_error", extension="sample")
    assert snapshot(old) == before


def test_a_migration_cannot_add_a_dependency_cycle(old, make_extension):
    for name in ("one", "two"):
        old.ok("set", instance="first", target=f"works.{name}", changes=[f"title={name}"])
    script = MIGRATE.replace('print(json.dumps', '''works = state["works"]
if works:
    works["one"]["after"] = ["two"]
    works["one"]["parent"] = "two"
print(json.dumps''').replace('"state": {"cards": cards}', '"state": {"cards": cards, "works": works}')
    old.ok("install", source=str(make_extension("next", **next_version(files={**NEXT_FILES, "scripts/migrate.py": script}))))
    before = snapshot(old)
    problem = old.fails("upgrade", "upgrade_failed", extension="sample")["details"]["instances"]
    assert len(problem) == 1 and problem[0]["instance"] == "first"
    assert problem[0]["problem"]["code"] == "work_cycle"
    assert problem[0]["problem"]["details"]["works"] == ["one", "two", "one"]
    assert snapshot(old) == before


def test_an_earlier_cycle_can_still_be_read_and_migrated(old, make_extension):
    file = "first/state/works.yaml"
    old.write(file, "format: 1\nworks:\n  one: {title: One, status: open, after: [one]}\n")
    before = old.read(file)
    assert old.ok("state", instance="first")["state"]["works"]["one"]["after"] == ["one"]
    old.ok("install", source=str(make_extension("next", **next_version())))
    assert old.ok("upgrade", extension="sample")["status"] == "upgraded"
    assert old.read(file) == before


def test_without_a_migration_the_state_stays(old, make_extension):
    files = {**FILES, "instructions/method.md": "Another\n"}
    old.ok("install", source=str(make_extension("next", version="1.0.1", layout={"reports": "Other", "new": "New"}, **{
        **MANIFEST, "files": files, "skills": SKILLS, "assemblies": ASSEMBLIES})))
    before = snapshot(old)
    result = old.ok("upgrade", extension="sample")
    assert result["instances"] == [{"instance": name, "migrated": False} for name in ("first", "second")]
    assert result["layout_changes"] == {"new": "New", "reports": "Other", "sources": None}
    after = snapshot(old)
    assert {path for path in after if after[path] != before.get(path)} == {"flowkit.yaml"}


def test_a_part_that_got_another_file_moves(old, make_extension):
    state = {**MANIFEST["state"], "notes": {**MANIFEST["state"]["notes"], "file": "other/notes.yaml"}}
    old.ok("install", source=str(make_extension("next", version="1.0.1", files=FILES, skills=SKILLS,
                                                assemblies=ASSEMBLIES, state=state,
                                                operations=MANIFEST["operations"])))
    old.ok("upgrade", extension="sample")
    assert old.ok("state", instance="first", target="notes.n")["state"]["notes.n"] == {"text": "Question first"}


def test_the_old_version_may_be_gone(old, make_extension):
    old.ok("install", source=str(make_extension("next", **next_version(migrate=None, state=MANIFEST["state"]))))
    old.ok("uninstall", extension="sample@1.0.0")
    assert old.reason("first") == "extension_not_installed"
    assert old.ok("upgrade", extension="sample")["replacements_to_review"] == []
    assert old.status()["counts"] == {"instances": 2, "broken": 0, "notices": 0}


def test_the_new_code_needs_its_own_approval(old, make_extension):
    old.ok("install", source=str(make_extension("next", **next_version())))
    old.ok("unapprove", extension="sample@1.1.0")
    error = old.fails("upgrade", "upgrade_failed", extension="sample")
    assert error["details"]["instances"][0]["problem"]["code"] == "code_not_approved"


def test_what_cannot_be_upgraded(old, make_extension):
    old.fails("upgrade", "extension_not_declared", extension="other")
    old.fails("upgrade", "extension_not_installed", extension="sample", to="9.0.0")
    old.fails("upgrade", "invalid_version", extension="sample", to="newest")
    assert old.ok("upgrade", extension="sample", to="1.0.0")["status"] == "unchanged"
    make_extension("working", id="working").rename(old.root / "working")
    old.ok("connect", extension="./working", folder="w")
    old.fails("upgrade", "invalid_request", extension="working")
    old.ok("revoke")
    old.fails("upgrade", "project_not_approved", extension="sample")


@pytest.mark.parametrize("damage", ["yaml", "folder", "field"])
def test_a_broken_instance_that_may_belong_to_the_extension_stops_the_switch(old, make_extension, damage):
    old.ok("install", source=str(make_extension("next", **next_version())))
    if damage == "folder":
        (old.root / "second").rename(old.root / "elsewhere")
    else:
        old.write("second/instance.yaml", "format: [1\n" if damage == "yaml" else
                  "format: 1\nextension: sample\nruls: x\n")
    before = snapshot(old)
    error = old.fails("upgrade", "upgrade_failed", extension="sample")
    [failed] = error["details"]["instances"]
    assert failed["instance"] == "second" and snapshot(old) == before
    assert ("cannot tell whether it belongs to sample" in failed["problem"]["message"]) == (damage != "field")
    old.ok("disconnect", address="second")
    assert [item["instance"] for item in old.ok("upgrade", extension="sample")["instances"]] == ["first"]


def test_a_broken_instance_of_another_extension_does_not_matter(old, make_extension):
    old.ok("install", source=str(make_extension("next", **next_version())))
    old.ok("connect", extension="core", folder="notes")
    old.write("notes/instance.yaml", "format: 1\nextension: core\nruls: x\n")
    assert old.ok("upgrade", extension="sample")["status"] == "upgraded"


@pytest.mark.parametrize("approved", [True, False])
def test_the_question_says_whether_the_new_code_may_run(old, make_extension, approved):
    old.ok("install", source=str(make_extension("next", version="1.0.1", files=FILES, **{
        **MANIFEST, "skills": SKILLS, "assemblies": ASSEMBLIES})))
    if not approved:
        old.ok("unapprove", extension="sample@1.0.1")
    asked = []
    result = api.dispatch("upgrade", {"extension": "sample"}, human=True, root=old.root,
                          confirm=lambda text: asked.append(text) or True)
    assert "migrate" not in asked[0]
    assert ("flowkit approve sample@1.0.1" in asked[0]) == (not approved)
    assert result["code_approved"] is approved
    assert result.get("approve") == (None if approved else "flowkit approve sample@1.0.1")


def test_the_list_for_git_follows_the_new_version(old, make_extension):
    old.ok("install", source=str(make_extension("next", **next_version())))
    subprocess.run(["git", "init", "-q"], cwd=old.root, check=True)
    result = old.ok("upgrade", extension="sample")
    assert not (old.root / ".gitattributes").exists() and "git_problem" not in result
    old.ok("upgrade", extension="sample", to="1.0.0")
    old.ok("setup-git")
    assert "/first/state/cards.yaml" not in old.read(".gitattributes")
    old.ok("upgrade", extension="sample")
    assert "/first/state/cards.yaml merge=flowkit" in old.read(".gitattributes")


def test_connect_adds_the_state_of_the_instance_to_the_list_for_git(old):
    subprocess.run(["git", "init", "-q"], cwd=old.root, check=True)
    old.ok("setup-git")
    old.ok("connect", extension="sample", folder="third")
    assert "/third/state/notes.yaml merge=flowkit" in old.read(".gitattributes")


def test_plan_from_source_then_switch_all_once(old, make_extension):
    source = make_extension("new files", **next_version())
    args = {"source": str(source), "extension": "sample"}
    asked = []
    before = snapshot(old)
    marker = source.parent / "ran"
    handler = source / "scripts/migrate.py"
    handler.write_text(f"open({str(marker)!r}, 'a').write('x')\n" + MIGRATE)
    result = api.dispatch("upgrade", {**args, "check": True}, root=old.root, human=True,
                          confirm=lambda text: asked.append(text))
    assert result["status"] == "planned" and result["install"] and not asked
    assert result["instances"] == ["first", "second"] and result["migrate"] == "migrate"
    assert result["replacements_to_review"] == [{"instance": "first", "skill": "do", "assembly": "method"}]
    assert shlex.split(result["command"]) == [
        "flowkit", "upgrade", "sample", "--to", "1.1.0", "--source", str(source), "--root", str(old.root)]
    assert not marker.exists() and snapshot(old) == before
    assert len(old.ok("extensions")["installed"]) == 1
    denied = api.dispatch("upgrade", args, root=old.root, human=True, confirm=lambda text: False)
    assert denied["error"]["code"] == "not_confirmed" and len(old.ok("extensions")["installed"]) == 1
    result = api.dispatch("upgrade", args, root=old.root, human=True, confirm=lambda text: asked.append(text) or True)
    assert len(asked) == 1 and all(word in asked[0] for word in ("Install", "switch", "migrate", "scripts/migrate.py"))
    assert marker.read_text() == "xx" and result["installation"]["status"] == "installed"
    assert old.ok("upgrade", **args)["status"] == "unchanged" and marker.read_text() == "xx"


def test_failed_switch_reports_successful_installation(old, make_extension):
    old.ok("set", instance="second", target="notes.n", changes=["text=bad"])
    before = snapshot(old)
    source = str(make_extension("next", **next_version()))
    error = old.fails("upgrade", "upgrade_failed", source=source, extension="sample")
    assert snapshot(old) == before and error["details"]["installation"]["status"] == "installed"
    assert len(old.ok("extensions")["installed"]) == 2
    old.ok("unapprove", extension="sample@1.1.0")
    plan = old.ok("upgrade", extension="sample", source=source, check=True)
    assert plan["approve"] == "flowkit approve sample@1.1.0" and not plan["install"]
    assert shlex.split(plan["command"]) == [
        "flowkit", "upgrade", "sample", "--to", "1.1.0", "--source", source, "--root", str(old.root)]
    failed = old.fails("upgrade", "upgrade_failed", source=source, extension="sample")
    assert failed["details"]["instances"][0]["problem"]["code"] == "code_not_approved"


def test_source_version_and_id_are_checked_before_installing(old, make_extension):
    for changes, to, code in [({"id": "other"}, {}, "source_mismatch"), ({}, {"to": "1.2.0"}, "source_mismatch"),
                              ({"version": "0.9.0"}, {}, "invalid_request"), ({}, {"to": "oops"}, "invalid_version"),
                              ({"requires": {"core": ">=9.0"}}, {}, "core_incompatible")]:
        source = make_extension("next", **next_version(**changes))
        old.fails("upgrade", code, extension="sample", source=str(source), **to)
    assert len(old.ok("extensions")["installed"]) == 1
    earlier = make_extension("next", **next_version(version="0.9.0"))
    assert old.ok("upgrade", extension="sample", source=str(earlier), to="0.9.0")["to"] == "0.9.0"


def test_plan_checks_user_rules_and_state_without_a_handler(old, user, make_extension):
    rules = user.config / "rules/sample.yaml"
    rules.parent.mkdir(parents=True, exist_ok=True)
    rules.write_text("skills: {removed: false}\n")
    source = str(make_extension("next", **next_version()))
    old.fails("upgrade", "unknown_skill", extension="sample", source=source, check=True)
    rules.unlink()
    files = {**FILES, "contracts/note.yaml": "required: [title]\nproperties: {title: The title}\n"}
    make_extension("next", version="2.0.0", **{**MANIFEST, "files": files, "skills": SKILLS, "assemblies": ASSEMBLIES})
    error = old.fails("upgrade", "upgrade_failed", extension="sample", source=source, check=True)
    assert [item["problem"]["code"] for item in error["details"]["instances"]] == ["schema_validation"] * 2
    assert len(old.ok("extensions")["installed"]) == 1


def test_changed_user_replacement_is_reported_once_for_all_instances(old, user, make_extension):
    rules = user.config / "rules/sample.yaml"
    rules.parent.mkdir(parents=True, exist_ok=True)
    rules.write_text("skills: {do: {replace: {method: {text: Mine}}}}\n")
    args = {"extension": "sample", "source": str(make_extension("next", **next_version()))}
    expected = [{"instance": "first", "skill": "do", "assembly": "method"},
                {"source": str(rules), "skill": "do", "assembly": "method"}]
    assert old.ok("upgrade", check=True, **args)["replacements_to_review"] == expected
    assert old.ok("upgrade", **args)["replacements_to_review"] == expected


def test_upgrade_compares_user_replacements_and_layout_without_instances(project, user, make_extension):
    rules = user.config / "rules/sample.yaml"
    rules.parent.mkdir(parents=True, exist_ok=True)
    rules.write_text("skills: {do: {replace: {method: {text: Mine}}}}\n")
    old = make_extension(**{**MANIFEST, "skills": SKILLS, "assemblies": ASSEMBLIES, "files": FILES})
    project.ok("install", source=str(old))
    project.write("flowkit.yaml", "format: 2\nextensions:\n  sample: {version: 1.0.0}\n")
    source = make_extension("next", **next_version(layout={"reports": "Published reports"}))
    args = {"extension": "sample", "source": str(source)}

    for check in (True, False):
        result = project.ok("upgrade", check=check, **args)
        assert not result["instances"]
        assert result["replacements_to_review"] == [{"source": str(rules), "skill": "do", "assembly": "method"}]
        assert result["layout_changes"] == {"reports": "Published reports", "sources": None}


def test_change_of_pin_while_confirming_stops_the_switch(old, make_extension):
    source = str(make_extension("next", **next_version()))

    def change_pin(question):
        old.write("flowkit.yaml", old.read("flowkit.yaml").replace("version: 1.0.0", "version: 2.0.0"))
        return True

    result = api.dispatch("upgrade", {"extension": "sample", "source": source}, root=old.root, human=True,
                          confirm=change_pin)
    assert result["error"]["code"] == "extension_mismatch"
    assert result["error"]["details"]["installation"]["status"] == "installed"
    assert old.yaml("flowkit.yaml")["extensions"]["sample"]["version"] == "2.0.0"
    assert not (old.root / "first/state/cards.yaml").exists()
