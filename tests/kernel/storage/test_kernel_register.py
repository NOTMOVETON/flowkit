import json
import subprocess

import pytest
import yaml

from flowkit.kernel import api
from flowkit.kernel.commands.storage import open_storage
from flowkit.kernel.errors import KernelError
from flowkit.kernel.io import content
from flowkit.kernel.storage import prose_index, register
from flowkit.kernel.storage.maps import ProjectMaps


def files(workspace, instance="a"):
    return workspace.yaml(f"{instance}/map.yaml")["files"]


def checked(workspace, instance="a"):
    return workspace.ok("check", instance=instance)["instances"][0]


def test_register_new_changed_and_unchanged(one, note):
    first = note(one, "a", "reports/First Report.md", "One\n", type="report", about="The first")
    assert first == {"status": "new", "path": "reports/First Report.md", "id": "first-report", "type": "report",
                     "about": "The first", "edition": 1}
    second = note(one, "a", "reports/First Report.md", "Two\n")
    assert (second["status"], second["edition"], second["about"]) == ("changed", 2, "The first")
    assert one.read(".flowkit/shadow/a/first-report") == "Two\n"
    before = one.read("a/map.yaml")
    again = one.ok("register", instance="a", paths=["reports/First Report.md"])["notes"][0]
    assert again["status"] == "unchanged" and one.read("a/map.yaml") == before
    assert one.yaml("a/map.yaml")["folders"]["reports"] == {"about": "Finished reports"}


def test_russian_names(one, note):
    done = note(one, "a", "заметки/Обзор DDS.md", "Текст\n", about="О задержках")
    assert done["id"] == "обзор-dds"
    assert "заметки/Обзор DDS.md:" in one.read("a/map.yaml")
    assert one.ok("read", instance="a", ref="обзор-dds")["file"].endswith("Обзор DDS.md")
    note(one, "a", "б.md", id="Ключ")
    linked = one.ok("link", instance="a", note="Ключ", relation="about", targets=["обзор-dds@1"])
    assert linked["archived_editions"] == ["обзор-dds@1"]
    assert one.read("a/archive/editions/обзор-dds/1.md") == "Текст\n"


def test_any_bytes_can_be_registered(one):
    (one.root / "a/pic.png").write_bytes(b"\x89PNG\xff\x00")
    assert one.ok("register", instance="a", paths=["pic.png"])["notes"][0]["id"] == "pic"
    (one.root / "a/pic.png").write_bytes(b"\xff")
    one.ok("revert", instance="a", notes=["pic"])
    assert (one.root / "a/pic.png").read_bytes() == b"\x89PNG\xff\x00"


def test_registration_is_all_or_none(one):
    one.write("a/x.md", "x")
    before = one.read("a/map.yaml")
    one.fails("register", "missing_file", instance="a", paths=["x.md", "none.md"])
    one.fails("register", "invalid_request", instance="a", paths=["x.md", "y.md"], about="Both")
    one.fails("register", "unknown_type", instance="a", paths=["x.md"], type="claim")
    one.fails("register", "invalid_name", instance="a", paths=["x.md"], id="a b")
    one.fails("register", "invalid_value", instance="a", paths=["x.md"], about="a\nb")
    one.fails("register", "unknown_instance", instance="z", paths=["x.md"])
    assert one.read("a/map.yaml") == before


@pytest.mark.parametrize("path", ["map.yaml", "instance.yaml", "state/works.yaml", "archive/x.md", ".hidden.md",
                                  ".git/config", ".flowkit/x", ".obsidian/x.md", "link.md"])
def test_files_that_are_never_notes(one, path):
    one.write("a/archive/x.md", "x")
    (one.root / "a/link.md").symlink_to(one.root / "a/archive/x.md")
    for force in (False, True):
        assert one.fails("register", "ignored_path", instance="a", paths=[path], force=force)["details"]["path"] == path


@pytest.mark.parametrize("path", ["../flowkit.yaml", "/etc/hosts"])
def test_paths_outside_an_instance(one, path):
    one.fails("register", "invalid_path", instance="a", paths=[path])


def test_ignored_files_need_force(one):
    one.write("a/map.yaml", "format: 1\nignore: ['build/**']\nfolders: {}\nfiles: {}\n")
    one.write("a/build/out.md", "x")
    one.write("a/y.md", "y")
    error = one.fails("register", "ignored_path", instance="a", paths=["y.md", "build/out.md"])
    assert error["details"] == {"path": "build/out.md", "ignore": ["build/**"]} and files(one) == {}
    assert one.ok("register", instance="a", paths=["build/out.md"], force=True)["notes"][0]["status"] == "new"
    one.write("a/build/out.md", "xx")  # a note that is in the map stays one
    assert one.ok("register", instance="a", paths=["build/out.md"])["notes"][0]["edition"] == 2


def test_a_moved_and_edited_note_is_known_by_its_former_path(one, note):
    note(one, "a", "x.md", id="plan")
    note(one, "a", "still.md")
    (one.root / "a/x.md").unlink()
    one.write("a/y.md", "Rewritten\n")
    done = one.ok("register", instance="a", paths=["y.md"], moved_from="x.md")["notes"][0]
    assert (done["status"], done["id"], done["edition"], done["previous_path"]) == ("moved", "plan", 2, "x.md")
    for number, former in enumerate(("still.md", "never.md")):  # not gone, or never a note
        one.write(f"a/new-{number}.md", f"{number}\n")
        done = one.ok("register", instance="a", paths=[f"new-{number}.md"], moved_from=former)["notes"][0]
        assert (done["status"], done["id"]) == ("new", f"new-{number}")
    one.fails("register", "invalid_request", instance="a", paths=["y.md", "still.md"], moved_from="x.md")


def test_ids_are_unique(one, note):
    note(one, "a", "reports/readme.md")
    assert note(one, "a", "sources/readme.md")["id"] == "readme-2"
    one.write("a/x.md", "x")
    assert one.fails("register", "id_taken", instance="a", paths=["x.md"], id="readme")["details"]["path"] == (
        "reports/readme.md")


def test_check_reports_every_status(one, note):
    for name in ("same", "edited", "lost", "old"):
        note(one, "a", f"{name}.md")
    one.write("a/edited.md", "Edited\n")
    (one.root / "a/lost.md").unlink()
    (one.root / "a/reports").mkdir(exist_ok=True)
    (one.root / "a/old.md").rename(one.root / "a/reports/new name.md")
    one.write("a/fresh.md", "Fresh\n")
    assert checked(one) == {
        "instance": "a", "unchanged": 1, "changed": [{"path": "edited.md", "id": "edited"}],
        "missing": [{"path": "lost.md", "id": "lost"}],
        "moved": [{"path": "reports/new name.md", "id": "old", "previous_path": "old.md"}], "new": ["fresh.md"]}
    assert files(one)["reports/new name.md"]["id"] == "old" and "old.md" not in files(one)
    assert "moved" not in checked(one)
    assert one.ok("check")["instances"][0]["instance"] == "a"


def test_an_ambiguous_move_is_left_to_the_agent(one, note):
    note(one, "a", "x.md", "Same\n")
    (one.root / "a/x.md").rename(one.root / "a/y.md")
    one.write("a/z.md", "Same\n")
    result = checked(one)
    assert "moved" not in result and result["new"] == ["y.md", "z.md"]
    done = one.ok("register", instance="a", paths=["z.md"])["notes"][0]
    assert (done["status"], done["id"], done["previous_path"]) == ("moved", "x", "x.md")


def test_a_note_moved_and_edited_keeps_the_id_it_is_given(one, note):
    note(one, "a", "x.md", type="report")
    (one.root / "a/x.md").unlink()
    one.write("a/y.md", "Rewritten\n")
    done = one.ok("register", instance="a", paths=["y.md"], id="x")["notes"][0]
    assert (done["status"], done["id"], done["edition"], done["type"]) == ("moved", "x", 2, "report")
    assert list(files(one)) == ["y.md"]


def test_an_outside_edit_is_accepted_or_reverted(one, note):
    note(one, "a", "x.md", "Mine\n")
    one.write("a/x.md", "Theirs\n")
    assert one.ok("read", instance="a", ref="x")["status"] == "changed"
    assert one.ok("revert", instance="a", notes=["x"])["notes"] == [{"path": "x.md", "status": "reverted"}]
    assert one.read("a/x.md") == "Mine\n" and files(one)["x.md"]["edition"] == 1
    assert one.ok("revert", instance="a", notes=["x.md"])["notes"][0]["status"] == "unchanged"
    one.write("a/x.md", "Theirs\n")
    done = one.ok("accept", instance="a", notes=["x.md"])["notes"][0]
    assert (done["status"], done["edition"]) == ("accepted", 2)
    one.write("a/new.md", "New\n")
    one.fails("accept", "not_registered", instance="a", notes=["new.md"])
    (one.root / "a/x.md").unlink()
    one.ok("revert", instance="a", notes=["x"])
    assert one.read("a/x.md") == "Theirs\n"


def test_a_shadow_copy_is_used_only_when_it_is_the_registered_text(one, note):
    note(one, "a", "x.md", "Mine\n")
    one.write(".flowkit/shadow/a/x", "Something else\n")
    one.write("a/x.md", "Theirs\n")
    one.fails("revert", "no_shadow", instance="a", notes=["x"])
    one.write("a/x.md", "Mine\n")
    checked(one)  # an unchanged note gets its copy back
    one.write("a/x.md", "Theirs\n")
    one.ok("revert", instance="a", notes=["x"])
    assert one.read("a/x.md") == "Mine\n"


def test_nested_instances_and_ignored_files_are_left_out(one, note):
    one.ok("connect", extension="sample", folder="a/inner")
    one.write("a/inner/x.md", "x")
    one.write("a/build/out.md", "x")
    one.write("a/debug.log", "x")
    one.write("a/map.yaml", "format: 1\nignore: ['build/**', '*.log']\nfolders: {}\nfiles: {}\n")
    assert "new" not in checked(one)
    assert checked(one, "a.inner")["new"] == ["x.md"]
    error = one.fails("register", "ignored_path", instance="a", paths=["inner/x.md"])
    assert error["details"]["owner"] == "a.inner"
    note(one, "a", "y.md")
    assert one.yaml("a/map.yaml")["ignore"] == ["build/**", "*.log"]


def test_an_instance_at_the_project_root(sample, note):
    sample.ok("connect", extension="sample", folder=".")
    sample.ok("connect", extension="sample", folder="deep/inner")
    sample.write("deep/x.md", "x")
    assert checked(sample, "sample")["other_unregistered"] == 1 and "new" not in checked(sample, "sample")
    sample.ok("describe", instance="sample", note="deep", about="Notes")
    assert checked(sample, "sample")["new"] == ["deep/x.md"]


def test_describe_notes(one, note):
    note(one, "a", "x.md")
    done = one.ok("describe", instance="a", note="x", about="About x", type="core.note", on_change={"hint": "Look"})
    assert done["about"] == "About x" and done["type"] == "note" and done["on_change"] == {"hint": "Look"}
    before = one.read("a/map.yaml")
    error = one.fails("describe", "invalid_value", instance="a", note="x.md", about="Changed",
                      on_change={"operation": "record"})
    assert error["details"] == {"field": "on_change", "operation": "record",
                                "fields": ["edition", "event", "id", "path", "name"]}
    assert one.read("a/map.yaml") == before
    for value in ("run", {"operation": "fly"}, {"hint": ""}, {"hint": "a", "operation": "record"}):
        one.fails("describe", "invalid_value", instance="a", note="x", on_change=value)
    done = one.ok("describe", instance="a", note="x", about="", on_change=None)
    assert "about" not in done and "on_change" not in done and done["edition"] == 1
    one.fails("describe", "invalid_request", instance="a", note="x")
    one.fails("describe", "not_registered", instance="a", note="none", about="x")


def test_an_id_changes_only_while_nobody_uses_it(one, note):
    note(one, "a", "x.md", "Mine\n")
    note(one, "a", "y.md")
    one.fails("describe", "id_taken", instance="a", note="x", id="y")
    assert one.ok("describe", instance="a", note="x", id="z")["id"] == "z"
    one.write("a/x.md", "Theirs\n")
    one.ok("revert", instance="a", notes=["z"])
    one.ok("link", instance="a", note="y", relation="about", targets=["z"])
    assert one.fails("describe", "id_in_use", instance="a", note="z", id="w")["details"]["used_by"] == ["y (about)"]


def test_describe_and_forget_folders(one):
    one.fails("describe", "not_registered", instance="a", note="ideas", about="Ideas")
    (one.root / "a/ideas").mkdir()
    one.fails("describe", "invalid_request", instance="a", note="ideas", on_change="notify")
    one.ok("describe", instance="a", note="ideas/", about="Ideas")
    one.ok("describe", instance="a", note="ideas", on_change="notify")
    assert one.yaml("a/map.yaml")["folders"]["ideas"] == {"about": "Ideas", "on_change": "notify"}
    before = one.read("a/map.yaml")
    one.fails("describe", "invalid_value", instance="a", note="ideas", about="Changed",
              on_change={"operation": "record"})
    assert one.read("a/map.yaml") == before
    one.fails("describe", "invalid_request", instance="a", note="ideas", type="note")
    assert one.ok("forget", instance="a", note="ideas/") == {
        "ok": True, "instance": "a", "folder": "ideas", "forgotten": True}
    assert "ideas" not in one.yaml("a/map.yaml")["folders"] and (one.root / "a/ideas").is_dir()


def test_problems_finds_invalid_operations_in_the_map(one, note):
    note(one, "a", "x.md")
    note(one, "a", "ideas/y.md")
    one.ok("describe", instance="a", note="ideas", about="Ideas")
    content = one.yaml("a/map.yaml")
    for data in content["files"].values():
        data["on_change"] = {"operation": "record"}
    content["folders"]["ideas"]["on_change"] = {"operation": "unknown"}
    before = yaml.safe_dump(content, sort_keys=False)
    one.write("a/map.yaml", before)

    [found] = one.ok("problems", instance="a")["instances"]
    first, second, folder = found["invalid_rules"]
    assert first == {
        "kind": "note", "path": "ideas/y.md", "operation": "record", "reason": "incompatible_inputs",
        "message": "FlowKit calls record with the inputs path, id, event, edition, "
        "but its contract does not have edition, event, id, path and also requires name.",
        "fields": ["edition", "event", "id", "path", "name"],
    }
    assert second == {**first, "path": "x.md"}
    assert folder == {"kind": "folder", "path": "ideas", "operation": "unknown", "reason": "unknown_operation"}
    assert one.read("a/map.yaml") == before

    for target in ("ideas/y.md", "x.md", "ideas"):
        one.ok("describe", instance="a", note=target, on_change=None)
    assert "invalid_rules" not in one.ok("problems", instance="a")["instances"][0]


def test_forget(two, note):
    note(two, "a", "x.md")
    note(two, "b", "y.md")
    two.ok("link", instance="b", note="y", relation="based_on", targets=["a:x"])
    before = two.read("a/map.yaml")
    assert two.fails("forget", "note_in_use", instance="a", note="x")["details"]["used_by"] == ["b:y (based_on)"]
    assert two.read("a/map.yaml") == before
    done = two.ok("forget", instance="a", note="x", force=True)
    assert done["file_exists"] is True and done["still_used_by"] == ["b:y (based_on)"]
    assert files(two) == {} and not (two.root / ".flowkit/shadow/a/x").exists()
    assert checked(two)["new"] == ["x.md"]


def test_sessions_do_not_lose_each_others_changes(one, note):
    """Two maps read before a change must not overwrite it: every command reads the map again."""
    one.write("a/x.md", "x")
    one.write("a/y.md", "y")
    calls = [("s1", "register", {"paths": ["x.md"]}), ("s2", "register", {"paths": ["y.md"]}),
             ("s1", "describe", {"note": "x", "about": "By one"}), ("s2", "describe", {"note": "y", "about": "By two"})]
    for session, command, args in calls:
        assert api.dispatch(command, {"instance": "a", **args}, session=session, root=one.root)["ok"]
    assert {path: entry["about"] for path, entry in files(one).items()} == {"x.md": "By one", "y.md": "By two"}


def test_parallel_processes_keep_all_registrations(one):
    from concurrent.futures import ThreadPoolExecutor

    names = [f"n{number}.md" for number in range(12)]
    for name in names:
        one.write(f"a/{name}", name)
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda name: one.call("register", instance="a", paths=[name]), names))
    assert all(result["ok"] for result in results) and set(files(one)) == set(names)


def test_a_broken_map_stops_only_its_instance(two, note):
    note(two, "a", "x.md")
    two.write("b/map.yaml", "format: 9\n")
    two.fails("check", "invalid_map", instance="b")
    results = {item["instance"]: item for item in two.ok("check")["instances"]}
    assert results["a"]["unchanged"] == 1 and results["b"]["problem"]["code"] == "invalid_map"
    assert note(two, "a", "y.md")["status"] == "new"


def test_unapproved_projects_give_nothing(one, note):
    note(one, "a", "x.md")
    one.ok("revoke")
    listed = {"check": {}, "problems": {}, "map": {"instance": "a"}, "types": {"instance": "a"},
              "register": {"instance": "a", "paths": ["x.md"]}, "accept": {"instance": "a", "notes": ["x"]},
              "revert": {"instance": "a", "notes": ["x"]}, "forget": {"instance": "a", "note": "x"},
              "describe": {"instance": "a", "note": "x", "about": "y"}, "read": {"instance": "a", "ref": "x"},
              "links": {"instance": "a", "ref": "x"},
              "link": {"instance": "a", "note": "x", "relation": "about", "targets": ["y"]},
              "unlink": {"instance": "a", "note": "x", "relation": "about", "targets": ["y"]}}
    for command, args in listed.items():
        one.fails(command, "project_not_approved", human=False, **args)


def test_observers_see_changes_after_the_lock_is_released(two, note, monkeypatch):
    note(two, "a", "x.md")
    note(two, "b", "y.md")
    two.ok("link", instance="b", note="y", relation="based_on", targets=["a:x@1"])
    seen = []

    def observer(changes):
        seen.extend(changes)
        inner = two.ok("check", instance="b") if len(seen) == 1 else {}  # would hang inside the lock
        return [{"hint": change.path} for change in changes if inner]

    monkeypatch.setattr(api.hooks, "setup", lambda kernel: kernel.change_observers.append(observer), raising=False)
    two.write("a/x.md", "Edited\n")
    result = two.ok("register", instance="a", paths=["x.md"])
    assert result["effects"] == [{"hint": "x.md"}]
    [change] = seen
    assert (change.event, change.entry.edition, change.previous.edition) == ("changed", 2, 1)
    assert [(item.address, item.id, item.edition) for item in change.dependents] == [("b", "y", 1)]
    two.write("a/x.md", "Again\n")
    two.ok("check", instance="a")
    assert seen[-1].event == "found"


def test_diff_against_the_registered_text(one, note):
    note(one, "a", "x.md", "One\nTwo\n")
    one.write("a/x.md", "One\n2")
    storage = open_storage(api.Kernel(one.root, api.UserPaths.from_environment()))
    instance = storage.project.instance("a")
    assert storage.diff(instance, "x.md") == (
        "--- registered/x.md\n+++ current/x.md\n@@ -1,2 +1,2 @@\n One\n-Two\n+2\n\\ No newline at end of file\n")
    (one.root / "a/x.md").write_bytes(b"\xff")
    assert storage.diff(instance, "x.md") is None


def test_large_files_have_no_copy(one, monkeypatch):
    from flowkit.kernel.io import content
    real = content.read_bytes
    monkeypatch.setattr(content, "read_bytes", lambda root, path: real(root, path, max_bytes=10))
    one.write("a/big.bin", "x" * 50)
    assert one.ok("register", instance="a", paths=["big.bin"])["notes"][0]["status"] == "new"
    assert checked(one)["unchanged"] == 1
    one.write("a/big.bin", "y" * 50)
    one.fails("revert", "no_shadow", instance="a", notes=["big"])


def test_results_are_json(one, note):
    json.dumps(note(one, "a", "x.md"))


def test_the_ignore_globs_are_edited_by_command(one):
    one.write("a/build/out.md", "x")
    one.ok("describe", instance="a", note="build", about="Built notes")
    one.write("a/keep.log", "x")
    one.ok("register", instance="a", paths=["keep.log"])
    assert one.ok("ignore", instance="a") == {"ok": True, "instance": "a", "ignore": []}
    changed = one.ok("ignore", human=False, instance="a", add=["build/**", "*.log", "build/**"])
    assert changed["ignore"] == ["build/**", "*.log"] and changed["still_registered"] == ["keep.log"]
    assert "new" not in one.ok("check", instance="a")["instances"][0]
    before = one.read("a/map.yaml")
    assert before.startswith("format: 1\nignore:\n- build/**\n- '*.log'\n")
    one.ok("ignore", instance="a", add=["*.log"], remove=["none"])
    assert one.read("a/map.yaml") == before
    assert one.ok("ignore", instance="a", remove=["build/**", "*.log"])["ignore"] == []
    assert one.ok("check", instance="a")["instances"][0]["new"] == ["build/out.md"]
    for pattern in ("/build/**", "./build/**", "../b/*"):
        one.fails("ignore", "invalid_path", instance="a", add=[pattern])


def test_files_named_by_the_configuration_are_no_notes(one, note):
    note(one, "a", "early.md", "Registered before the configuration named it\n")
    for name in ("rules.md", "method.md", "more.md", "tpl.md", "project.md", "real.md"):
        one.write(f"a/{name}", f"{name}\n")
    one.write("a/instance.yaml", "format: 1\nextension: sample\nrules: {file: ./rules.md}\nskills:\n  investigate:\n"
              "    add: {file: more.md}\n    replace: {method: {file: method.md}}\n"
              "types: {diary: {description: A day, template: tpl.md}, log: {description: A log, template: early.md}}\n")
    one.write("flowkit.yaml", one.read("flowkit.yaml") + "instructions: {file: a/project.md}\n")
    [found] = one.ok("check", instance="a")["instances"]
    assert found["new"] == ["real.md"] and "other_unregistered" not in found
    assert "uses it as rules" in one.fails("register", "ignored_path", instance="a", paths=["rules.md"])["message"]
    one.write("a/early.md", "Edited\n")
    assert one.ok("register", instance="a", paths=["early.md"])["notes"][0]["edition"] == 2


def test_a_folder_registers_every_file_below_it(one, note):
    note(one, "a", "wiki/old.md")
    one.write("a/map.yaml", one.read("a/map.yaml").replace("folders:", "ignore: ['*.log']\nfolders:", 1))
    for path in ("wiki/one.md", "wiki/deep/er/two.md", "wiki/x.log", "wiki/.hidden/n.md", "rest.md"):
        one.write(f"a/{path}", path)
    done = one.ok("register", instance="a", paths=["wiki/"], type="report")
    assert {item["path"]: item["type"] for item in done["notes"]} == {
        "wiki/one.md": "report", "wiki/deep/er/two.md": "report"}
    assert done["unchanged"] == 1 and "changed_outside" not in done
    assert files(one)["wiki/old.md"]["type"] == "note" and "rest.md" not in files(one)
    everything = one.ok("register", instance="a", paths=["."])
    assert [item["path"] for item in everything["notes"]] == ["rest.md"] and everything["unchanged"] == 3
    mixed = one.ok("register", instance="a", paths=[".", "wiki", "rest.md"])
    assert mixed["notes"][0]["status"] == "unchanged" and mixed["unchanged"] == 3


def test_a_big_folder_gives_counts(one):
    for number in range(30):
        one.write(f"a/wiki/n{number}.md", f"Text {number}" + (" [x](none.md)" if number == 7 else ""))
    done = one.ok("register", instance="a", paths=["wiki"])
    assert done["summary"] == {"new": 30} and [item["id"] for item in done["notes"]] == ["n7"]
    assert len(files(one)) == 30


def test_a_folder_reports_missing_and_unreadable_files(one, monkeypatch):
    for path in ("wiki/access.md", "wiki/vanishes.md", "wiki/good.md"):
        one.write(f"a/{path}", path)
    read, current = content.read_bytes, register._current

    def unreadable(root, path):
        if path == "a/wiki/access.md":
            raise KernelError("file_error", f"Cannot access {path}: Permission denied", path=path)
        return read(root, path)

    def disappears(storage, instance, path):
        if path == "wiki/vanishes.md":
            (instance.folder / path).unlink()
        return current(storage, instance, path)

    monkeypatch.setattr(content, "read_bytes", unreadable)
    monkeypatch.setattr(register, "_current", disappears)
    done = one.ok("register", instance="a", paths=["wiki"])
    assert [item["path"] for item in done["notes"]] == ["wiki/good.md"]
    assert done["skipped"]["count"] == 2
    assert done["skipped"]["files"] == [
        {"path": "wiki/access.md", "code": "file_error", "message": "Cannot access a/wiki/access.md: Permission denied"},
        {"path": "wiki/vanishes.md", "code": "missing_file", "message": "No regular file at wiki/vanishes.md in a."},
    ]
    assert set(files(one)) == {"wiki/good.md"}


def test_a_folder_limits_the_skipped_list(one, monkeypatch):
    for number in range(25):
        one.write(f"a/wiki/n{number:02}.md", f"Text {number}")

    def unreadable(storage, instance, path):
        raise KernelError("file_error", f"Cannot access {path}.", path=path)

    monkeypatch.setattr(register, "_current", unreadable)
    done = one.ok("register", instance="a", paths=["wiki", "."])
    assert done["notes"] == [] and done["skipped"]["count"] == 25
    assert [item["path"] for item in done["skipped"]["files"]] == [f"wiki/n{n:02}.md" for n in range(20)]
    assert files(one) == {}


@pytest.mark.parametrize("named", ["missing.md", "wiki/named.md"])
def test_a_named_file_is_required_even_with_a_folder(one, named, monkeypatch):
    one.write("a/wiki/good.md", "Good")
    one.write("a/wiki/named.md", "Named")
    current = register._current

    def unreadable(storage, instance, path):
        if path == "wiki/named.md":
            raise KernelError("missing_file", f"Missing {path}.", path=path)
        return current(storage, instance, path)

    monkeypatch.setattr(register, "_current", unreadable)
    one.fails("register", "missing_file", instance="a", paths=["wiki", named])
    assert files(one) == {}


def test_a_folder_checks_the_requested_type_without_new_files(one, note):
    note(one, "a", "wiki/old.md")
    before = one.read("a/map.yaml")
    one.fails("register", "unknown_type", instance="a", paths=["wiki"], type="unknown")
    assert one.read("a/map.yaml") == before


def test_a_mixed_selection_applies_type_to_an_explicit_note_and_new_files(one, note):
    note(one, "a", "wiki/edit.md")
    note(one, "a", "wiki/named.md")
    one.write("a/wiki/edit.md", "An edit")
    one.write("a/wiki/new.md", "A new note")
    done = one.ok("register", instance="a", paths=["wiki", "wiki/named.md"], type="report")
    assert {item["path"]: (item["status"], item["type"]) for item in done["notes"]} == {
        "wiki/edit.md": ("changed", "note"),
        "wiki/named.md": ("described", "report"),
        "wiki/new.md": ("new", "report"),
    }
    assert "unchanged" not in done


def test_a_folder_reports_write_errors_as_command_errors(one, monkeypatch):
    one.write("a/wiki/note.md", "Ready")

    def refused(maps, instance, content):
        raise KernelError("file_error", "Cannot write the map.", path="a/map.yaml")

    monkeypatch.setattr(ProjectMaps, "save", refused)
    assert one.fails("register", "file_error", instance="a", paths=["wiki"])["message"] == "Cannot write the map."
    assert files(one) == {}


def test_a_folder_leaves_out_what_is_no_note(sample):
    sample.ok("connect", extension="sample", folder=".", name="root")
    sample.ok("connect", extension="sample", folder="part/inner")
    sample.write("instance.yaml", sample.read("instance.yaml") + "rules: {file: part/rules.md}\n")
    for path in ("part/n.md", "part/rules.md", "part/inner/x.md"):
        sample.write(path, path)
    (sample.root / "part/link.md").symlink_to("n.md")
    done = sample.ok("register", instance="root", paths=["part"])
    assert [item["path"] for item in done["notes"]] == ["part/n.md"]
    for path in ("part/inner", ".flowkit", "state"):
        (sample.root / path).mkdir(exist_ok=True)
        sample.fails("register", "ignored_path", instance="root", paths=[path])
    sample.fails("register", "missing_file", instance="root", paths=["none"])
    sample.fails("register", "invalid_path", instance="inner", paths=["../"])


def test_a_folder_respects_git(one):
    subprocess.run(["git", "init", "-q", str(one.root)], check=True)
    one.write(".gitignore", "build/\n")
    one.write("a/wiki/n.md", "n")
    one.write("a/wiki/build/out.md", "out")
    assert [item["path"] for item in one.ok("register", instance="a", paths=["wiki"])["notes"]] == ["wiki/n.md"]


@pytest.mark.parametrize("option", [{"id": "x"}, {"about": "x"}, {"moved_from": "x.md"}, {"force": True}])
def test_options_of_one_note_are_refused_for_a_folder(one, option):
    one.write("a/wiki/n.md", "n")
    error = one.fails("register", "invalid_request", instance="a", paths=["wiki"], **option)
    assert "wiki is a folder" in error["message"] and error["details"]["arguments"] == list(option)
    assert files(one) == {}


def test_a_folder_does_not_accept_edits_of_others(one, note):
    note(one, "a", "wiki/theirs.md")
    note(one, "a", "wiki/mine.md")
    note(one, "a", "elsewhere.md")

    def register(session):
        result = api.dispatch("register", {"instance": "a", "paths": ["wiki"]}, session=session, root=one.root)
        assert result["ok"], result
        return result
    one.write("a/wiki/theirs.md", "Edited by the owner")
    one.write("a/elsewhere.md", "Edited by the owner")
    one.write("a/wiki/new.md", "new")
    done = register("s2")  # The first thing this session does with the instance.
    assert [item["path"] for item in done["notes"]] == ["wiki/new.md"] and done["unchanged"] == 1
    assert done["changed_outside"]["count"] == 1 and done["changed_outside"]["paths"] == ["wiki/theirs.md"]
    assert "accept a theirs" in done["changed_outside"]["message"]
    one.write("a/wiki/mine.md", "Edited by the session")
    assert [(item["path"], item["status"]) for item in register("s2")["notes"]] == [("wiki/mine.md", "changed")]
    # The edit outside the folder is still known as one that the owner has to decide about.
    refused = api.dispatch("register", {"instance": "a", "paths": ["elsewhere.md"]}, session="s2", root=one.root)
    assert refused["error"]["code"] == "changed_outside"


def test_a_folder_does_not_claim_a_preexisting_edit_when_the_file_becomes_readable(one, note, monkeypatch):
    note(one, "a", "wiki/theirs.md", "Known text")
    one.write("a/wiki/theirs.md", "An edit made before the session arrived")
    args = {"instance": "a", "paths": ["wiki"]}
    with monkeypatch.context() as blocked:
        def unreadable(root, path):
            raise KernelError("file_error", f"Cannot access {path}.", path=path)

        blocked.setattr(content, "read_bytes", unreadable)
        first = api.dispatch("register", args, session="later", root=one.root)
    assert first["ok"], first
    assert first["skipped"]["files"][0]["path"] == "wiki/theirs.md" and "changed_outside" not in first
    again = api.dispatch("register", args, session="later", root=one.root)
    assert again["ok"], again
    assert again["changed_outside"]["paths"] == ["wiki/theirs.md"] and "skipped" not in again
    assert files(one)["wiki/theirs.md"]["edition"] == 1


def test_a_file_moved_into_a_registered_folder_keeps_its_id(one, note):
    note(one, "a", "n.md", id="kept")
    (one.root / "a/wiki").mkdir()
    (one.root / "a/n.md").rename(one.root / "a/wiki/renamed.md")
    done = one.ok("register", instance="a", paths=["wiki"])["notes"]
    assert [(item["id"], item["status"]) for item in done] == [("kept", "moved")]


def test_a_folder_reports_a_move_alongside_a_skipped_note(one, note, monkeypatch):
    note(one, "a", "wiki/unread.md", "[Old path](../previous.md)")
    note(one, "a", "previous.md", "The moved note")
    (one.root / "a/previous.md").rename(one.root / "a/wiki/moved.md")
    read, read_prose = content.read_bytes, prose_index.read_text

    def read_note(root, path):
        if path == "a/wiki/unread.md":
            raise KernelError("file_error", f"Cannot access {path}.", path=path)
        return read(root, path)

    def read_links(root, path):
        if path == "a/wiki/unread.md":
            raise KernelError("file_error", f"Cannot access {path}.", path=path)
        return read_prose(root, path)

    monkeypatch.setattr(content, "read_bytes", read_note)
    monkeypatch.setattr(prose_index, "read_text", read_links)
    done = one.ok("register", instance="a", paths=["wiki"])
    [moved] = done["notes"]
    assert moved["status"] == "moved" and moved["previous_path"] == "previous.md"
    assert done["skipped"]["files"][0]["path"] == "wiki/unread.md"
