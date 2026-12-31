"""Claude Code hooks, with payloads in the shape of https://code.claude.com/docs/en/hooks.md."""

import pytest

from adapter_support import context, hook
from flowkit.adapters.claude.host import TOOL_PREFIX
from flowkit.adapters.common.bindings import Binding
from flowkit.kernel import api


def event(name, cwd, **fields):
    return {"session_id": "abc123", "transcript_path": "/t.jsonl", "cwd": str(cwd), "hook_event_name": name, **fields}


def start(cwd, source="startup", **fields):
    return event("SessionStart", cwd, source=source, model="claude-opus-5", **fields)


def written(cwd, path, tool="Write", **fields):
    return event("PostToolUse", cwd, tool_name=tool, tool_input={"file_path": str(path), "content": "x"},
                 tool_response={"filePath": str(path), "type": "create"}, tool_use_id="toolu_1", **fields)


def test_a_session_starts_with_the_project_entry(space, services):
    answer, errors, code = hook("claude", services, start(space.root / "notes"))
    text = context(answer)
    assert code == 0 and errors == ""
    assert answer["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert text.startswith("# Working with FlowKit") and "- `notes`" in text
    assert "tools named `flowkit_<command>`" in text and "`flowkit_assignments_create` with `delegate`" in text
    assert "claude:abc123" not in text and "`_session`" not in text and "session key" not in text
    assert services.bindings.find("claude:abc123") == Binding(space.root, str(space.root / "notes"))


def test_the_entry_is_confirmed(space, services):
    hook("claude", services, start(space.root))
    after = services.dispatch("open", {"address": "notes"}, session="claude:abc123", root=space.root)["text"]
    assert "# Working with FlowKit" not in after and "# notes" in after


def test_lost_history_is_delivered_again(space, services):
    hook("claude", services, start(space.root))
    services.dispatch("ack", {"token": services.dispatch(
        "open", {"address": "notes"}, session="claude:abc123", root=space.root)["token"]},
        session="claude:abc123", root=space.root)
    answer, _, _ = hook("claude", services, start(space.root, "compact"))
    assert "# Working with FlowKit" in context(answer)
    received = services.dispatch("open", {"address": "notes"}, session="claude:abc123", root=space.root)
    assert "# notes" in received["text"]


@pytest.mark.parametrize(("source", "forgets"), [("startup", False), ("fork", False), ("resume", True),
                                                 ("clear", True), ("compact", True)])
def test_only_lost_history_resets(space, fake, source, forgets):
    kernel, prepared = fake(status={"approved": True, "instances": []}, open={"text": "entry"}, reset={"reset": True})
    hook("claude", prepared, start(space.root, source))
    names = [name for name, _, _ in kernel.calls]
    assert ("reset" in names) == forgets
    assert not forgets or names.index("reset") < names.index("open")


def test_a_long_entry_keeps_whole_sections(space, services):
    rules = "\n\n".join(f"## Rule {number}\n\n{'слово ' * 60}" for number in range(40))
    space.write("flowkit.yaml", (space.root / "flowkit.yaml").read_text() + "instructions: {file: rules.md}\n")
    space.write("rules.md", rules)
    text = context(hook("claude", services, start(space.root))[0])
    assert len(text) <= 10_000
    assert "# Project" in text and "Rule 0" not in text and "- `notes`" not in text
    assert "Left out because of the size limit: " in text and "tools named `flowkit_<command>`" in text
    # A later call repeats only what was left out.
    later = services.dispatch("open", {"address": "notes"}, session="claude:abc123", root=space.root)["text"]
    assert "Rule 39" in later and "# Working with FlowKit" not in later


@pytest.mark.parametrize("size", [100, 3000, 7000, 9000, 9500])
def test_no_entry_exceeds_what_the_host_passes_on(space, services, size):
    space.write("flowkit.yaml", (space.root / "flowkit.yaml").read_text() + "instructions: {file: rules.md}\n")
    space.write("rules.md", "## Rules\n\n" + "x" * size)
    text = context(hook("claude", services, start(space.root))[0])
    assert len(text) <= 9_800 and "tools named" in text and ("x" * size in text or "Left out" in text)


def test_an_unapproved_project_gives_one_line(space, services):
    api.dispatch("revoke", {}, human=True, root=space.root)
    answer, _, code = hook("claude", services, start(space.root / "notes"))
    text = context(answer)
    assert code == 0 and "\n" not in text and f"`flowkit allow` in {space.root}" in text
    assert "A test project" not in text and "watchPaths" not in answer["hookSpecificOutput"]
    assert services.bindings.find("claude:abc123") is None
    assert not (space.root / ".flowkit" / "store.sqlite3").exists()


def test_nothing_outside_projects(services, tmp_path):
    assert hook("claude", services, start(tmp_path)) == (None, "", 0)


def test_a_broken_project_is_named(space, services):
    space.write("flowkit.yaml", "format: 7\n")
    assert "could not open the project" in context(hook("claude", services, start(space.root))[0])


def test_a_session_keeps_its_project(space, services, tmp_path):
    other = tmp_path / "other"
    api.dispatch("init", {"description": "Another one"}, human=True, root=other)
    hook("claude", services, start(space.root))
    text = context(hook("claude", services, start(other, "resume"))[0])
    assert "A test project" in text and "Another one" not in text
    file = other / "a.md"
    file.write_text("[x](missing.md)")
    assert hook("claude", services, written(other, file)) == (None, "", 0)


def test_a_subagent_gets_the_project_of_its_parent_and_no_key(space, services, tmp_path):
    hook("claude", services, start(space.root))
    answer, _, _ = hook("claude", services, event("SubagentStart", tmp_path, agent_id="agent-1", agent_type="Explore"))
    text = context(answer)
    assert "its own identity, separate from its parent" in text and "`assignment`" in text and "# Project" not in text
    assert "claude:abc123" not in text and "`_session`" not in text and "session key" not in text
    assert services.bindings.find("claude:abc123:agent-1").root == space.root


def test_the_key_is_put_into_flowkit_calls(services, tmp_path):
    call = event("PreToolUse", tmp_path, tool_name=f"{TOOL_PREFIX}flowkit_open", tool_input={"address": "n"},
                 tool_use_id="t")
    assert hook("claude", services, call)[0] == {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "updatedInput": {"address": "n", "_session": "claude:abc123"}}}
    worker = hook("claude", services, {**call, "agent_id": "a1", "agent_type": "Explore",
                                       "tool_input": {"_session": "claude:abc123"}})[0]
    assert worker["hookSpecificOutput"]["updatedInput"] == {"_session": "claude:abc123:a1"}


def test_right_and_foreign_calls_stay_as_they_are(services, tmp_path):
    right = event("PreToolUse", tmp_path, tool_name=f"{TOOL_PREFIX}flowkit_status",
                  tool_input={"_session": "claude:abc123"})
    assert hook("claude", services, right) == (None, "", 0)
    assert hook("claude", services, {**right, "tool_name": "mcp__other__open", "tool_input": {}}) == (None, "", 0)


def test_an_edit_is_registered_silently(space, services):
    file = space.write("notes/a.md", "# A\n")
    assert hook("claude", services, written(space.root, file)) == (None, "", 0)
    assert space.notes()["a.md"]["edition"] == 1
    file.write_text("# A2\n")
    assert hook("claude", services, written(space.root, file, tool="Edit", agent_id="a1")) == (None, "", 0)
    assert space.notes()["a.md"]["edition"] == 2


def test_an_edit_that_needs_attention_is_reported(space, services):
    hook("claude", services, written(space.root, space.write("notes/base.md", "# Base\n")))
    file = space.write("notes/top.md", "[b](base.md)\n\n[m](missing.md)\n")
    text = context(hook("claude", services, written(space.root, file))[0])
    assert "`top` (top.md, edition 1)" in text
    assert "`base` (line 1)" in text and "missing.md (line 3, missing)" in text
    space.ok("link", instance="notes", note="top", relation="based_on", targets=["base"])
    text = context(hook("claude", services, written(space.root, space.write("notes/base.md", "# Base 2\n")))[0])
    assert "notes that link to it: `top` (based_on)" in text


@pytest.mark.parametrize("path", ["notes/instance.yaml", "notes/map.yaml", "notes/.hidden.md", "notes/state/works.yaml",
                                  "notes/build/out.md", "flowkit.yaml", "loose.md"])
def test_files_that_are_not_notes_are_left_alone(space, services, path):
    space.write("notes/map.yaml", (space.root / "notes/map.yaml").read_text() + 'ignore: ["build/**"]\n')
    file = space.root / path
    if not file.exists():
        space.write(path, "x")
    assert hook("claude", services, written(space.root, file)) == (None, "", 0)
    assert space.notes() == {}


def test_the_innermost_instance_owns_an_edit(space, services):
    space.ok("connect", extension="core", folder="notes/inner")
    hook("claude", services, written(space.root, space.write("notes/inner/x.md", "x")))
    assert space.notes("notes") == {} and list(space.notes("notes.inner")) == ["x.md"]
    space.write("notes/inner/instance.yaml", "format: 9\n")
    broken = space.write("notes/inner/y.md", "y")
    assert hook("claude", services, written(space.root, broken)) == (None, "", 0)


def test_unapproved_projects_register_nothing(space, services):
    api.dispatch("revoke", {}, human=True, root=space.root)
    assert hook("claude", services, written(space.root, space.write("notes/a.md", "a"))) == (None, "", 0)


def test_a_failed_registration_is_reported(space, fake):
    file = space.write("notes/a.md", "a")
    failure = {"ok": False, "error": {"code": "invalid_map", "message": "The map is broken.", "details": {}}}
    _, prepared = fake(**{"note-status": {"instance": "notes", "path": "a.md", "status": "new", "candidate": True}},
                       register=failure)
    text = context(hook("claude", prepared, written(space.root, file))[0])
    assert "could not register a.md in `notes`: The map is broken. (invalid_map)" in text


def test_a_change_rule_tells_only_what_the_agent_does_not_know(space, services):
    file = space.write("notes/a.md", "a\n")
    hook("claude", services, written(space.root, file))
    space.ok("describe", instance="notes", note="a", on_change={"hint": "Update the plan."})
    file.write_text("b\n")
    assert "- change rule of `a`: Update the plan." in context(hook("claude", services, written(space.root, file))[0])
    space.ok("describe", instance="notes", note="a", on_change="notify")
    file.write_text("c\n")
    assert hook("claude", services, written(space.root, file)) == (None, "", 0)


def test_the_operation_of_a_change_rule_is_reported(space, fake):
    file = space.write("notes/a.md", "a")
    note = {"status": "changed", "path": "a.md", "id": "a", "type": "note", "edition": 2}
    effect = {"instance": "notes", "path": "a.md", "id": "a", "event": "changed", "edition": 2, "action": "operation",
              "operation": "count"}
    effects = [{**effect, "result": {"words": 5}, "registered": ["b.md"]},
               {**effect, "problem": {"code": "code_not_approved", "message": "Not approved.", "details": {}}}]
    _, prepared = fake(**{"note-status": {"instance": "notes", "path": "a.md", "status": "new", "candidate": True}},
                       register={"instance": "notes", "notes": [note], "effects": effects})
    text = context(hook("claude", prepared, written(space.root, file))[0])
    assert "ran the operation `count`; it edited: b.md\n  words: 5" in text
    assert "failed: Not approved. (code_not_approved)" in text


def _watching(space, **changed):
    file = str(space.root / "notes/plan.md")
    return {"status": {"approved": True, "instances": [{"path": "notes", "address": "notes"}], "broken": []},
            "open": {"text": "entry"},
            "watchlist": {"paths": [{"path": file, "instance": "notes", "id": "plan", "on_change": "notify"}],
                          "declared_in": [str(space.root / name) for name in ("flowkit.yaml", "notes/map.yaml")]},
            "changed": {"changed": True, "watched": True, "instance": "notes", "id": "plan", "edition": 2, "diff": "",
                        "effects": [], "token": "t",
                        "text": "The owner changed plan.", **changed}}


def saved(space, path):
    return event("FileChanged", space.root, file_path=str(space.root / path), event="change")


def test_a_session_watches_files_with_a_rule_and_the_maps(space, fake):
    _, prepared = fake(**_watching(space))
    answer = hook("claude", prepared, start(space.root))[0]
    assert answer["hookSpecificOutput"]["watchPaths"] == [
        str(space.root / name) for name in ("flowkit.yaml", "notes/map.yaml", "notes/plan.md")]


def test_a_changed_map_renews_the_watch_list(space, fake):
    _, prepared = fake(**_watching(space))
    renewed = hook("claude", prepared, saved(space, "notes/map.yaml"))[0]["hookSpecificOutput"]
    assert renewed["hookEventName"] == "FileChanged" and len(renewed["watchPaths"]) == 3
    assert hook("claude", prepared, saved(space, "notes/plan.md")) == (None, "", 0)


def test_a_saved_file_wakes_the_agent(space, fake):
    kernel, prepared = fake(**_watching(space))
    assert hook("claude", prepared, saved(space, "notes/plan.md"), "wake") == (None, "The owner changed plan.\n", 2)
    assert kernel.named("changed") == [{"path": str(space.root / "notes/plan.md")}] and kernel.pauses
    assert kernel.named("ack") == [{"token": "t"}]


def test_other_files_and_known_edits_do_not_wake(space, fake):
    for fields in ({"changed": False, "text": ""}, {"watched": False}):
        kernel, prepared = fake(**_watching(space, **fields))
        assert hook("claude", prepared, saved(space, "notes/plan.md"), "wake") == (None, "", 0)
        assert kernel.named("ack") == [], "What was not told is not confirmed"


def test_unreadable_events_never_block(space, services):
    for payload in ("", "{}x", event("SessionStart", space.root), event("SessionStart", "relative", source="startup"),
                    {**start(space.root), "session_id": "a b"}):
        answer, errors, code = hook("claude", services, payload)
        assert answer is None and errors.startswith("flowkit hook:") and code == 1
    assert hook("claude", services, event("Stop", space.root)) == (None, "", 0)


def test_the_real_kernel_wakes_for_the_owner_but_not_for_the_agent(space, services):
    file = space.write("notes/plan.md", "one\n")
    space.ok("register", instance="notes", paths=["plan.md"])
    space.ok("describe", instance="notes", note="plan", on_change="notify")
    assert str(file) in hook("claude", services, start(space.root))[0]["hookSpecificOutput"]["watchPaths"]
    file.write_text("two\n")
    _, errors, code = hook("claude", services, saved(space, "notes/plan.md"), "wake")
    assert code == 2 and "-one" in errors and "+two" in errors
    file.write_text("three\n")
    hook("claude", services, written(space.root, file))
    assert hook("claude", services, saved(space, "notes/plan.md"), "wake") == (None, "", 0)


def test_every_session_is_woken_once_by_an_edit_of_the_owner(space, services):
    file = space.write("notes/plan.md", "one\n")
    space.ok("register", instance="notes", paths=["plan.md"])
    space.ok("describe", instance="notes", note="plan", on_change="notify")
    for name in ("first", "second"):
        hook("claude", services, {**start(space.root), "session_id": name})
    file.write_text("two\n")
    for name in ("first", "second"):
        event_of = {**saved(space, "notes/plan.md"), "session_id": name}
        _, errors, code = hook("claude", services, event_of, "wake")
        assert code == 2 and "+two" in errors
        assert hook("claude", services, event_of, "wake") == (None, "", 0)


def editing(cwd, path, tool="Edit", **fields):
    return event("PreToolUse", cwd, tool_name=tool, tool_input={"file_path": str(path)}, **fields)


def test_an_edit_of_the_owner_stops_the_agent_once(space, services):
    file = space.write("notes/a.md", "one\n")
    hook("claude", services, start(space.root))
    assert hook("claude", services, editing(space.root, file)) == (None, "", 0)
    hook("claude", services, written(space.root, file))
    assert hook("claude", services, editing(space.root, file)) == (None, "", 0)
    file.write_text("one\nby the owner\n")
    answer = hook("claude", services, editing(space.root, file))[0]["hookSpecificOutput"]
    assert answer["permissionDecision"] == "deny" and "+by the owner" in answer["permissionDecisionReason"]
    assert "`accept notes a`" in answer["permissionDecisionReason"]
    assert hook("claude", services, editing(space.root, file)) == (None, "", 0)
    file.write_text("one\nby the owner\nby the agent\n")
    text = context(hook("claude", services, written(space.root, file, tool="Edit"))[0])
    assert "(changed_outside)" in text and space.notes()["a.md"]["edition"] == 1
    assert api.dispatch("accept", {"instance": "notes", "notes": ["a"]}, session="claude:s", root=space.root)["ok"]
    file.write_text("more\n")
    assert hook("claude", services, written(space.root, file, tool="Edit")) == (None, "", 0)
    assert space.notes()["a.md"]["edition"] == 3


def test_code_beside_notes_is_not_registered(space, services):
    file = space.write("notes/src/deep/code.py", "x = 1\n")
    assert hook("claude", services, written(space.root, file)) == (None, "", 0)
    assert space.notes() == {}
