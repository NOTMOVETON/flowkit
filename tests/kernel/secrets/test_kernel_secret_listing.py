"""What agents and people are told about secrets, and that notes never come from a store."""

import json
import subprocess

import pytest
from kernel_secrets import VALUE


def test_needs_and_unbound_names(lab, store, bind):
    store("second")
    store("spare")
    store("of-user", user=True)
    bind(api_key="second")
    listed = lab.ok("secrets", human=False)
    assert [(item["instance"], item["need"], item["store"]) for item in listed["needs"]] == [
        ("a", "api-key", "project"), ("a", "login", "missing"), ("b", "api-key", "missing"), ("b", "login", "missing")]
    assert listed["unbound_project"] == ["spare"] and listed["unbound_user"] == ["of-user"] and "counts" not in listed
    assert listed["needs"][2]["command"] == "flowkit set-secret api-key && flowkit allow-secret b api-key"
    assert (listed["needs"][0]["problem"], listed["needs"][2]["problem"]) == ("not_granted", "unbound")


def test_many_unbound_names_are_counted_and_paged(lab):
    for number in range(130):
        lab.write(f".secrets/service/key-{number:03}", VALUE)
    listed = lab.ok("secrets")
    assert len(listed["unbound_project"]) == 50 and listed["counts"] == {"needs": 4, "unbound_project": 130}
    rest = lab.ok("secrets", offset=120)
    assert rest["unbound_project"] == [f"service/key-{number}" for number in range(120, 130)] and rest["needs"] == []
    assert len(lab.ok("secrets", limit=1000)["unbound_project"]) == 130


def test_the_path_of_a_file_is_given_for_programs(lab, store):
    store("service/ssh")
    assert lab.ok("secrets", human=False, path="service/ssh") == {
        "ok": True, "secret": "service/ssh", "store": "project", "path": str(lab.root / ".secrets/service/ssh")}
    lab.fails("secrets", "secret_missing", path="none")
    lab.fails("secrets", "invalid_path", path="../flowkit.yaml")


def test_status_and_problems_name_the_command(lab, store, needs):
    listed = lab.status()["secrets"]
    assert [(item["instance"], item["need"], item["problem"]) for item in listed] == [
        ("a", "api-key", "unbound"), ("b", "api-key", "unbound")]
    store()
    store("login")
    found = lab.ok("problems", instance="a")["instances"][0]["secrets"]
    assert [(item["need"], item["problem"], item["command"]) for item in found] == [
        ("api-key", "not_granted", "flowkit allow-secret a api-key"),
        ("login", "not_granted", "flowkit allow-secret a login")]
    for instance in ("a", "b"):
        for need in ("api-key", "login"):
            lab.ok("allow-secret", instance=instance, need=need)
    assert "secrets" not in lab.status() and "secrets" not in json.dumps(lab.ok("problems"))


def test_a_bound_name_that_is_missing(lab, bind, needs):
    bind(api_key="gone", login="also-gone")
    assert {name: item["problem"] for name, item in needs().items()} == {"api-key": "missing", "login": "missing"}
    assert lab.ok("rules", instance="a")["secrets"] == {"api-key": {"name": "gone", "from": "instance.yaml"},
                                                        "login": {"name": "also-gone", "from": "instance.yaml"}}


def test_a_store_that_is_a_link_is_reported_and_breaks_nothing_else(lab, tmp_path):
    (tmp_path / "keys").mkdir()
    (lab.root / ".secrets").symlink_to(tmp_path / "keys")
    assert {item["problem"] for item in lab.status()["secrets"]} == {"invalid"}
    lab.fails("secrets", "invalid_secret", path="api-key")


def test_a_store_that_is_a_link_does_not_hide_the_rest(lab, store, tmp_path, needs):
    store("of-user", user=True)
    keys = tmp_path / "my keys"
    keys.mkdir()
    (keys / "api-key").write_text(VALUE)
    (lab.root / ".secrets").symlink_to(keys)
    listed = lab.ok("secrets", human=False)
    assert len(listed["needs"]) == 4 and listed["unbound_user"] == ["of-user"] and "unbound_project" not in listed
    [wrong] = listed["unusable_stores"]
    assert (wrong["store"], wrong["code"]) == ("project", "invalid_secret") and "is a link" in wrong["message"]
    lab.fails("set-secret", "invalid_secret", name="other", from_file=str(keys / "api-key"))
    repair = wrong["message"].partition("files there: ")[2].partition(". Then")[0]
    subprocess.run(["sh", "-c", repair], check=True)
    assert "unusable_stores" not in lab.ok("secrets") and needs()["api-key"]["problem"] == "not_granted"
    assert (keys / "api-key").exists()


@pytest.mark.parametrize("make", [lambda path: path.write_text("x"), lambda path: path.symlink_to("nowhere")])
def test_a_store_that_is_no_folder_at_all_can_be_removed(lab, store, make):
    make(lab.root / ".secrets")
    [wrong] = lab.ok("secrets")["unusable_stores"]
    assert "Remove it" in wrong["message"]
    (lab.root / ".secrets").unlink()
    store()
    assert "unusable_stores" not in lab.ok("secrets")


@pytest.mark.parametrize(("content", "reason"), [
    (b" \n", "is empty"), (b"x" * 70_000, "64 KiB"), (b"\xff", "not text")])
def test_a_value_that_cannot_be_handed_over_is_named(ready, needs, content, reason):
    (ready.root / ".secrets/api-key").write_bytes(content)
    (ready.root / ".secrets/login").write_bytes(content)
    found = needs()
    assert found["api-key"]["problem"] == "invalid" and reason in found["api-key"]["message"]
    assert found["api-key"]["command"] == "flowkit set-secret api-key" and found["api-key"]["store"] == "project"
    assert found["login"]["problem"] == "not_granted"  # Its file is handed over, whatever is in it.
    assert ready.status()["secrets"][0]["problem"] == "invalid"


@pytest.mark.parametrize(("secrets", "code"), [
    ("{api-key: ../x}", "invalid_path"), ("{api-key: /etc/x}", "invalid_path"), ("{nothing: x}", "invalid_instance"),
    ("{api-key: 7}", None), ("[api-key]", None),
])
def test_a_wrong_binding_breaks_the_instance(lab, secrets, code):
    lab.write("a/instance.yaml", f"format: 1\nextension: sample\nsecrets: {secrets}\n")
    assert lab.reason("a") == code if code else lab.reason("a")


@pytest.fixture
def whole(sample):
    """An instance that is the whole project, with a store in it."""
    sample.ok("connect", extension="sample", folder=".")
    sample.write(".secrets/service/key.md", "# fakevalue4711\n")
    sample.write("note.md", "# A note\n")
    return sample, sample.status()["instances"][0]["address"]


def test_the_note_machinery_does_not_see_the_store(whole):
    project, address = whole
    project.ok("register", instance=address, paths=["."])
    assert ".secrets" not in project.read("map.yaml") and "note.md" in project.read("map.yaml")
    for command, args in (("map", {"instance": address}), ("check", {}), ("problems", {}), ("changed", {}),
                          ("search", {"query": "fakevalue4711"}), ("open", {"address": address})):
        shown = json.dumps(project.call(command, human=False, **args))
        assert "service/key" not in shown and "fakevalue4711" not in shown, command
    for path in (".secrets", ".secrets/service/key.md"):
        project.fails("register", "ignored_path", instance=address, paths=[path], force=True)
        assert not project.call("describe", instance=address, note=path, about="x")["ok"]
        assert not project.call("read", instance=address, note=path)["ok"]


def test_a_map_written_by_hand_cannot_reach_the_store(whole):
    project, address = whole
    project.write("map.yaml", "format: 1\nnotes:\n  .secrets/service/key.md: {id: key, edition: 1}\n")
    for command, args in (("read", {"instance": address, "note": "key"}), ("map", {"instance": address}),
                          ("search", {"query": "fakevalue4711"})):
        assert "# fakevalue" not in json.dumps(project.call(command, human=False, **args))


def test_no_configured_path_leads_to_the_store(whole):
    project, _ = whole
    for line in ("rules: {file: .secrets/service/key.md}", "places: {reports: .secrets}"):
        project.write("instance.yaml", f"format: 1\nextension: sample\n{line}\n")
        assert "fakevalue4711" not in json.dumps([project.ok("status"), project.call("open", address="project")])
        assert project.status()["broken"], line
