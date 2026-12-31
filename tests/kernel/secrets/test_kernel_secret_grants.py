"""What a person allows, and when it ends."""

import shutil

import pytest
from kernel_secrets import FILES, MANIFEST, OPERATIONS


def upgrade(lab, make_extension, **changes):
    lab.ok("install", source=str(make_extension("next", files=FILES, **{**MANIFEST, **changes}, version="1.1.0")))
    lab.ok("upgrade", extension="sample", to="1.1.0")


def test_a_grant_is_shown_and_taken_back(ready, needs):
    need = needs()["api-key"]
    assert need == {"instance": "a", "need": "api-key", "description": "Key of the service", "as": "value",
                    "required": True, "secret": "api-key", "store": "project", "granted": True, "operations": ["use"]}
    assert needs("b")["api-key"]["granted"] is False
    assert ready.ok("revoke-secret", instance="a", need="api-key")["changed"] is True
    assert ready.ok("revoke-secret", instance="a", need="api-key")["changed"] is False
    assert needs()["api-key"]["problem"] == "not_granted"


def test_another_name_ends_the_grant(ready, use, store, bind, needs):
    store("second")
    bind(api_key="second")
    refused = use()["error"]
    assert refused["code"] == "secret_not_granted" and "allowed before" in refused["message"]
    bind(api_key="api-key")
    assert use()["ok"], "the same terms are the ones a person agreed to"


def test_another_store_ends_the_grant(lab, use, store):
    store(user=True)
    lab.ok("allow-secret", instance="a", need="api-key")
    assert use()["ok"]
    store()
    assert use()["error"]["code"] == "secret_not_granted"


def test_new_content_keeps_the_grant(ready, use, store):
    store(value="fake-rotated")
    assert use()["ok"]


def test_a_new_version_with_the_same_operations_keeps_the_grant(ready, make_extension, use):
    upgrade(ready, make_extension)
    assert use()["ok"]


@pytest.mark.parametrize("operations", [
    {**OPERATIONS, "plain": {**OPERATIONS["plain"], "secrets": ["api-key"]}},
    {"plain": OPERATIONS["plain"], "use": {**OPERATIONS["use"], "secrets": ["login"]},
     "third": {**OPERATIONS["plain"], "secrets": ["api-key"]}},
])
def test_a_new_version_with_other_operations_asks_again(ready, make_extension, needs, operations):
    upgrade(ready, make_extension, operations=operations)
    assert needs()["api-key"]["problem"] == "not_granted"


def test_another_extension_ends_the_grant(ready, make_extension, needs):
    ready.ok("install", source=str(make_extension("other-src", files=FILES, **MANIFEST, id="other")))
    ready.ok("disconnect", address="a")
    (ready.root / "a/instance.yaml").unlink()
    ready.ok("connect", extension="other", folder="a")
    assert needs()["api-key"]["problem"] == "not_granted"


def test_a_working_folder_is_not_the_installed_extension(ready, make_extension, needs):
    folders = [make_extension(name, files=FILES, **MANIFEST) for name in ("working", "working-2")]
    for folder in folders:
        ready.ok("approve", path=str(folder))
        ready.write("flowkit.yaml", f"format: 2\nextensions: {{sample: {{path: {folder}}}}}\ninstances: [a, b]\n")
        assert needs()["api-key"]["problem"] == "not_granted"
        ready.ok("allow-secret", instance="a", need="api-key")
        assert needs()["api-key"]["granted"] is True


def test_a_grant_belongs_to_one_project_folder(ready, needs, tmp_path):
    ready.root.rename(tmp_path / "moved")
    (tmp_path / "moved").rename(ready.root)
    assert needs()["api-key"]["granted"] is True, "the very same folder"
    ready.root.rename(tmp_path / "old")
    shutil.copytree(tmp_path / "old", ready.root)
    ready.ok("allow")
    assert needs()["api-key"]["granted"] is False


def test_what_cannot_be_allowed(lab, make_extension):
    lab.fails("allow-secret", "secret_missing", instance="a", need="api-key")
    assert lab.fails("allow-secret", "unknown_secret", instance="a", need="none")["details"]["known"] == [
        "api-key", "login"]
    lab.fails("allow-secret", "unknown_instance", instance="x", need="api-key")
    lab.ok("revoke")
    lab.fails("allow-secret", "project_not_approved", instance="a", need="api-key")
    lab.fails("secrets", "project_not_approved")


def test_a_grant_of_a_broken_instance_can_be_taken_back(ready):
    ready.write("a/instance.yaml", "format: 1\nextension: nothing\n")
    assert ready.reason("a")
    assert ready.ok("revoke-secret", instance="a", need="api-key")["changed"] is True
