import json
import os
from pathlib import Path
import time

import pytest

from flowkit.adapters.common.bindings import Binding, Bindings
from flowkit.adapters.common.budget import Budget, fit_lines
from flowkit.adapters.common.edits import Edit, edited_file, edits_in_patch
from flowkit.adapters.common.payload import InvalidPayload, read_object
from flowkit.adapters.common.projects import find_root, is_approved, session_root
from flowkit.adapters.common.sessions import agent_key, host_session, valid_key
from flowkit.kernel import api


def test_every_agent_has_its_own_key():
    keys = [agent_key("claude", "s"), agent_key("claude", "s", "a"), agent_key("claude", "s", "b"),
            agent_key("codex", "s")]
    assert keys == ["claude:s", "claude:s:a", "claude:s:b", "codex:s"]


@pytest.mark.parametrize("value", [None, 5, "", "a b", "a\n", "x" * 257])
def test_unusable_identifiers_give_no_key(value):
    assert not valid_key(value)
    assert agent_key("claude", value) is None
    assert agent_key("claude", "s", value) is None


@pytest.mark.parametrize("transcript", [None, "", 42, "relative.jsonl", "/bad\nname", "/dir/.secrets/record.jsonl",
                                        "/dir/../record.jsonl"])
def test_unusable_transcripts_are_left_out(transcript):
    assert host_session("codex", "conversation", transcript) == {"host": "codex", "id": "conversation"}


def test_bindings_survive_the_process_but_not_the_project(space, tmp_path):
    folder = tmp_path / "sessions"
    Bindings(folder).save("k", Binding(space.root, "/work"))
    assert Bindings(folder).find("k") == Binding(space.root, "/work")
    assert Bindings(folder).find("other") is None
    file, = folder.iterdir()
    assert file.stat().st_mode & 0o077 == 0 and folder.stat().st_mode & 0o077 == 0
    (space.root / "flowkit.yaml").unlink()
    assert Bindings(folder).find("k") is None


def test_old_and_damaged_bindings_are_forgotten(space, tmp_path):
    folder = tmp_path / "sessions"
    bindings = Bindings(folder)
    bindings.save("old", Binding(space.root))
    old, = folder.iterdir()
    os.utime(old, (0, time.time() - 40 * 24 * 3600))
    bindings.save("new", Binding(space.root))
    assert not old.exists() and bindings.find("new")
    next(folder.iterdir()).write_text("{")
    assert bindings.find("new") is None


def test_an_unwritable_folder_does_not_stop_a_session(space, tmp_path):
    blocked = tmp_path / "file"
    blocked.write_text("")
    Bindings(blocked).save("k", Binding(space.root))
    assert Bindings(blocked).find("k") is None


def test_the_nearest_project_counts(space):
    inner = space.write("notes/deep/er/a.md", "a").parent
    assert find_root(inner) == space.root
    space.write("notes/deep/flowkit.yaml", "format: 2\n")
    assert find_root(inner) == space.root / "notes/deep"
    assert find_root(space.root / "missing") is None
    assert find_root(space.root.parent) is None and find_root(None) is None


def test_a_binding_wins_over_the_folder(space, services, tmp_path):
    other = tmp_path / "other"
    api.dispatch("init", {}, human=True, root=other)
    assert session_root(services, "k", other) == other
    services.bindings.save("k", Binding(space.root))
    assert session_root(services, "k", other) == space.root


def test_approval_is_known_even_for_a_broken_project(space, services):
    assert is_approved(services.dispatch, space.root)
    space.write("flowkit.yaml", "format: nonsense\n")
    assert is_approved(services.dispatch, space.root)
    api.dispatch("revoke", {}, human=True, root=space.root)
    assert not is_approved(services.dispatch, space.root)
    assert not is_approved(services.dispatch, space.root.parent)


def test_long_messages_are_cut_between_lines():
    budget = Budget(12, "bytes")
    assert fit_lines("short", budget, "END") == "short"
    assert fit_lines("one\ntwo\nthree\nfour", budget, "END") == "one\ntwo\nEND"
    assert fit_lines("a line that is far too long", budget, "END") == "END"


def test_budgets_count_like_the_hosts():
    assert Budget(3).holds("я🙂") and not Budget(2).holds("я🙂")
    assert Budget(6, "bytes").holds("я🙂") and Budget(10, "bytes").without("я🙂") == 4


def test_files_of_a_patch(tmp_path):
    patch = """*** Begin Patch
*** Add File: new.md
+*** Add File: only text.md
*** Update File: notes/a.md
@@
-old
+new
*** Update File: b.md
*** Move to: deep/c.md
@@
 *** Update File: context.md
*** Delete File: gone.md
*** Update File: /elsewhere/d.md
*** End Patch
"""
    assert edits_in_patch(patch, tmp_path) == [
        Edit(tmp_path / "new.md"), Edit(tmp_path / "notes/a.md"),
        Edit(tmp_path / "deep/c.md", tmp_path / "b.md"), Edit(Path("/elsewhere/d.md"))]
    assert edits_in_patch("echo hello", tmp_path) == []


def test_file_of_an_editing_tool(tmp_path):
    assert edited_file({"file_path": str(tmp_path / "x/../a.md"), "content": ""}, tmp_path) == [Edit(tmp_path / "a.md")]
    assert edited_file({"notebook_path": "n.ipynb"}, tmp_path) == [Edit(tmp_path / "n.ipynb")]
    assert edited_file({"file_path": 5}, tmp_path) == [] == edited_file({}, tmp_path)


@pytest.mark.parametrize("text", ["", "[]", "{", '{"a": 1, "a": 2}', '{"a": NaN}', '{"a": 1e999}', "[" * 100_000])
def test_ambiguous_json_is_refused(text):
    with pytest.raises(InvalidPayload):
        read_object(text)
    assert read_object(json.dumps({"a": 1.5})) == {"a": 1.5}
