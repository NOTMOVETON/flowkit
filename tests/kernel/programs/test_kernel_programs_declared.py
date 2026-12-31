"""What an extension may declare about its programs, and what a person is shown of them."""

from __future__ import annotations

import pytest
from kernel_programs import FILES, PROGRAMS, SKILLS

from flowkit.kernel import api

GOOD = {"description": "Do", "run": ["python3", "programs/show.py"]}


def declared(project, make_extension, **program):
    folder = make_extension(files=FILES, skills=SKILLS, operations=None,
                            programs={"go": {key: value for key, value in {**GOOD, **program}.items() if value}})
    return project.call("validate", folder=str(folder))


def test_a_good_declaration(project, make_extension):
    assert declared(project, make_extension, several=True, url="http://x/{{settings.port}}")["programs"] == ["go"]
    assert declared(project, make_extension, run=["node", "--flag=a/b", "https://x/y", "/usr/bin/env", "plain"])["ok"]


@pytest.mark.parametrize(("change", "code"), [
    ({"description": None}, "invalid_fields"), ({"run": None}, "invalid_fields"), ({"run": "python3"}, "invalid_value"),
    ({"run": ["python3", 3]}, "invalid_value"), ({"several": "yes"}, "invalid_value"),
    ({"every": "1h"}, "invalid_fields"), ({"run": ["python3", "programs/none.py"]}, "missing_file"),
    ({"run": ["none.py"]}, "missing_file"), ({"run": ["../outside.py"]}, "invalid_path"),
    ({"run": [".hidden/run.sh"]}, "invalid_path"), ({"url": "{{settings.none}}"}, "invalid_template"),
    ({"url": "{{task.port}}"}, "invalid_template"), ({"secrets": ["key"]}, "invalid_manifest"),
])
def test_what_is_refused(project, make_extension, change, code):
    assert declared(project, make_extension, **change)["error"]["code"] == code


def test_the_person_sees_the_programs_they_approve(project, make_extension):
    shown = []
    folder = make_extension(files=FILES, programs=PROGRAMS, skills=SKILLS, operations=None)
    done = api.dispatch("install", {"source": str(folder)}, human=True, root=project.root,
                        confirm=lambda text: shown.append(text) or True)
    assert "programs, which only you start:\n    show (python3 programs/show.py first): Write down" in shown[0]
    assert [item["name"] for item in done["approved_programs"]] == ["show", "stay"]


def test_programs_alone_need_the_approval_of_the_code(lab):
    lab.ok("unapprove", extension="sample")
    [show, _] = lab.ok("programs", human=False)["programs"]
    assert show["problem"] == "code_not_approved"
    assert "flowkit approve sample@1.0.0" in lab.fails("run", "code_not_approved", instance="a", program="show")["message"]


def test_the_listing(lab, agent):
    show, stay = agent("programs", instance="a")["programs"]
    assert show == {"instance": "a", "program": "show", "description": "Write down what it was given",
                    "url": "http://127.0.0.1:8765/", "running": [], "service": False, "start": "flowkit run a show"}
    assert "url" not in stay
    lab.ok("settings", address="a", name="port", value="9000")
    assert agent("programs")["programs"][0]["url"] == "http://127.0.0.1:9000/"
    assert agent("programs", instance="none")["error"]["code"] == "unknown_instance"


def test_an_entry_names_programs_only_where_there_are_any(lab):
    lab.ok("connect", extension="core", folder="plain")
    assert "Programs that only a person starts: `show`, `stay`. See `programs a`." in lab.ok("open", address="a")["text"]
    assert "Programs" not in lab.ok("open", address="plain")["text"]
