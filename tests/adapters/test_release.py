"""Version checks and updates in a disposable copy of the source checkout."""

import os
from pathlib import Path
import re
import runpy
import shutil
import stat
import subprocess
import sys

import pytest

from adapter_support import REPOSITORY


SCRIPT = "scripts/release.py"
PROGRAM = (
    "pyproject.toml", "uv.lock", "flowkit/__init__.py",
    "docs/scenarios/install-program.md", "docs/scenarios/upgrade-flowkit.md",
)
PLUGINS = (
    "plugins/claude/.claude-plugin/plugin.json", "plugins/claude/.mcp.json", "plugins/claude/scripts/launch.sh",
    "plugins/codex/.codex-plugin/plugin.json", "plugins/codex/.mcp.json", "plugins/codex/hooks/hooks.json",
)
PROGRAM_VERSION = "31.45.79"
PLUGIN_VERSION = "31.45.81"


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """Copy the sources read by the release script."""
    root = tmp_path / "source checkout"
    for name in (SCRIPT, *PROGRAM, *PLUGINS):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPOSITORY / name, path)
    return root


def _release(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(root / SCRIPT), *args], cwd=root.parent,
                          capture_output=True, text=True, timeout=15)


def _snapshot(root: Path, names: tuple[str, ...] = (*PROGRAM, *PLUGINS)) -> dict[str, tuple[bytes, int]]:
    return {name: ((root / name).read_bytes(), stat.S_IMODE((root / name).stat().st_mode)) for name in names}


def test_the_source_checkout_has_consistent_versions() -> None:
    result = _release(REPOSITORY, "--check")
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("FlowKit: ")
    assert "\nPlugins (Claude Code and Codex): " in result.stdout


def test_preview_does_not_change_the_checkout(checkout: Path) -> None:
    before = _snapshot(checkout)
    result = _release(checkout, "--flowkit", PROGRAM_VERSION, "--plugins", PLUGIN_VERSION)
    assert result.returncode == 0, result.stderr
    assert f" -> {PROGRAM_VERSION}" in result.stdout
    assert f" -> {PLUGIN_VERSION}" in result.stdout
    assert "Preview only" in result.stdout
    assert all(name in result.stdout for name in before)
    assert _snapshot(checkout) == before


def test_apply_can_change_each_group_independently(checkout: Path) -> None:
    check = _release(checkout)
    assert check.returncode == 0, check.stderr
    current_program = check.stdout.splitlines()[0].removeprefix("FlowKit: ")
    project = checkout / "pyproject.toml"
    extra_table = f'\n[tool.release-example]\nversion = "{current_program}"\n'.encode()
    project.write_bytes(project.read_bytes() + extra_table)
    lock = checkout / "uv.lock"
    external = (f'\n[[package]]\nname = "other"\nversion = "{current_program}"\n'
                'source = { registry = "https://example.com/simple" }\n').encode()
    lock.write_bytes(lock.read_bytes() + external)
    launcher = checkout / "plugins/claude/scripts/launch.sh"
    launcher.write_bytes(launcher.read_bytes().replace(b"\n", b"\r\n") + b"# Keep this comment.\r\n")
    launcher.chmod(0o751)
    initial = _snapshot(checkout)

    applied = _release(checkout, "--apply", "--flowkit", PROGRAM_VERSION)
    assert applied.returncode == 0, applied.stderr
    assert _snapshot(checkout, PLUGINS) == {name: initial[name] for name in PLUGINS}
    for name in PROGRAM:
        data, mode = _snapshot(checkout, (name,))[name]
        assert PROGRAM_VERSION.encode() in data
        assert mode == initial[name][1]
    assert project.read_bytes().endswith(extra_table)
    assert lock.read_bytes().endswith(external)

    program_after = _snapshot(checkout, PROGRAM)
    applied = _release(checkout, "--apply", "--plugins", PLUGIN_VERSION)
    assert applied.returncode == 0, applied.stderr
    assert _snapshot(checkout, PROGRAM) == program_after
    for name in PLUGINS:
        data, mode = _snapshot(checkout, (name,))[name]
        assert data.count(PLUGIN_VERSION.encode()) == (2 if name.endswith("hooks.json") else 1)
        assert mode == initial[name][1]
    assert b"# Keep this comment.\r\n" in launcher.read_bytes()
    assert b"\n" not in launcher.read_bytes().replace(b"\r\n", b"")
    assert _release(checkout, "--check").stdout.splitlines() == [
        f"FlowKit: {PROGRAM_VERSION}", f"Plugins (Claude Code and Codex): {PLUGIN_VERSION}",
    ]

    updated = _snapshot(checkout)
    unchanged = _release(checkout, "--flowkit", PROGRAM_VERSION, "--plugins", PLUGIN_VERSION, "--apply")
    assert unchanged.returncode == 0, unchanged.stderr
    assert _snapshot(checkout) == updated


@pytest.mark.parametrize("arguments", [
    ("--plugins", "1.01.2", "--apply"),
    ("--flowkit", "1.2", "--apply"),
    ("--flowkit", "1.2.3rc1", "--apply"),
    ("--apply",),
    ("--check", "--flowkit", PROGRAM_VERSION),
])
def test_bad_arguments_are_refused(checkout: Path, arguments: tuple[str, ...]) -> None:
    before = _snapshot(checkout)
    assert _release(checkout, *arguments).returncode == 2
    assert _snapshot(checkout) == before


@pytest.mark.parametrize("replacement", ['"31.45.83"', 'null'])
def test_bad_existing_versions_are_reported_before_any_write(checkout: Path, replacement: str) -> None:
    relative = "plugins/codex/.mcp.json"
    manifest = checkout / relative
    content = re.sub(r'("FLOWKIT_PLUGIN_VERSION": )"[^"]+"', rf'\g<1>{replacement}', manifest.read_text())
    manifest.write_text(content)
    before = _snapshot(checkout)
    for arguments in [("--check",), ("--apply", "--flowkit", PROGRAM_VERSION, "--plugins", PLUGIN_VERSION)]:
        result = _release(checkout, *arguments)
        assert (result.returncode, relative in result.stderr) == (1, True)
        assert _snapshot(checkout) == before


def test_a_failed_file_replacement_restores_the_originals(checkout: Path, monkeypatch, capsys) -> None:
    before = _snapshot(checkout)
    replace = os.replace

    def fail(source: Path, destination: Path) -> None:
        if source.name == "updated" and destination == checkout / "flowkit/__init__.py":
            raise OSError("the file could not be replaced")
        replace(source, destination)

    monkeypatch.setattr(os, "replace", fail)
    monkeypatch.setattr(sys, "argv", [str(checkout / SCRIPT), "--flowkit", PROGRAM_VERSION, "--apply"])
    with pytest.raises(SystemExit) as exited:
        runpy.run_path(str(checkout / SCRIPT), run_name="__main__")
    assert exited.value.code == 1
    assert "the file could not be replaced" in capsys.readouterr().err
    assert _snapshot(checkout) == before
    assert not list(checkout.rglob(".release-*"))
