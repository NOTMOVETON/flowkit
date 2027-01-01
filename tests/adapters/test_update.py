"""Use an isolated uv tool, a local Git repository and a tiny offline wheel builder."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
import os
from pathlib import Path
import shutil
import subprocess
import sys
from threading import Event

import pytest

from flowkit.adapters.cli import main, update
from flowkit.kernel import api


_PROJECT = """\
[build-system]
requires = []
build-backend = "backend"
backend-path = ["."]

[project]
name = "flowkit"
version = "{version}"

[project.scripts]
flowkit = "flowkit.adapters.cli:main"

[project.optional-dependencies]
semantic = ["unused; python_version < '2'"]
"""

_BACKEND = r'''
from pathlib import Path
from zipfile import ZipFile

def build_wheel(wheel_directory, *args, **kwargs):
    version = Path("pyproject.toml").read_text().split('version = "')[1].split('"')[0]
    name = f"flowkit-{version}-py3-none-any.whl"
    with ZipFile(Path(wheel_directory) / name, "w") as w:
        w.writestr("flowkit/adapters/cli.py", f'def main(): print("FlowKit {version}")')
        for module in ("numpy", "onnxruntime", "tokenizers"):
            w.writestr(module + ".py", "")
        d = f"flowkit-{version}.dist-info/"
        w.writestr(d+"METADATA", f"Metadata-Version: 2.3\nName: flowkit\nVersion: {version}\nProvides-Extra: semantic\n")
        w.writestr(d+"WHEEL", "Wheel-Version: 1.0\nGenerator: example\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        w.writestr(d+"entry_points.txt", "[console_scripts]\nflowkit = flowkit.adapters.cli:main\n")
        w.writestr(d+"RECORD", "".join(f"{n},,\n" for n in w.namelist()))
    return name
'''


def _git(source, *args):
    return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()


def _commit(source, version):
    (source / "pyproject.toml").write_text(_PROJECT.format(version=version))
    _git(source, "add", "backend.py", "pyproject.toml")
    _git(source, "-c", "user.name=FlowKit", "-c", "user.email=test@example.org", "commit", "-qm", version)
    return _git(source, "rev-parse", "HEAD")


@pytest.fixture
def installed(tmp_path, monkeypatch, request):
    uv = shutil.which("uv")
    if not uv:
        pytest.skip("This installation test needs uv")
    for name in tuple(os.environ):
        if name.startswith(("UV_", "GIT_", "XDG_")):
            monkeypatch.delenv(name)
    home = Path.home()
    home.mkdir(exist_ok=True)
    (home / ".local/bin").mkdir(parents=True)
    (home / ".local/bin/uv").symlink_to(uv)
    env = {"UV_OFFLINE": "1", "UV_NO_INDEX": "1", "UV_PYTHON_DOWNLOADS": "never",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file",
           "PATH": f"{home}/.local/bin:/usr/bin:/bin"}
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    source = tmp_path / "owner's FlowKit clone"
    source.mkdir()
    _git(source, "init", "-q")
    (source / "backend.py").write_text(_BACKEND)
    _commit(source, "1.0.0")
    _git(source, "tag", "first")
    package = str(source) + ("[semantic]" if getattr(request, "param", False) else "")
    subprocess.run([uv, "tool", "install", "--python", ">=3.10", package], check=True)
    tool = home / ".local/share/uv/tools/flowkit"
    monkeypatch.setattr(sys, "prefix", str(tool))
    monkeypatch.setattr(sys, "executable", str(tool / "bin/python"))
    _commit(source, "1.0.1")
    return source


def _call(confirm=lambda text: True, **args):
    return api.dispatch("update", args, human=True, setup=update.setup, confirm=confirm)


@pytest.mark.parametrize("installed", [False, True], indirect=True)
def test_replace_then_roll_back_one_commit_without_switching_branches(installed):
    source = installed
    head = _git(source, "rev-parse", "HEAD")
    first = _git(source, "rev-parse", "first")
    (source / "pyproject.toml").write_text("unfinished local edit")
    before = update._installed()
    checked = _call(check=True, confirm=lambda _: pytest.fail("A check cannot ask to install"))
    assert checked == {"ok": True, "status": "checked", "program": str(before.program), "from": "1.0.0",
                       "to": "1.0.1", "source": source.as_uri(), "commit": head, "previous_commit": None,
                       "semantic": before.semantic, "plugins": {}}
    assert _call(confirm=lambda _: False)["error"]["code"] == "not_confirmed"
    assert update._installed() == before
    shown = []
    assert _call(confirm=lambda text: shown.append(text) or True) == {**checked, "status": "updated"}
    assert head in shown[0] and source.as_uri() in shown[0]
    result = _call(to="first")
    assert result["commit"] == first and result["previous_commit"] == head and result["to"] == "1.0.0"
    assert result["semantic"] == before.semantic and update._installed().semantic == before.semantic
    assert _git(source, "rev-parse", "HEAD") == head
    assert (source / "pyproject.toml").read_text() == "unfinished local edit"


def test_latest_pins_the_head_seen_before_confirmation(installed, monkeypatch):
    monkeypatch.setattr(update, "_OFFICIAL", installed.as_uri())
    head = _git(installed, "rev-parse", "HEAD")
    result = _call(latest=True, confirm=lambda _: bool(_commit(installed, "1.0.2")))
    assert result["status"] == "updated" and update._installed().commit == head


def test_invalid_requests_preserve_the_old_program(installed, tmp_path, monkeypatch):
    before = update._installed()
    assert _call(latest=True, to="first")["error"]["code"] == "invalid_request"
    for args in ({"source": str(tmp_path)}, {"to": "--help"}, {"to": "missing"}, {"plugins": "both"}):
        assert _call(**args)["error"]["code"] == "update_failed"
    assert update._installed() == before
    other = tmp_path / "flowkit"
    other.write_text("#!/bin/sh\nexit 1\n")
    other.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    assert _call()["error"]["code"] == "update_failed"
    assert other.read_text().endswith("exit 1\n")


def test_only_the_person_at_the_cli_can_apply(monkeypatch, capsys):
    assert api.dispatch("update", {}, human=True)["error"]["code"] == "update_failed"
    monkeypatch.setattr(update, "_installed", lambda: pytest.fail("Must check for a person first"))
    assert main(["update", "--check"]) == 1
    assert "human_required" in capsys.readouterr().err


def test_only_known_plugin_choices_are_accepted():
    result = api.dispatch("update", {"plugins": "other"}, human=True, setup=update.setup)
    assert result["error"]["code"] == "schema_validation"


def test_recheck_before_replacing_the_program(installed, monkeypatch):
    before = update._installed()

    def changed(source, commit, selected):
        raise api.KernelError("update_failed", "The source has changed.")

    def consent(text):
        monkeypatch.setattr(update.update_plugins, "prepare", changed)
        return True

    monkeypatch.setattr(update.update_plugins, "prepare", lambda *args: {"codex": "1.0.1"})
    assert _call(plugins="codex", confirm=consent)["error"]["code"] == "update_failed"
    assert update._installed() == before



def test_rechecks_the_plan_after_waiting_for_another_update(installed, monkeypatch):
    old = current = update._installed()
    lock = update._update_lock
    waiting = Event()

    @contextmanager
    def waiting_for_lock(tool):
        waiting.set()
        with lock(tool):
            yield

    monkeypatch.setattr(update, "_update_lock", waiting_for_lock)
    monkeypatch.setattr(update, "_installed", lambda: current)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with lock(old.tool):
            result = pool.submit(_call)
            assert waiting.wait(timeout=5)
            current = replace(old, version="1.0.2")
        error = result.result(timeout=5)["error"]
    assert error["code"] == "update_failed" and "installation changed" in error["message"]

def test_plugin_failure_names_the_program_already_in_place(installed, monkeypatch):
    def fail(source, commit, versions):
        raise api.KernelError("update_failed", "Check Codex.", updated={}, failed={"codex": "unavailable"})

    monkeypatch.setattr(update.update_plugins, "prepare", lambda *args: {"codex": "1.0.1"})
    monkeypatch.setattr(update.update_plugins, "apply", fail)
    error = _call(plugins="codex")["error"]
    assert error["code"] == "update_failed" and "FlowKit 1.0.1 is installed" in error["message"]
    assert error["details"]["failed"] == {"codex": "unavailable"}
    assert error["details"]["commit"] == update._installed().commit


def test_failed_verification_stops_before_plugin_changes(installed, monkeypatch):
    run = update._run

    def stale_version(*command, hint):
        if command[1:] == ("--version",):
            return "FlowKit 1.0.0"
        return run(*command, hint=hint)

    monkeypatch.setattr(update, "_run", stale_version)
    monkeypatch.setattr(update.update_plugins, "prepare", lambda *args: {"codex": "1.0.1"})
    monkeypatch.setattr(update.update_plugins, "apply", lambda *args: pytest.fail("No plugins before verification"))
    error = _call(plugins="codex")["error"]
    assert error["code"] == "update_failed" and "verification failed" in error["message"]


def test_receipt_must_still_belong_to_the_installation(installed):
    receipt = Path(sys.prefix) / "uv-receipt.toml"
    original = receipt.read_text()
    receipt.write_text(original.replace(str(installed), str(installed.parent)))
    assert _call()["error"]["code"] == "update_failed"
    assert receipt.read_text() == original.replace(str(installed), str(installed.parent))


@pytest.mark.parametrize("installed", [True], indirect=True)
def test_refuse_to_drop_semantic_packages(installed):
    manifest = installed / "pyproject.toml"
    manifest.write_text(manifest.read_text().partition("[project.optional-dependencies]")[0])
    _git(installed, "-c", "user.name=FlowKit", "-c", "user.email=test@example.org", "commit", "-qam", "no extra")
    before = update._installed()
    error = _call()["error"]
    assert error["code"] == "update_failed" and "semantic" in error["message"]
    assert update._installed() == before
