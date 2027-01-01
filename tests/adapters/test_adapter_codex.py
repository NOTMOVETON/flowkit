"""Codex hooks, with payloads in the shape of https://learn.chatgpt.com/docs/hooks.md."""

import pytest

from adapter_support import context, hook
from flowkit.kernel import api


def event(name, cwd, **fields):
    return {"session_id": "thr_main", "transcript_path": None, "cwd": str(cwd), "hook_event_name": name,
            "model": "gpt", "permission_mode": "default", **fields}


def start(cwd, source="startup"):
    return event("SessionStart", cwd, source=source)


def patched(cwd, *lines, **fields):
    patch = "\n".join(["*** Begin Patch", *lines, "*** End Patch", ""])
    return event("PostToolUse", cwd, turn_id="t", tool_name="apply_patch", tool_use_id="c",
                 tool_input={"command": patch}, tool_response="ok", **fields)


def test_a_session_starts_with_the_project_entry(space, services):
    answer, errors, code = hook("codex", services, start(space.root))
    text = context(answer)
    assert (errors, code) == ("", 0) and set(answer["hookSpecificOutput"]) == {"hookEventName", "additionalContext"}
    assert "- `notes`" in text and "`codex:thr_main`" in text and "`codex:<agent id>`" in text
    assert "every call takes it as `_session`, the command line as `--session`" in text
    binding = services.bindings.find("codex:thr_main")
    assert binding.root == space.root and binding.session_info == {"host": "codex", "id": "thr_main"}


def test_the_budget_counts_bytes(space, services):
    space.write("flowkit.yaml", (space.root / "flowkit.yaml").read_text() + "instructions: {file: rules.md}\n")
    space.write("rules.md", "слово " * 1000)
    text = context(hook("codex", services, start(space.root))[0])
    assert "слово" in text and len(text) < 10_000 < len(text.encode()) <= 15_000
    space.write("rules.md", "слово " * 2000)
    text = context(hook("codex", services, start(space.root))[0])
    assert "слово" not in text and "Left out because of the size limit: Project instructions" in text


def test_an_unapproved_project_gives_one_line(space, services):
    api.dispatch("revoke", {}, human=True, root=space.root)
    text = context(hook("codex", services, start(space.root))[0])
    assert "flowkit allow" in text and "\n" not in text


def test_a_subagent_is_known_by_its_thread(space, services):
    hook("codex", services, start(space.root))
    payload = event("SubagentStart", space.root, turn_id="t", agent_id="thr_child", agent_type="worker")
    text = context(hook("codex", services, payload)[0])
    assert "`codex:thr_child`; every call takes it as `_session`" in text
    assert services.bindings.find("codex:thr_child").root == space.root
    del payload["agent_id"]
    assert hook("codex", services, payload)[2] == 1


def test_patched_notes_are_registered(space, services):
    space.write("notes/a.md", "a\n")
    space.write("notes/b.md", "[x](gone.md)\n")
    answer, _, code = hook("codex", services, patched(
        space.root / "notes", "*** Add File: a.md", "+a", f"*** Update File: {space.root}/notes/b.md", "@@", "+x",
        "*** Delete File: c.md", agent_id="thr_child"))
    assert code == 0 and "gone.md (line 1, missing)" in context(answer) and "`a`" not in context(answer)
    assert sorted(space.notes()) == ["a.md", "b.md"]
    assert hook("codex", services, patched(space.root, "*** Add File: notes/a.md", "+a")) == (None, "", 0)


@pytest.mark.parametrize("text", ["same\n", "another\n"])
def test_a_moved_note_keeps_its_id(space, services, text):
    old = space.write("notes/old.md", "same\n")
    space.ok("register", instance="notes", paths=["old.md"], id="plan")
    patch = patched(space.root, "*** Update File: notes/old.md", "*** Move to: notes/deep/new.md")
    assert hook("codex", services, {**patch, "hook_event_name": "PreToolUse"}) == (None, "", 0)
    old.unlink()
    space.write("notes/deep/new.md", text)
    hook("codex", services, patch)
    assert {path: note["id"] for path, note in space.notes().items()} == {"deep/new.md": "plan"}


def test_other_tools_and_events_are_ignored(space, services):
    payload = {**patched(space.root, "*** Add File: notes/a.md"), "tool_name": "Bash"}
    assert hook("codex", services, payload) == (None, "", 0)
    assert hook("codex", services, event("FileChanged", space.root, file_path="x")) == (None, "", 0)


def test_an_edit_of_the_owner_stops_a_patch_once(space, services):
    file = space.write("notes/a.md", "one\n")
    space.ok("register", instance="notes", paths=["a.md"])
    file.write_text("two\n")
    before = {**patched(space.root, "*** Update File: notes/a.md", "*** Move to: notes/b.md", "@@"),
              "hook_event_name": "PreToolUse"}
    answer = hook("codex", services, before)[0]["hookSpecificOutput"]
    assert answer["permissionDecision"] == "deny" and "+two" in answer["permissionDecisionReason"]
    assert hook("codex", services, before) == (None, "", 0)
