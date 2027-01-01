"""The plugin files and the install script."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import pytest
import yaml

from adapter_support import REPOSITORY
from flowkit.adapters.claude.host import TOOL_PREFIX
from flowkit.adapters.cli.parser import build_parser

CLAUDE, CODEX = REPOSITORY / "plugins/claude", REPOSITORY / "plugins/codex"
INSTALL = REPOSITORY / "scripts/install.sh"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def handlers(plugin: Path):
    for event, groups in load(plugin / "hooks/hooks.json")["hooks"].items():
        for group in groups:
            for handler in group["hooks"]:
                yield event, group.get("matcher"), handler


def test_claude_marketplace_and_manifest():
    marketplace = load(REPOSITORY / ".claude-plugin/marketplace.json")
    manifest = load(CLAUDE / ".claude-plugin/plugin.json")
    entry, = marketplace["plugins"]
    assert marketplace["owner"]["name"] and entry["name"] == manifest["name"] == "flowkit"
    assert (REPOSITORY / entry["source"]).resolve() == CLAUDE


def test_codex_marketplace_and_manifest():
    entry, = load(REPOSITORY / ".agents/plugins/marketplace.json")["plugins"]
    manifest = load(CODEX / "plugin.json")
    assert entry["name"] == manifest["name"]
    assert (REPOSITORY / entry["source"]["path"]).resolve() == CODEX
    assert (CODEX / manifest["extensions"]["com.openai"]["hooks"]).is_file()


def test_every_hook_and_server_starts_the_launcher():
    parser, _ = build_parser()
    commands = []
    for _, _, handler in handlers(CLAUDE):
        commands.append((CLAUDE, handler["command"].replace("${CLAUDE_PLUGIN_ROOT}", str(CLAUDE)), handler["args"]))
    for _, _, handler in handlers(CODEX):
        quoted, *args = handler["command"].split(" ")
        commands.append((CODEX, quoted.strip('"').replace("${PLUGIN_ROOT}", str(CODEX)), args))
    server = load(CLAUDE / ".mcp.json")["mcpServers"]["flowkit"]
    commands.append((CLAUDE, server["command"].replace("${CLAUDE_PLUGIN_ROOT}", str(CLAUDE)), server["args"]))
    server = load(CODEX / "mcp.json")["mcpServers"]["flowkit"]
    commands.append((CODEX, str(CODEX / server["command"]), server["args"]))
    for plugin, program, args in commands:
        assert Path(program).resolve() == plugin / "scripts/launch.sh" and os.access(program, os.X_OK)
        assert parser.parse_args(args).host == plugin.name


def test_hook_events_and_matchers():
    found = {(event, matcher) for event, matcher, _ in handlers(CLAUDE)}
    assert found == {("SessionStart", None), ("SubagentStart", None), ("PreToolUse", f"{TOOL_PREFIX}.*"),
                     ("PreToolUse", "Edit|Write|NotebookEdit"),
                     ("PostToolUse", "Edit|Write|NotebookEdit"), ("FileChanged", None)}
    waking = [handler for _, _, handler in handlers(CLAUDE) if handler.get("asyncRewake")]
    assert [handler["args"] for handler in waking] == [["hook", "claude", "wake"]]
    assert {event for event, _, _ in handlers(CODEX)} == {"SessionStart", "SubagentStart", "PreToolUse", "PostToolUse"}
    matchers = [matcher for event, matcher, _ in handlers(CODEX) if event in ("PreToolUse", "PostToolUse")]
    assert len(matchers) == 2
    for matcher in matchers:
        assert re.search(matcher, "apply_patch") and not re.search(matcher, "Bash")


def test_both_plugins_carry_the_same_skill():
    text = (CLAUDE / "skills/flowkit/SKILL.md").read_text(encoding="utf-8")
    assert text == (CODEX / "skills/flowkit/SKILL.md").read_text(encoding="utf-8")
    assert (CLAUDE / "scripts/launch.sh").read_bytes() == (CODEX / "scripts/launch.sh").read_bytes()
    _, front, body = text.split("---\n", 2)
    assert set(yaml.safe_load(front)) == {"name", "description"} and yaml.safe_load(front)["name"] == "flowkit"
    assert len(body.splitlines()) < 40
    for plugin in (CLAUDE, CODEX):
        assert [path.parent.name for path in plugin.glob("skills/*/SKILL.md")] == ["flowkit"]


def program(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return path


def run(command, *args, path: Path, **environ):
    return subprocess.run([str(command), *args], capture_output=True, text=True, timeout=30,
                          env={"PATH": f"{path}:/usr/bin:/bin", "HOME": os.environ["HOME"], **environ})


@pytest.mark.parametrize("plugin", [CLAUDE, CODEX], ids=lambda path: path.name)
def test_the_launcher_finds_the_program(plugin, tmp_path):
    launcher, bin_dir = plugin / "scripts/launch.sh", tmp_path / "bin"
    bin_dir.mkdir()
    missing = run(launcher, "mcp", path=bin_dir)
    assert missing.returncode == 1 and "was not found: flowkit" in missing.stderr
    program(bin_dir / "flowkit", 'echo "path $*"')
    assert run(launcher, "hook", "x y", path=bin_dir).stdout == "path hook x y\n"
    other = program(tmp_path / "with space/fk", 'echo "own $#"; exit 2')
    done = run(launcher, "hook", "x y", path=bin_dir, FLOWKIT_BIN=str(other))
    assert (done.stdout, done.returncode) == ("own 2\n", 2)


@pytest.fixture
def machine(tmp_path):
    """A folder of programs with a uv that only writes down how it was called."""
    bin_dir, tools, log = tmp_path / "bin", tmp_path / "tools", tmp_path / "log"
    program(bin_dir / "uv", f"""
if [ "$1 $2" = "tool dir" ]; then echo "{tools}"; exit 0; fi
printf '%s\\n' "$*" >> "{log}"
mkdir -p "{tools}"; printf '#!/bin/sh\\nexit 0\\n' > "{tools}/flowkit"; chmod +x "{tools}/flowkit" """)
    for name in ("codex", "claude"):
        program(bin_dir / name, f'echo "{name} was run" >> "{log}"')
    log.write_text("")
    return bin_dir, tools, log


def test_install_help(tmp_path):
    done = run(INSTALL, "--help", path=tmp_path)
    assert done.returncode == 0 and "--force" in done.stdout
    assert run(INSTALL, "--unknown", path=tmp_path).returncode == 2


def test_install_with_search_by_meaning(machine):
    bin_dir, _, log = machine
    done = run(INSTALL, "--semantic", path=bin_dir)
    assert done.returncode == 0, done.stderr
    assert log.read_text() == f"tool install --python >=3.10 {REPOSITORY}[semantic]\n"
    assert done.stdout.rstrip().endswith("flowkit fetch-model")
    log.write_text("")
    done = run(INSTALL, "--force", "--git", "v1", "--semantic", path=bin_dir)
    assert "flowkit[semantic] @ git+https://github.com/NOTMOVETON/flowkit.git@v1" in log.read_text()


def test_install_from_the_checkout(machine):
    bin_dir, tools, log = machine
    done = run(INSTALL, path=bin_dir)
    assert done.returncode == 0, done.stderr
    assert log.read_text() == f"tool install --python >=3.10 {REPOSITORY}\n"
    for line in (f"codex plugin marketplace add '{REPOSITORY}'", "codex plugin add flowkit-v2@flowkit-local",
                 f"claude plugin marketplace add '{REPOSITORY}'", "claude plugin install flowkit@flowkit"):
        assert line in done.stdout
    assert str(tools / "flowkit") in done.stdout


def test_install_prints_usable_commands_for_a_checkout_with_quotes(machine, tmp_path):
    bin_dir, _, _ = machine
    checkout = tmp_path / "it's a \"local checkout\""
    (checkout / "plugins/claude").mkdir(parents=True)
    (checkout / "pyproject.toml").touch()
    installer = checkout / "scripts/install.sh"
    installer.parent.mkdir()
    shutil.copy2(INSTALL, installer)

    done = run(installer, path=bin_dir)
    assert done.returncode == 0, done.stderr
    for name in ("codex", "claude"):
        program(bin_dir / name, 'printf "%s\\n" "$@"')
        prefix = f"  {name} plugin marketplace add "
        command, = (line for line in done.stdout.splitlines() if line.startswith(prefix))
        called = run("sh", "-c", command, path=bin_dir)
        assert called.returncode == 0, called.stderr
        assert called.stdout.splitlines() == ["plugin", "marketplace", "add", str(checkout)]


def test_install_does_not_overwrite(machine):
    bin_dir, tools, log = machine
    program(tools / "flowkit", "exit 1")
    done = run(INSTALL, path=bin_dir)
    assert done.returncode == 1 and "already installed" in done.stderr and log.read_text() == ""
    done = run(INSTALL, "--git", "v2", "--force", path=bin_dir)
    assert done.returncode == 0
    assert "--force --reinstall-package flowkit git+https://github.com/NOTMOVETON/flowkit.git@v2" in log.read_text()
    assert "claude plugin marketplace add 'https://github.com/NOTMOVETON/flowkit.git'" in done.stdout
    (tools / "flowkit").unlink()
    program(bin_dir / "flowkit", "exit 1")
    assert run(INSTALL, path=bin_dir).returncode == 1
