"""Update native plugins against an isolated checkout and fake host CLIs."""

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from flowkit.adapters.cli import update_plugins
from flowkit.kernel import api


_HOSTS = {
    "codex": ("flowkit-v2", "flowkit-local", ".agents/plugins/marketplace.json"),
    "claude": ("flowkit", "flowkit", ".claude-plugin/marketplace.json"),
}
_VERSION = "2.0.4"
_FAKE_CLI = """\
import json
from pathlib import Path
import shutil
import sys

host = Path(sys.argv[0]).name
state_file = Path.home() / (host + ".json")
state = json.loads(state_file.read_text())
command = sys.argv[1:]
if command == ["plugin", "marketplace", "list", "--json"]:
    print(json.dumps(state["marketplaces"]))
elif command in (["plugin", "list", "--json", "--marketplace", "flowkit-local"],
                  ["plugin", "list", "--json"]):
    if state.get("unreadable"):
        print("not JSON")
    else:
        print(json.dumps(state["plugins"]))
elif command in (["plugin", "add", "flowkit-v2@flowkit-local"],
                  ["plugin", "update", "flowkit@flowkit", "--scope", "user"]):
    with (Path.home() / "commands").open("a") as log:
        log.write(host + "\\n")
    if state.get("fail"):
        raise SystemExit(4)
    if state.get("lose_status"):
        state["unreadable"] = True
    if not state.get("stale"):
        plugins = state["plugins"]["installed"] if host == "codex" else state["plugins"]
        plugin = plugins[0]
        plugin["version"] = "2.0.4"
        cache = Path(state["cache"]) / plugin["version"]
        if not state.get("no_copy"):
            shutil.rmtree(cache, ignore_errors=True)
            shutil.copytree(state["source"], cache)
            if host == "claude":
                plugin["installPath"] = str(cache)
    state_file.write_text(json.dumps(state))
else:
    raise SystemExit(5)
"""


def _git(source: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def machine(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("FLOWKIT_HOME", str(tmp_path / "flowkit-home"))
    monkeypatch.setenv("CODEX_HOME", str(home / ".codex"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home / ".claude"))
    binary = tmp_path / "bin"
    binary.mkdir()
    monkeypatch.setenv("PATH", f"{binary}:/usr/bin:/bin")
    source = tmp_path / "local checkout"
    source.mkdir()
    _git(source, "init", "-q")
    for host, (name, marketplace, market_path) in _HOSTS.items():
        plugin = f"./plugins/{host}"
        location = source / plugin
        executable = binary / host
        executable.write_text(f"#!{sys.executable}\n{_FAKE_CLI}", encoding="utf-8")
        executable.chmod(0o755)
        installed = {"version": "2.0.3", "enabled": True}
        if host == "codex":
            origin = {"sourceType": "local", "source": str(source)}
            installed.update(pluginId=f"{name}@{marketplace}", installed=True, marketplaceSource=origin,
                             source={"source": "local", "path": str(location)})
            market = {"name": marketplace, "root": str(source), "marketplaceSource": origin}
            state = {"plugins": {"installed": [installed], "available": []}, "marketplaces": {"marketplaces": [market]}}
            plugin = {"source": "local", "path": plugin}
        else:
            installed.update(id=f"{name}@{marketplace}", scope="user", readFromFolder=str(location))
            market = {"name": marketplace, "source": "directory", "path": str(source), "installLocation": str(source)}
            state = {"plugins": [installed], "marketplaces": [market]}
        config = home / (".codex" if host == "codex" else ".claude")
        cache = config / "plugins" / "cache" / marketplace / name
        state.update(cache=str(cache), source=str(location))
        _write(home / f"{host}.json", state)
        _write(source / market_path, {"name": marketplace, "plugins": [{"name": name, "source": plugin}]})
        _write(location / f".{host}-plugin/plugin.json", {"name": name, "version": _VERSION})
    _git(source, "add", ".")
    _git(source, "-c", "user.name=FlowKit Test", "-c", "user.email=flowkit@example.org", "commit", "-qm", "plugins")
    return source, _git(source, "rev-parse", "HEAD"), home


@pytest.mark.parametrize("selection,hosts", [("codex", ["codex"]), ("claude", ["claude"]),
                                            ("both", ["codex", "claude"]), ("none", [])])
def test_updates_only_selected_plugins(machine, selection, hosts):
    source, commit, home = machine
    versions = update_plugins.prepare(source, commit, selection)
    assert versions == dict.fromkeys(hosts, _VERSION)
    assert not (home / "commands").exists()
    update_plugins.apply(source, commit, versions)
    if hosts:
        assert (home / "commands").read_text().splitlines() == hosts
    else:
        assert not (home / "commands").exists()


@pytest.mark.parametrize("state_change", ["foreign_marketplace", "remote_marketplace", "disabled",
                                          "different_plugin_source", "project_scope", "missing"])
def test_will_not_change_an_unverified_installation(machine, state_change):
    source, commit, home = machine
    host = "claude" if state_change == "project_scope" else "codex"
    file = home / f"{host}.json"
    state = json.loads(file.read_text())
    if state_change == "project_scope":
        state["plugins"][0]["scope"] = "project"
    else:
        market = state["marketplaces"]["marketplaces"][0]
        installed = state["plugins"]["installed"]
        if state_change == "foreign_marketplace":
            market["root"] = str(home)
        if state_change == "remote_marketplace":
            market["marketplaceSource"]["sourceType"] = "git"
        if state_change == "disabled":
            installed[0]["enabled"] = False
        if state_change == "different_plugin_source":
            installed[0]["source"]["path"] = str(source / "plugins/claude")
        if state_change == "missing":
            installed.clear()
    _write(file, state)
    with pytest.raises(api.KernelError) as error:
        update_plugins.prepare(source, commit, host)
    assert error.value.code == "update_failed"
    assert not (home / "commands").exists()


@pytest.mark.parametrize("change", ["wrong_head", "untracked", "ignored", "hidden_modification", "symlink"])
def test_source_has_to_match_git(machine, change):
    source, commit, home = machine
    plugin = source / "plugins/codex"
    manifest = plugin / ".codex-plugin/plugin.json"
    if change == "wrong_head":
        _git(source, "-c", "user.name=FlowKit Test", "-c", "user.email=flowkit@example.org",
             "commit", "--allow-empty", "-qm", "another revision")
    if change in ("untracked", "ignored"):
        if change == "ignored":
            (source / ".git/info/exclude").write_text("extra.txt\n")
        (plugin / "extra.txt").touch()
    if change == "hidden_modification":
        _git(source, "update-index", "--assume-unchanged", str(manifest))
        manifest.write_text(manifest.read_text() + "\n")
    if change == "symlink":
        copy = home / "manifest.json"
        copy.write_bytes(manifest.read_bytes())
        manifest.unlink()
        manifest.symlink_to(copy)
    with pytest.raises(api.KernelError) as error:
        update_plugins.prepare(source, commit, "codex")
    assert error.value.code == "update_failed"
    assert not (home / "commands").exists()


@pytest.mark.parametrize("failure,reported",
                         [("fail", "exited with code 4"), ("stale", "reports '2.0.3'"),
                          ("lose_status", "could not be verified"), ("new_source", "Clean claude plugin"),
                          ("new_marketplace", "Point claude marketplace")])
def test_apply_reports_partial_success_and_rechecks_before_mutation(machine, failure, reported):
    source, commit, home = machine
    versions = update_plugins.prepare(source, commit, "both")
    file = home / "claude.json"
    state = json.loads(file.read_text())
    expected_commands = ["codex", "claude"]
    if failure == "new_source":
        (source / "plugins/claude/extra-file").touch()
        expected_commands = ["codex"]
    elif failure == "new_marketplace":
        state["marketplaces"][0]["source"] = "github"
        expected_commands = ["codex"]
    else:
        state[failure] = True
    _write(file, state)
    with pytest.raises(api.KernelError) as error:
        update_plugins.apply(source, commit, versions)
    assert error.value.code == "update_failed"
    assert error.value.details["updated"] == {"codex": _VERSION}
    assert reported in error.value.details["failed"]["claude"]
    assert (home / "commands").read_text().splitlines() == expected_commands



@pytest.mark.parametrize("host", ["codex", "claude"])
def test_same_version_requires_the_selected_files_in_the_installed_copy(machine, host):
    source, commit, home = machine
    state_file = home / f"{host}.json"
    state = json.loads(state_file.read_text())
    cache = Path(state["cache"]) / _VERSION
    shutil.copytree(source / "plugins" / host, cache)
    plugin = state["plugins"]["installed"][0] if host == "codex" else state["plugins"][0]
    plugin["version"] = _VERSION
    if host == "claude":
        plugin["installPath"] = str(cache)
    state["no_copy"] = True
    _write(state_file, state)
    versions = update_plugins.prepare(source, commit, host)
    update_plugins.apply(source, commit, versions)

    manifest = cache / f".{host}-plugin/plugin.json"
    manifest.write_text(manifest.read_text() + "\n")
    with pytest.raises(api.KernelError) as error:
        update_plugins.apply(source, commit, versions)
    assert error.value.details["updated"] == {}
    assert "files differ" in error.value.details["failed"][host]


@pytest.mark.parametrize("host", ["codex", "claude"])
def test_unknown_copy_location_requires_a_change_in_reported_version(machine, host):
    source, commit, home = machine
    state_file = home / f"{host}.json"
    state = json.loads(state_file.read_text())
    state["no_copy"] = True
    _write(state_file, state)
    versions = update_plugins.prepare(source, commit, host)
    update_plugins.apply(source, commit, versions)

    with pytest.raises(api.KernelError) as error:
        update_plugins.apply(source, commit, versions)
    assert "installed copy is unavailable" in error.value.details["failed"][host]
