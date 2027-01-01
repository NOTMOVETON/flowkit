"""Which rule applies to a file, and what each rule does."""

import pytest

from flowkit.kernel import api
from flowkit.kernel.operations import call as operations
from flowkit.kernel.operations.handler import run_handler

NOTIFY_DIFF = "--- registered/{0}\n+++ current/{0}\n@@ -1 +1 @@\n-one\n+two\n"


def edit(lab, path, text="two\n", command="register", instance="a"):
    lab.write(f"{instance}/{path}", text)
    key = "paths" if command == "register" else "notes"
    return lab.ok(command, instance=instance, **{key: [path]}).get("effects", [])


def test_the_most_specific_rule_wins(lab, note):
    note("deep/in/n.md", type="report")
    rules = [("deep", {"hint": "Outer"}), ("deep/in", {"hint": "Inner"}), ("deep/in/n.md", {"hint": "File"})]
    seen = [edit(lab, "deep/in/n.md", "0\n")[0]["hint"]]
    for number, (target, rule) in enumerate(rules, 1):
        lab.ok("describe", instance="a", note=target, on_change=rule, about="About")
        seen.append(edit(lab, "deep/in/n.md", f"{number}\n")[0]["hint"])
    assert seen == ["Type hint", "Outer", "Inner", "File"]


def test_types_of_an_instance_have_rules_too(lab, note):
    lab.write("a/instance.yaml", "format: 1\nextension: sample\ntypes:\n  diary: {description: A day, "
              "on_change: {hint: Own type}}\n")
    note("n.md", type="diary")
    note("plain.md")
    assert edit(lab, "n.md")[0]["hint"] == "Own type"
    assert edit(lab, "plain.md") == []


@pytest.mark.parametrize(("command", "event"), [("register", "changed"), ("accept", "accepted")])
def test_notify_gives_the_difference(lab, note, command, event):
    note("n.md", rule="notify")
    [effect] = edit(lab, "n.md", command=command)
    assert effect == {"instance": "a", "path": "n.md", "id": "n", "event": event, "edition": 2, "action": "notify",
                      "diff": NOTIFY_DIFF.format("n.md")}


def test_a_new_note_fires_the_rule_of_its_type(lab, note):
    [effect] = note("n.md", type="report")["effects"]
    assert (effect["event"], effect["edition"], effect["hint"]) == ("new", 1, "Type hint")


def test_check_reports_an_edit_that_is_not_registered(lab, note):
    note("n.md", rule="notify")
    assert "effects" not in lab.ok("check", instance="a")
    lab.write("a/n.md", "two\n")
    for _ in range(2):
        [effect] = lab.ok("check")["effects"]
        assert (effect["event"], effect["edition"], effect["diff"]) == ("found", 1, NOTIFY_DIFF.format("n.md"))
    lab.ok("revert", instance="a", notes=["n"])
    assert "effects" not in lab.ok("check")


def test_describing_or_moving_a_note_fires_nothing(lab, note):
    note("n.md", type="report")
    assert "effects" not in lab.ok("describe", instance="a", note="n", about="About")
    (lab.root / "a/n.md").rename(lab.root / "a/m.md")
    assert "effects" not in lab.ok("check")
    (lab.root / "a/m.md").rename(lab.root / "a/k.md")
    lab.write("a/k.md", "two\n")
    [effect] = lab.ok("register", instance="a", paths=["k.md"], id="n")["effects"]
    assert (effect["event"], effect["edition"]) == ("moved", 2)


def test_an_operation_gets_the_change(lab, note):
    note("n.md", rule={"operation": "react"})
    [effect] = edit(lab, "n.md")
    assert effect["result"] == {"seen": {"path": "n.md", "id": "n", "event": "changed", "edition": 2}, "run": 1}
    assert effect["operation"] == "react" and effect["saved"] == ["log"]
    assert lab.yaml("a/state/log.yaml") == {"count": 1}


def test_a_failed_operation_is_reported_and_the_change_stays(lab, note):
    note("n.md", rule={"operation": "react"})
    [effect] = edit(lab, "n.md", "fail\n")
    assert effect["problem"]["code"] == "handler_failed" and "result" not in effect
    assert lab.ok("read", instance="a", ref="n")["edition"] == 2
    lab.ok("unapprove", extension="sample")
    [effect] = edit(lab, "n.md", "three\n")
    assert effect["problem"]["code"] == "code_not_approved"
    assert "flowkit approve sample@1.0.0" in effect["problem"]["message"]


def test_an_operation_runs_once_for_a_text(lab, note):
    note("n.md", rule={"operation": "react"})
    lab.ok("unapprove", extension="sample")
    lab.write("a/n.md", "two\n")
    for _ in range(2):  # without approval it is tried at every check
        assert lab.ok("check")["effects"][0]["problem"]["code"] == "code_not_approved"
    lab.ok("approve", extension="sample")
    assert lab.ok("check")["effects"][0]["result"]["run"] == 1
    assert "effects" not in lab.ok("check")
    assert "effects" not in lab.ok("register", instance="a", paths=["n.md"])
    lab.write("a/n.md", "fail\n")
    assert lab.ok("check")["effects"][0]["problem"]["code"] == "handler_failed"
    assert "effects" not in lab.ok("check")
    assert lab.ok("register", instance="a", paths=["n.md"])["effects"][0]["problem"]["code"] == "handler_failed"
    assert edit(lab, "n.md", "two\n")[0]["result"]["run"] == 2  # the same text again, after another one


def test_changes_of_a_hook_operation_fire_nothing(lab, note):
    note("n.md", rule={"operation": "react"})
    note("plain/other.md")
    lab.ok("describe", instance="a", note="plain", about="Plain", on_change={"operation": "react"})
    lab.ok("describe", instance="a", note="reports", about="Reports", on_change={"operation": "react"})
    [effect] = edit(lab, "n.md", "edit\n")
    assert effect["result"]["run"] == 1
    assert sorted(effect["registered"]) == ["n.md", "plain/other.md"] and effect["unregistered"] == ["reports/made.md"]
    assert lab.yaml("a/state/log.yaml") == {"count": 1}
    checked = lab.ok("check", instance="a")
    assert "effects" not in checked and checked["instances"][0]["new"] == ["reports/made.md"]
    assert "effects" not in lab.ok("register", instance="a", paths=["reports/made.md"])
    assert edit(lab, "reports/made.md", "by the agent\n")[0]["result"]["run"] == 2


def test_an_operation_does_not_register_the_edit_of_somebody_else(lab, note):
    note("n.md", rule={"operation": "react"})
    note("plain/other.md")
    lab.write("a/plain/other.md", "of the owner\n")
    [effect] = edit(lab, "n.md", "edit\n")
    assert effect["registered"] == ["n.md"] and "plain/other.md" in effect["unregistered"]
    assert lab.ok("read", instance="a", ref="other")["status"] == "changed"


def test_entries_show_what_the_rules_gave(lab, note):
    note("n.md", rule="notify")
    note("t.md", type="tracked")
    lab.write("a/n.md", "two\n")
    text = lab.ok("open")["text"]
    assert "## Changes with a rule" in text and "`a:n` (n.md) changed, not registered" in text
    assert "`check a` shows the difference" in text and "+two" not in text
    lab.write("a/t.md", "two\n")
    text = lab.ok("open", address="a")["text"]
    assert "```diff\n--- registered/n.md" in text and "+two" in text
    assert "The operation `react` ran" in text and "edition: 1" in text


def test_a_result_that_did_not_fit_is_shown_the_next_time(lab, note):
    note("t.md", type="tracked")
    lab.write("a/t.md", "two\n")
    size = api.text_size(lab.ok("open", address="b", full=True)["text"])
    for args in ({}, {"address": "a"}):
        cut = lab.ok("open", **args, budget=size // 2)
        assert "`react` ran" not in cut["text"] and any("hooks" in item for item in cut["omitted"])
    lab.fails("open", "context_overflow", address="a", limit_bytes=size // 2)
    # It belongs to the instance, wherever that was moved to in the meantime, and to no other one.
    assert "`react` ran" not in lab.ok("open", address="b")["text"]
    lab.write("flowkit.yaml", lab.read("flowkit.yaml").replace("- a\n", "- {path: a, name: renamed}\n"))
    answer = lab.ok("open", address="renamed")
    text = answer["text"]
    assert text.count("`react` ran") == 1 and "run: 2" in text and "`renamed:t`" in text
    assert lab.ok("ack", token=answer["token"])["acknowledged"]
    assert "`react` ran" not in lab.ok("open")["text"]


def test_a_result_is_consumed_by_the_project_entry_as_well(lab, note):
    note("t.md", type="tracked")
    lab.write("a/t.md", "fail\n")
    answer = lab.ok("open")
    assert "The operation `react` failed" in answer["text"]
    assert lab.ok("ack", token=answer["token"])["acknowledged"]
    assert "`react` failed" not in lab.ok("open", address="a")["text"]


@pytest.mark.parametrize("args", [{}, {"address": "a"}])
def test_a_result_comes_again_until_its_answer_is_confirmed(lab, note, args):
    note("t.md", type="tracked")
    lab.write("a/t.md", "two\n")
    lost, other = lab.ok("open", **args), as_other(lab, "open", **args)
    assert "`react` ran" in lost["text"] and "`react` ran" in other["text"]
    assert not api.dispatch("ack", {"token": lost["token"]}, session="s2", root=lab.root)["acknowledged"]
    again = lab.ok("open", **args)
    assert "`react` ran" in again["text"] and "run: 3" not in again["text"], "Shown again, not run again"
    assert lab.ok("ack", token=again["token"])["acknowledged"]
    assert not lab.ok("ack", token=again["token"])["acknowledged"]
    assert "`react` ran" not in lab.ok("open", **args)["text"]
    assert as_other(lab, "ack", token=other["token"])["acknowledged"], "Its texts are confirmed as before"


def failing(lab, command, **args):
    """Run a command with an observer that fails before all others."""
    def setup(kernel):
        def broken(changes):
            raise api.KernelError("store_busy", "The project database is busy. Repeat the same request.")
        kernel.change_observers.insert(0, broken)
    return api.dispatch(command, args, session="s1", root=lab.root, setup=setup)


def test_a_failure_after_the_change_does_not_hide_that_it_was_saved(lab, note):
    note("n.md", rule={"hint": "Look"})
    lab.write("a/n.md", "two\n")
    result = failing(lab, "register", instance="a", paths=["n.md"])
    assert result["ok"] and result["notes"][0]["edition"] == 2
    [failed, rule] = result["effects"]
    assert failed["problem"]["code"] == "store_busy" and "is saved" in failed["problem"]["message"]
    assert rule["hint"] == "Look", "The other observers do their work"
    lab.write("a/n.md", "three\n")
    answer = failing(lab, "changed", path="a/n.md")
    assert answer["ok"] and "The change is saved" in answer["text"] and answer["effects"] == [failed]
    lab.ok("ack", token=answer["token"])
    lab.write("a/n.md", "four\n")
    answer = failing(lab, "wait", instance="a", paths=["n"], timeout=5)
    assert answer["registered"] and failed in answer["effects"] and answer["text"].count("The change is saved") == 1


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


def as_other(lab, command, **args):
    result = api.dispatch(command, args, session="s2", root=lab.root)
    assert result["ok"], result
    return result


def test_an_operation_of_a_rule_holds_up_nobody(lab, note, meanwhile):
    note("n.md", rule={"operation": "react"})
    lab.write("a/n.md", "two\n")
    seen = []

    def work():
        as_other(lab, "set", instance="b", target="works.x", changes=["title=X"])
        seen.append(as_other(lab, "open")["text"])  # finds the same edit, but its operation runs already
    meanwhile(work)
    [effect] = lab.ok("check")["effects"]
    assert effect["result"]["run"] == 1 and effect["saved"] == ["log"] and "`react`" not in seen[0]
    assert "effects" not in lab.ok("check")


def test_state_that_others_changed_during_the_operation_of_a_rule_stays(lab, note, meanwhile):
    note("n.md", rule={"operation": "react"})
    lab.write("a/n.md", "two\n")
    meanwhile(lambda: as_other(lab, "set", instance="a", target="log", changes=["count=7"]))
    [effect] = lab.ok("check")["effects"]
    assert effect["problem"]["code"] == "state_changed" and "saved" not in effect
    assert lab.yaml("a/state/log.yaml") == {"count": 7}
    assert lab.ok("check")["effects"][0]["result"]["run"] == 8


def test_an_edit_of_somebody_else_during_an_operation_stays_theirs(lab, note, meanwhile):
    note("n.md", rule={"operation": "react"})
    note("watched.md", rule={"hint": "Tell them"})
    note("plain/other.md")
    meanwhile(lambda: lab.write("a/watched.md", "by the owner\n"))
    [effect] = edit(lab, "n.md", "edit\n")
    assert sorted(effect["registered"]) == ["n.md", "plain/other.md"]
    assert effect["changed_meanwhile"] == ["watched.md"]
    assert lab.ok("read", instance="a", ref="watched")["edition"] == 1
    [found] = lab.ok("check", instance="a")["effects"]
    assert (found["path"], found["hint"]) == ("watched.md", "Tell them"), "Its own hook still fires"


def test_a_file_that_an_operation_does_not_name_is_only_reported(lab, note):
    note("n.md", rule={"operation": "react"})
    [effect] = edit(lab, "n.md", "edit secretly\n")
    assert effect["registered"] == ["n.md"] and "unregistered" not in effect
    assert effect["changed_meanwhile"] == ["reports/made.md"]


def test_a_named_file_that_somebody_saved_right_after_is_not_registered(lab, note, monkeypatch):
    note("n.md", rule={"operation": "react"})
    note("plain/other.md")
    real = operations.read_content

    def read(root, path):
        found = real(root, path)
        if path == "a/plain/other.md":
            lab.write(path, "by the owner\n")
        return found
    monkeypatch.setattr(operations, "read_content", read)
    [effect] = edit(lab, "n.md", "edit\n")
    assert effect["registered"] == ["n.md"] and effect["changed_meanwhile"] == ["plain/other.md"]
