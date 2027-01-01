"""Where secrets lie, how they are stored and what is refused."""

import os

import pytest

from flowkit.kernel import api
from flowkit.kernel.errors import KernelError
from flowkit.kernel.secrets.stores import Stores


@pytest.fixture
def stores(tmp_path):
    for name in ("p/.secrets", "u"):
        (tmp_path / name).mkdir(parents=True)
    return Stores(tmp_path / "p", tmp_path / "u"), tmp_path / "p/.secrets", tmp_path / "u"


def reason(action, *args):
    with pytest.raises(KernelError) as caught:
        action(*args)
    return caught.value.code


def test_the_project_comes_before_the_user(stores):
    where, project, user = stores
    (user / "key").write_text("of the user")
    assert where.find("key").place == "user" and where.find("other") is None
    (project / "key").write_text(" of the project\n")
    assert (where.find("key").place, where.find("key").value()) == ("project", "of the project")


@pytest.mark.parametrize("name", ["../key", "/etc/passwd", "a/../../key", "a//b", "./key", ".", "a\\b", "", "a/"])
def test_a_name_stays_in_the_store(stores, name):
    assert reason(stores[0].find, name) == "invalid_path"
    assert reason(stores[0].destination, "project", name) == "invalid_path"


def test_links_may_not_leave_the_store(stores, tmp_path):
    where, project, user = stores
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside/key").write_text("x")
    (project / "file").symlink_to(tmp_path / "outside/key")
    (project / "folder").symlink_to(tmp_path / "outside")
    (project / "real").write_text("y")
    (project / "alias").symlink_to("real")
    (user / "file").write_text("the user has one too, and it does not take over")
    assert reason(where.find, "file") == reason(where.find, "folder/key") == "invalid_secret"
    assert where.find("alias").value() == "y"
    assert where.names("project") == ["alias", "real"]


def test_a_store_is_a_folder_and_no_link(tmp_path):
    (tmp_path / "p").mkdir()
    (tmp_path / "elsewhere").mkdir(exist_ok=True)
    (tmp_path / "p/.secrets").symlink_to(tmp_path / "elsewhere")
    where = Stores(tmp_path / "p", tmp_path / "none")
    assert reason(where.find, "key") == reason(where.names, "project") == "invalid_secret"
    assert reason(where.destination, "project", "key") == "invalid_secret"
    assert where.names("user") == []


@pytest.mark.parametrize("content", [b"", b" \n", b"\xff\xfe\x00", b"a\0b", b"x" * 70000])
def test_what_cannot_be_a_value(stores, content):
    where, project, _ = stores
    (project / "key").write_bytes(content)
    with pytest.raises(KernelError) as caught:
        where.find("key").value()
    assert caught.value.code == "invalid_secret" and "flowkit set-secret key" in caught.value.message


def test_names_are_files_of_any_depth(stores):
    where, project, _ = stores
    (project / "glab").mkdir()
    for name in ("glab/config.yml", "key", ".gitignore", ".gitkeep"):
        (project / name).write_text("x")
    assert where.names("project") == ["glab/config.yml", "key"] and where.find("glab") is None


@pytest.mark.parametrize("name", [".gitignore", "service/.gitkeep"])
def test_a_file_about_the_store_is_not_replaced_by_a_secret(project, tmp_path, name):
    kept = project.write(f".secrets/{name}", "*\n")
    (tmp_path / "elsewhere/typed").write_text("fake")
    project.fails("set-secret", "invalid_path", name=name, from_file="typed")
    assert kept.read_text() == "*\n"


def test_a_typed_value_is_stored_for_the_user_alone(project):
    prompts = []
    result = api.dispatch("set-secret", {"name": "service/key"}, human=True, root=project.root,
                          confirm=lambda text: True, enter=lambda prompt: prompts.append(prompt) or " fake-1 \n")
    file = project.root / ".secrets/service/key"
    assert result == {"ok": True, "secret": "service/key", "store": "project", "path": str(file), "replaced": False}
    assert file.read_text() == "fake-1" and file.stat().st_mode & 0o777 == 0o600
    assert prompts == ["Value of service/key: "]
    assert (project.root / ".secrets").stat().st_mode & 0o777 == 0o700
    assert project.read(".gitignore").splitlines().count(".secrets/") == 1


def test_a_refused_value_changes_nothing(project):
    def answer(**how):
        return api.dispatch("set-secret", {"name": "key"}, human=True, root=project.root, **how)["error"]["code"]
    assert answer() == "human_required"
    assert answer(enter=lambda prompt: "  ") == "invalid_value"
    assert answer(confirm=lambda text: False, enter=lambda prompt: pytest.fail("asked too early")) == "not_confirmed"
    assert not (project.root / ".secrets").exists() and not (project.root / ".gitignore").exists()


def test_a_file_is_copied_as_it_is_and_the_mode_is_narrowed(project, tmp_path):
    (tmp_path / "elsewhere/key.pem").write_bytes(b"\x00binary\n")
    (project.root / ".secrets").mkdir(mode=0o755)
    old = project.write(".secrets/key.pem", "old")
    os.chmod(old, 0o644)
    # A relative path starts in the current folder, which is elsewhere.
    assert project.ok("set-secret", name="key.pem", from_file="key.pem")["replaced"] is True
    assert old.read_bytes() == b"\x00binary\n" and old.stat().st_mode & 0o777 == 0o600
    # The folder was there before, so whether git follows it is not touched.
    assert not (project.root / ".gitignore").exists()
    project.fails("set-secret", "missing_file", name="x", from_file="none")
    project.fails("set-secret", "invalid_path", name="../x", from_file="key.pem")


def test_the_user_store_needs_no_project(tmp_path, flowkit_home):
    (tmp_path / "elsewhere/typed").write_text("fake")
    done = api.dispatch("set-secret", {"name": "key", "from_file": "typed", "user": True}, human=True)
    assert done["ok"] and done["path"] == str(flowkit_home / "config/secrets/key")
    assert (flowkit_home / "config/secrets/key").stat().st_mode & 0o777 == 0o600
    missing = api.dispatch("set-secret", {"name": "key", "from_file": "typed"}, human=True)
    assert missing["error"]["code"] == "project_not_found" and "--user" in missing["error"]["message"]
