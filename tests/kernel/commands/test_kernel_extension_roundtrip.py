"""Follow a generated extension through an update and a fresh checkout on another machine."""

from pathlib import Path
import shutil
import subprocess
from typing import Any

import pytest

from flowkit.kernel import api


def test_new_extension_can_be_updated_and_restored_in_a_clone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the exact release and local rules across machines, with independent approvals."""
    root = tmp_path / "source project"
    clone = tmp_path / "second machine"
    root.mkdir()
    monkeypatch.chdir(root)

    def call(command: str, *, human: bool = False, **args: Any) -> dict[str, Any]:
        result = api.dispatch(command, args, session="writer", root=Path.cwd(), human=human)
        assert result["ok"], result
        return result

    call("init", human=True)
    source = call("new-extension", id="minutes", description="Summarise the decisions")["folder"]
    files = root / source
    (files / "instructions/main.md").write_text("Name the speaker.\n")
    install = {"source": "./" + source, "connect": "meetings"}
    connected = call("install", human=True, **install)
    assert connected["connection"]["extension"] == "minutes@0.1.0"
    assert call("install", human=True, **install)["connection"]["status"] == "unchanged"
    with (root / "meetings/instance.yaml").open("a") as stream:
        stream.write('rules: "Keep one note per meeting."\n')
    (files / "instructions/main.md").write_text("Name the speaker and the date.\n")
    with (files / "extension.yaml").open("a") as stream:
        stream.write("\nprograms:\n  display:\n    description: Display a meeting\n    run: [python3, display.py]\n")
    (files / "display.py").write_text("print('Meeting')\n")
    assert call("extension-version", folder=source, bump="minor")["extension"] == "minutes@0.2.0"
    switch = {"extension": "minutes", "source": "./" + source, "to": "0.2.0"}
    plan = call("upgrade", human=True, check=True, **switch)
    assert plan["install"] and plan["instances"] == ["meetings"]
    assert "and the date" not in call("open", address="meetings.main")["text"]
    assert call("upgrade", human=True, **switch)["status"] == "upgraded"
    assert call("upgrade", human=True, **switch)["status"] == "unchanged"

    shutil.copytree(root, clone, ignore=shutil.ignore_patterns(".flowkit"))
    subprocess.run(["git", "init", "-q", str(clone)], check=True)
    monkeypatch.chdir(clone)
    monkeypatch.setenv("FLOWKIT_HOME", str(tmp_path / "clean-home"))
    report = call("setup", human=True, check=True)
    assert report["allow"] == "needed" and report["extensions"][0]["status"] == "needed"
    assert not call("status")["approved"]
    report = call("setup", human=True)
    restored, = report["extensions"]
    assert not report["broken"] and restored["version"] == "0.2.0"
    assert not restored["code_approved"] and restored["command"] == "flowkit approve minutes@0.2.0"
    assert report["git"]["status"] == "configured"
    assert call("setup", human=True)["git"]["status"] == "ready"
    opened = call("open", address="meetings.main")["text"]
    assert "Keep one note per meeting." in opened and "Name the speaker and the date." in opened
