"""The command ``call``: approval, state, repeated requests and single calls."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3

import pytest
import yaml
from kernel_operations import FILES, MANIFEST, with_handler

from flowkit.kernel import api
from flowkit.kernel.io import content
from flowkit.kernel.operations import call as operations
from flowkit.kernel.operations.handler import run_handler

CASES = yaml.safe_load((Path(__file__).parent / "operation_cases.yaml").read_text(encoding="utf-8"))


def arguments(done="Verified", request_id="r", **changes):
    return {"address": "first", "operation": "progress", "inputs": {"done": done}, "request_id": request_id, **changes}


@pytest.fixture
def runs(monkeypatch):
    """Record what goes to handlers and comes back."""
    seen = []

    def run(path, root, request, timeout, secrets):
        answer = run_handler(path, root, request, timeout, secrets)
        seen.append((request, answer, timeout))
        return answer

    monkeypatch.setattr(operations, "run_handler", run)
    return seen


def test_the_published_cases(lab, runs):
    for instance, content in CASES["initial"].items():
        if content:
            lab.write(f"{instance}/state/progress.yaml", yaml.safe_dump(content))
    assert lab.call("call", human=False, **CASES["request"]) == CASES["receipt"]
    [(request, answer, timeout)] = runs
    system = {"instance": "first", "folder": f"{lab.root}/first", "root": str(lab.root)}
    empty = {"works": {}, "notes": {}}
    assert request == {"inputs": CASES["handler_request"]["inputs"], "system": system,
                       "state": {**empty, **CASES["handler_request"]["state"]}}
    assert answer == CASES["handler_response"] and timeout == 10
    for case in CASES["after_first_save"]:
        runs.clear()
        result = lab.call("call", **{**CASES["request"], **case["change"]})
        assert len(runs) == case["handler_runs"]
        if "error" in case:
            assert result["error"]["code"] == case["error"]
        else:
            assert result == case["expected"]


@pytest.mark.parametrize("proposal", CASES["rejected_proposals"])
def test_rejected_proposals(project, make_extension, proposal):
    project.ok("install", source=str(make_extension(**with_handler(f"print({json.dumps(proposal)!r})\n"))))
    project.ok("connect", extension="sample", folder="first")
    project.fails("call", "invalid_proposal", **arguments())
    assert not (project.root / "first/state/progress.yaml").exists()


@pytest.mark.parametrize(("done", "code"), [
    ("exit", "handler_failed"), ("reserved", "invalid_proposal"), ("invalid-state", "schema_validation"),
    ("unknown-part", "unknown_part"), ("invalid-output", "schema_validation"),
])
def test_a_failure_changes_nothing_and_leaves_the_request_free(lab, progress, done, code):
    lab.fails("call", code, **arguments(done))
    assert progress() == {} and not (lab.root / "first/state/notes.yaml").exists()
    assert "replayed" not in lab.ok("call", **arguments())
    assert progress() == {"done": "Verified"}


@pytest.mark.parametrize("published", [False, True])
def test_a_failed_part_write_restores_the_whole_operation(project, make_extension, monkeypatch, published):
    proposal = {"result": {"done": "New"}, "state": {"notes": {"n": {"text": "Retain"}},
                "progress": {"done": "New"}, "works": {"one": {"title": "One", "status": "open"}}}}
    project.ok("install", source=str(make_extension(**with_handler(f"print({json.dumps(proposal)!r})\n"))))
    project.ok("connect", extension="sample", folder="first")
    before = "# Keep this too\ndone: Old\n"
    project.write("first/state/progress.yaml", before)
    real, attempted = content.write_bytes, []

    def write(root, path, data, **options):
        attempted.append(path)
        if path == "first/state/progress.yaml" and data != before.encode():
            if published:
                real(root, path, data, **options)
            raise OSError(28, "No space left on device")
        real(root, path, data, **options)

    with monkeypatch.context() as patch:
        patch.setattr(content, "write_bytes", write)
        project.fails("call", "file_error", **arguments())
    assert attempted[:2] == ["first/state/notes.yaml", "first/state/progress.yaml"]
    assert "first/state/works.yaml" not in attempted
    assert project.read("first/state/progress.yaml") == before
    for part in ("notes", "works"):
        assert not (project.root / f"first/state/{part}.yaml").exists()
    result = project.ok("call", **arguments())
    assert result["saved"] == ["notes", "progress", "works"] and "replayed" not in result
    assert project.ok("call", **arguments())["replayed"] is True


@pytest.mark.parametrize("failure", ["insert", "commit"])
def test_a_failed_receipt_restores_original_bytes_and_leaves_the_request_free(project, make_extension, failure):
    script = """\
import json, sys
request = json.load(sys.stdin)
done = request["state"]["progress"].get("done", "") + request["inputs"]["done"]
state = {"progress": {"done": done}}
if len(done) > 1:
    state["notes"] = {"log": {"text": done}}
print(json.dumps({"result": {"done": done}, "state": state}))
"""
    project.ok("install", source=str(make_extension(**with_handler(script))))
    project.ok("connect", extension="sample", folder="first")
    assert project.ok("call", **arguments("X", "first"))["done"] == "X"
    first = project.root / "first/state/progress.yaml"
    created = project.root / "first/state/notes.yaml"
    original = b"# Keep the original formatting\r\ndone: 'X'\r\n"
    first.write_bytes(original)

    with closing(sqlite3.connect(project.root / ".flowkit/store.sqlite3")) as db:
        if failure == "insert":
            db.executescript("""
                CREATE TRIGGER fail_receipt BEFORE INSERT ON receipts
                BEGIN SELECT RAISE(ABORT, 'receipt insert failed'); END;
            """)
        else:
            # The INSERT succeeds. The deferred foreign key is checked only when SQLite commits it.
            db.executescript("""
                CREATE TABLE missing_receipt_parent (id INTEGER PRIMARY KEY);
                CREATE TABLE deferred_receipt_failure (
                    parent_id INTEGER REFERENCES missing_receipt_parent(id) DEFERRABLE INITIALLY DEFERRED
                );
                CREATE TRIGGER fail_receipt AFTER INSERT ON receipts
                BEGIN INSERT INTO deferred_receipt_failure VALUES (1); END;
            """)
        request = arguments("X", "second")
        project.fails("call", "store_error", **request)
        assert db.execute("SELECT request_id FROM receipts").fetchall() == [("first",)]
        assert first.read_bytes() == original
        assert not created.exists()
        db.execute("DROP TRIGGER fail_receipt")

    result = project.ok("call", **request)
    assert result["done"] == "XX" and result["saved"] == ["notes", "progress"] and "replayed" not in result
    assert project.ok("call", **request) == {**result, "replayed": True}
    assert project.yaml("first/state/progress.yaml") == {"done": "XX"}
    assert project.yaml("first/state/notes.yaml") == {"log": {"text": "XX"}}


def test_the_time_limit_is_that_of_the_operation(project, make_extension, runs):
    project.ok("install", source=str(make_extension(**with_handler("import time\ntime.sleep(30)\n", timeout=1))))
    project.ok("connect", extension="sample", folder="first")
    assert "within 1 seconds" in project.fails("call", "handler_timeout", **arguments())["message"]


def test_refused_requests_run_nothing(lab, runs):
    for code, changes in (
            ("schema_validation", {"inputs": {"done": "  "}}), ("schema_validation", {"inputs": {}}),
            ("schema_validation", {"inputs": {"done": "x", "extra": 1}}),
            ("unknown_operation", {"operation": "progress.py"}), ("unknown_operation", {"operation": "check"}),
            ("unknown_instance", {"address": "none"}), ("unknown_instance", {"address": "first.check"}),
            ("invalid_request_id", {"request_id": "a\nb"})):
        lab.fails("call", code, **arguments(**changes))
    assert api.dispatch("call", arguments(), root=lab.root)["error"]["code"] == "invalid_session"
    lab.ok("revoke")
    lab.fails("call", "project_not_approved", **arguments())
    assert runs == []


def test_code_needs_the_approval_of_these_very_files(lab, runs, flowkit_home):
    lab.ok("call", **arguments())
    lab.ok("unapprove", extension="sample")
    for request_id in ("r", "new"):  # a repeated request needs the approval too
        error = lab.fails("call", "code_not_approved", **arguments(request_id=request_id))
        assert error["details"]["command"] == "flowkit approve sample@1.0.0" in error["message"]
    lab.ok("approve", extension="sample")
    assert lab.ok("call", **arguments())["replayed"] is True
    [script] = flowkit_home.rglob("progress.py")
    script.write_text(FILES["scripts/progress.py"] + "# changed\n", encoding="utf-8")
    lab.fails("call", "code_not_approved", **arguments(request_id="tampered"))
    assert len(runs) == 1


def test_a_working_folder_is_approved_once(project, make_extension, runs):
    folder = make_extension("my source", files=FILES, **MANIFEST)
    inside = project.root / "my source"
    folder.rename(inside)
    project.ok("connect", extension="./my source", folder="first")
    error = project.fails("call", "code_not_approved", **arguments())
    assert error["details"]["command"] == f"flowkit approve --path '{inside}'"
    project.ok("approve", path=str(inside))
    project.ok("call", **arguments())
    (inside / "scripts/progress.py").write_text(FILES["scripts/progress.py"] + "# changed\n", encoding="utf-8")
    project.fails("call", "request_id_conflict", **arguments())
    project.ok("call", **arguments(request_id="edited"))
    assert project.ok("call", **arguments(request_id="edited"))["replayed"]
    inside.rename(project.root / "old")
    make_extension("my source", files=FILES, **MANIFEST).rename(inside)
    project.fails("call", "code_not_approved", **arguments(request_id="another folder"))
    assert len(runs) == 2


def test_an_operation_sees_all_parts_that_are_switched_on(lab):
    lab.ok("set", instance="first", target="works.one", changes=["title=One"])
    lab.write("first/instance.yaml", "format: 1\nextension: sample\nstate: {notes: false}\n")
    state, system = json.loads(lab.ok("call", **arguments("read"))["done"])
    assert state["works"]["one"]["title"] == "One" and state["progress"] == {} and "notes" not in state
    assert system["instance"] == "first"
    lab.write("first/instance.yaml", "format: 1\nextension: sample\nstate: {progress: false}\n")
    lab.fails("call", "part_disabled", **arguments(request_id="off"))


def test_the_order_of_works_is_a_change(lab):
    for name in ("one", "two"):
        lab.ok("set", instance="first", target=f"works.{name}", changes=[f"title={name}"])
    assert lab.ok("call", **arguments("works"))["saved"] == ["works"]
    assert list(lab.yaml("first/state/works.yaml")["works"]) == ["two", "one"]


def test_a_session_has_seen_what_its_own_operation_changed(lab):
    def change(session, value):
        return api.dispatch("set", {"instance": "first", "target": "progress", "changes": [f"done={value}"]},
                            session=session, root=lab.root)
    assert change("s2", "Mine")["ok"]
    lab.ok("call", **arguments("Theirs"))
    refused = change("s2", "Again")["error"]
    assert refused["code"] == "field_changed" and refused["details"]["current"] == "Theirs"
    lab.ok("set", instance="first", target="progress", changes=["done=Again"])


def test_what_an_operation_left_alone_stays_unseen(lab):
    for name in ("one", "two"):
        api.dispatch("set", {"instance": "first", "target": f"works.{name}", "changes": [f"title={name}"]},
                     session="s2", root=lab.root)
    assert lab.ok("call", **arguments("works"))["saved"] == ["works"]
    lab.fails("set", "field_changed", instance="first", target="works.one", changes=["title=Other"])


def test_requests_belong_to_their_session(lab, runs):
    lab.ok("call", **arguments())
    other = api.dispatch("call", arguments("Other"), session="s2", root=lab.root)
    assert other["ok"] and other["done"] == "Other" and len(runs) == 2


def test_parallel_calls_run_one_after_another(lab, runs):
    with ThreadPoolExecutor(max_workers=4) as pool:
        replies = list(pool.map(lambda request_id: lab.call("call", **arguments("Same", request_id)), "aabb"))
    assert all(reply["ok"] for reply in replies) and len(runs) == 2
    assert sum("replayed" in reply for reply in replies) == 2
    assert sum(reply.get("saved") == ["progress"] and "replayed" not in reply for reply in replies) == 1


def test_a_single_call_has_no_state(lab, runs, make_extension, flowkit_home):
    single = {"address": "ext:sample", "from": "first"}
    lab.fails("call", "invalid_proposal", **arguments(**single))  # it tried to change state
    state, system = json.loads(lab.ok("call", **arguments("read", **single))["done"])
    assert state == {} and system == {"instance": None, "folder": None, "root": str(lab.root)}
    assert lab.ok("call", **arguments("read", **single))["replayed"] is True
    alone = json.loads(lab.ok("call", **arguments("read", "alone", address="ext:sample"))["done"])
    assert alone == [state, system]
    lab.fails("call", "invalid_request", **arguments("read", "skill", **{**single, "address": "ext:sample.check"}))
    lab.fails("call", "unknown_operation", **arguments("read", "none", operation="none", **single))
    lab.ok("install", source=str(make_extension("other-src", id="other", files=FILES, **MANIFEST)))
    lab.ok("call", **arguments("read", "other", **{**single, "address": "ext:other"}))
    lab.write("first/instance.yaml", "format: 1\nextension: sample\nextensions: none\n")
    lab.fails("call", "not_visible", **arguments("read", "hidden", **{**single, "address": "ext:other"}))


def test_inputs_may_come_from_flowkit(project, make_extension):
    contract = ("required: [folder]\nproperties: {folder: Where, depth: How deep, note: {type: string, format: "
                "reference}}\nsystem: {folder: instance.folder, mode: call.mode}\nsettings: {depth: normal}\n")
    code = "import json, sys\nprint(json.dumps({'result': {'done': json.load(sys.stdin)['inputs']}}))\n"
    changes = with_handler(code, inputs="contracts/in.yaml")
    changes["files"].update({"contracts/in.yaml": contract,
                             "contracts/done.yaml": "required: [done]\nproperties: {done: Anything}\n"})
    project.ok("install", source=str(make_extension(**changes)))
    project.ok("connect", extension="sample", folder="first")
    done = project.ok("call", **arguments(inputs={}))["done"]
    assert done == {"folder": f"{project.root}/first", "mode": "human", "depth": "normal"}
    project.fails("call", "system_input", **arguments(inputs={"mode": "agent"}, request_id="2"))
    project.fails("call", "unknown_note", **arguments(inputs={"note": "none"}, request_id="3"))


@pytest.mark.parametrize("address", ["first", "ext:sample"])
def test_a_declared_call_mode_distinguishes_agent_and_person(project, make_extension, address):
    contract = "system: {by: call.mode}\n"
    code = "import json, sys\nprint(json.dumps({'result': {'done': json.load(sys.stdin)['inputs']['by']}}))\n"
    changes = with_handler(code, inputs="contracts/in.yaml")
    changes["files"]["contracts/in.yaml"] = contract
    project.ok("install", source=str(make_extension(**changes)))
    project.ok("connect", extension="sample", folder="first")
    request = arguments(address=address, inputs={})
    assert project.ok("call", human=False, **request)["done"] == "agent"
    assert project.ok("call", human=False, **request)["replayed"]
    project.fails("call", "request_id_conflict", human=True, **request)
    request["request_id"] = "another"
    assert project.ok("call", human=True, **request)["done"] == "human"
    project.fails("call", "request_id_conflict", human=False, **request)


def test_helpers_are_found_only_inside_the_extension(project, make_extension, monkeypatch):
    changes = with_handler("""
import importlib.util, json, sys
from fk_shared import combine
from fk_sibling import label
assert importlib.util.find_spec('fk_caller_only') is None
print(json.dumps({'result': {'done': combine(label(), json.load(sys.stdin)['inputs']['done'])}}))
""")
    changes["files"].update({"scripts/fk_sibling.py": "def label(): return 'checked '\n",
                             "fk_shared.py": "def combine(a, b): return a + b\n",
                             "json.py": "raise RuntimeError('shadowed')\n"})
    project.write("fk_caller_only.py", "")
    monkeypatch.setenv("PYTHONPATH", str(project.root))
    project.ok("install", source=str(make_extension(**changes)))
    project.ok("connect", extension="sample", folder="first")
    assert project.ok("call", **arguments("twice"))["done"] == "checked twice"
    assert project.ok("call", **arguments("twice", "again"))["done"] == "checked twice"  # no bytecode was written


@pytest.fixture
def meanwhile(monkeypatch):
    """Do something as other sessions while the next operation is running."""
    planned = []

    def run(path, root, request, timeout, secrets):
        if planned:
            planned.pop()()
        return run_handler(path, root, request, timeout, secrets)
    monkeypatch.setattr(operations, "run_handler", run)
    return planned.append


def test_others_go_on_working_while_an_operation_runs(lab, meanwhile, progress):
    def work():
        for command, args in (("open", {}), ("open", {"address": "first"}), ("check", {}),
                              ("call", arguments("From another", address="second")),
                              ("set", {"instance": "first", "target": "works.new", "changes": ["title=New"]}),
                              ("set", {"instance": "first", "target": "works.one", "changes": ["now=Theirs"]})):
            result = api.dispatch(command, args, session="s2", root=lab.root)
            assert result["ok"], result
    for name in ("one", "two"):
        lab.ok("set", instance="first", target=f"works.{name}", changes=[f"title={name}"])
    meanwhile(work)
    assert lab.ok("call", **arguments("works"))["saved"] == ["works"]
    works = lab.yaml("first/state/works.yaml")["works"]
    assert set(works) == {"one", "two", "new"} and works["one"]["now"] == "Theirs"
    assert list(works).index("two") < list(works).index("one")  # what the operation did
    assert progress("second") == {"done": "From another"}
    # The session has not seen what the others wrote.
    lab.fails("set", "field_changed", instance="first", target="works.one", changes=["now=Mine"])


def test_a_field_that_others_changed_too_stops_the_call(lab, meanwhile, progress):
    change = {"instance": "first", "target": "progress", "changes": ["done=Theirs"]}
    meanwhile(lambda: api.dispatch("set", change, session="s2", root=lab.root))
    error = lab.fails("call", "state_changed", **arguments("Mine"))
    assert "progress.done" in error["message"] and error["details"]["conflicts"] == [
        {"part": "progress", "field": "done", "base": None, "ours": "Theirs", "theirs": "Mine"}]
    assert progress() == {"done": "Theirs"}
    repeated = lab.ok("call", **arguments("Mine"))
    assert "replayed" not in repeated and progress() == {"done": "Mine"}


def test_an_instance_that_is_gone_afterwards_stops_the_call(lab, meanwhile):
    meanwhile(lambda: lab.ok("disconnect", address="first"))
    lab.fails("call", "state_changed", **arguments())
    assert not (lab.root / "first/state/progress.yaml").exists()


def test_no_locks_are_left_behind(lab):
    lab.ok("call", **arguments())
    assert list((lab.root / ".flowkit/tasks").iterdir()) == []


PATCH = """
import json, sys
request = json.load(sys.stdin)
works = request["state"]["works"]
for name, fields in json.loads(request["inputs"]["done"]).items():
    works[name] = {**works.get(name, {"title": name, "status": "open"}), **fields}
print(json.dumps({"result": {"done": "yes"}, "state": {"works": works}}))
"""


def test_works_of_an_operation_follow_the_rules_of_names_and_relations(project, make_extension, meanwhile):
    project.ok("install", source=str(make_extension(**with_handler(PATCH))))
    project.ok("connect", extension="sample", folder="first")
    for target, *changes in (("old", "title=Old", "status=done", "outcome=Yes"), ("one", "title=One"),
                             ("two", "title=Two")):
        project.ok("set", instance="first", target=f"works.{target}", changes=changes)
    before = project.read("first/state/works.yaml")
    for code, patch in (("work_closed", {"old": {}}), ("unknown_work", {"one": {"after": ["none"]}}),
                        ("unknown_work", {"one": {"parent": "none"}}),
                        ("work_cycle", {"one": {"after": ["two"]}, "two": {"after": ["one"]}})):
        project.fails("call", code, **arguments(json.dumps(patch)))
        assert project.read("first/state/works.yaml") == before
    # Each side alone makes sense.
    change = {"instance": "first", "target": "works.two", "changes": ["after=[one]"]}
    meanwhile(lambda: api.dispatch("set", change, session="s2", root=project.root))
    project.fails("call", "work_cycle", **arguments(json.dumps({"one": {"after": ["two"]}})))
    assert "after" not in project.yaml("first/state/works.yaml")["works"]["one"]
    # Disorder from elsewhere does not stop an operation that leaves it alone.
    project.write("first/state/works.yaml", before.replace("title: One", "title: One\n    after: [gone, one]"))
    assert project.ok("call", **arguments(json.dumps({"two": {"now": "Going on", "after": ["old"]}})))["saved"]
