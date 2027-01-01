"""Running a program: what it gets, how it ends and who may start it."""

from __future__ import annotations

import json
import os
import signal
import sqlite3

import pytest
from kernel_programs import FILES, PROGRAMS, SKILLS


def test_a_program_gets_what_an_operation_gets(lab, seen, monkeypatch):
    monkeypatch.setenv("FLOWKIT_SECRET_OTHER", "of somebody else")
    done = lab.ok("run", instance="a", program="show", arguments=["5", "--port"])
    assert done["exit_code"] == 5
    given, folder = seen(), str(lab.root / "a")
    assert given["words"] == ["first", "5", "--port"] and given["folder"] == folder
    environment = given["environment"]
    assert environment["FLOWKIT_PROJECT_ROOT"] == str(lab.root) and environment["FLOWKIT_INSTANCE"] == "a"
    assert environment["FLOWKIT_INSTANCE_FOLDER"] == folder and "FLOWKIT_SECRET_OTHER" not in environment
    assert (lab.root / environment["FLOWKIT_EXTENSION_FOLDER"] / "programs/show.py").is_file()
    assert json.loads(environment["FLOWKIT_SETTINGS"]) == {"port": "8765"}
    assert environment["FLOWKIT_SESSION"] == "program:a.show" and os.access(environment["FLOWKIT_BIN"], os.X_OK)


def test_an_agent_can_run_a_program(lab, agent, seen):
    done = agent("run", instance="a", program="show", arguments=["4", "--port", "1"])
    assert done == {"ok": True, "instance": "a", "program": "show", "exit_code": 4}
    assert seen()["words"] == ["first", "4", "--port", "1"]
    lab.ok("revoke")
    assert agent("run", instance="a", program="show")["error"]["code"] == "project_not_approved"


def test_what_cannot_be_started(lab, make_extension):
    assert lab.fails("run", "unknown_program", instance="a", program="none")["details"]["known"] == ["show", "stay"]
    lab.fails("run", "unknown_instance", instance="x", program="show")
    folder = make_extension("working", files=FILES, skills=SKILLS, operations=None,
                            programs={"go": {**PROGRAMS["show"], "run": ["no-such-program-anywhere"]}})
    lab.ok("approve", path=str(folder))
    lab.write("flowkit.yaml", f"format: 2\nextensions: {{sample: {{path: {folder}}}}}\ninstances: [a]\n")
    lab.fails("run", "program_failed", instance="a", program="go")
    lab.ok("revoke")
    lab.fails("run", "project_not_approved", instance="a", program="go")


def test_others_see_that_it_runs_and_a_second_start_is_refused(lab, agent, staying):
    [_, stay] = agent("programs")["programs"]
    [run] = stay["running"]
    assert run["process"] != staying.pid and run["since"].endswith("+00:00")
    refused = lab.fails("run", "program_running", instance="a", program="stay")
    assert refused["details"]["process"] == run["process"]
    staying.terminate()
    assert staying.wait(timeout=30) == 7, "the program ended itself, and its exit code came through"
    assert lab.read("a/ended") == "SIGTERM"
    assert agent("programs")["programs"][1]["running"] == []


def test_a_record_of_a_dead_process_is_ignored(lab, agent, staying):
    [run] = agent("programs")["programs"][1]["running"]
    staying.kill()
    staying.wait(timeout=30)
    assert agent("programs")["programs"][1]["running"] == [run], "the program goes on without its command"
    os.kill(run["process"], signal.SIGKILL)
    assert agent("programs")["programs"][1]["running"] == []
    with sqlite3.connect(lab.root / ".flowkit/store.sqlite3") as db:
        assert db.execute("SELECT COUNT(*) FROM program_runs").fetchone() == (1,)
        # The number was given to another process since.
        db.execute("UPDATE program_runs SET process = ?", (os.getpid(),))
    assert agent("programs")["programs"][1]["running"] == []


def test_a_program_may_allow_several(lab, make_extension, staying):
    folder = make_extension("working", files=FILES, skills=SKILLS, operations=None,
                            programs={"stay": {**PROGRAMS["show"], "several": True}})
    lab.ok("approve", path=str(folder))
    lab.write("flowkit.yaml", f"format: 2\nextensions: {{sample: {{path: {folder}}}}}\ninstances: [a]\n")
    assert lab.ok("run", instance="a", program="stay")["exit_code"] == 0


@pytest.fixture
def needy(project, make_extension, tmp_path):
    """An instance whose operation and program use the same key."""
    programs = {"show": {**PROGRAMS["show"], "secrets": ["key"]}}
    folder = make_extension(files={**FILES, "in.yaml": "properties: {name: Name}\n"}, programs=programs, skills=SKILLS,
                            secrets={"key": {"description": "Key of the service"}}, operations={
                                "record": {"description": "Save", "inputs": "in.yaml", "outputs": "in.yaml",
                                           "handler": "scripts/record.py", "secrets": ["key"]}})
    project.ok("install", source=str(folder))
    project.ok("connect", extension="sample", folder="a")
    (tmp_path / "elsewhere/typed").write_text("fake-key-1")
    project.ok("set-secret", name="key", from_file=str(tmp_path / "elsewhere/typed"))
    return project


def test_a_program_gets_its_secrets_only_when_they_are_granted(needy, make_extension):
    needy.fails("run", "secret_not_granted", human=False, instance="a", program="show")
    done = needy.ok("allow-secret", instance="a", need="key")
    assert (done["operations"], done["programs"]) == (["record"], ["show"])
    assert needy.ok("run", human=False, instance="a", program="show")["exit_code"] == 0
    assert json.loads(needy.read("a/seen.json"))["environment"]["FLOWKIT_SECRET_KEY"] == "fake-key-1"
    [need] = needy.ok("secrets", instance="a")["needs"]
    assert need["granted"] and need["programs"] == ["show"]


def test_another_program_with_the_key_ends_the_grant(needy, make_extension):
    needy.ok("allow-secret", instance="a", need="key")
    manifest = {"programs": {name: {**node, "secrets": ["key"]} for name, node in PROGRAMS.items()}}
    folder = make_extension("next", files=FILES, skills=SKILLS, operations=None, version="1.1.0",
                            secrets={"key": {"description": "Key of the service"}}, **manifest)
    needy.ok("install", source=str(folder))
    needy.ok("upgrade", extension="sample", to="1.1.0")
    refused = needy.fails("run", "secret_not_granted", human=False, instance="a", program="show")
    assert "list of operations and programs" in refused["message"]


def test_the_person_sees_which_programs_get_a_secret(needy):
    from flowkit.kernel import api
    shown = []
    api.dispatch("allow-secret", {"instance": "a", "need": "key"}, human=True, root=needy.root,
                 confirm=lambda text: shown.append(text) or True)
    assert "  operations that receive it:\n    record: Save\n  programs that receive it:\n    show: Write" in shown[0]
