# How do I add a command?

You write one function, name it in one entry `Command` in the module of its area, and the command exists: in the shell, as a tool for agents and, after one run of a script, in the reference. This note adds `outline`, which shows the headings of a note, to a clone of FlowKit in `~/flowkit`.

Before you begin, decide where the command belongs. `outline` reads a note, so it goes to the commands about notes in `flowkit/kernel/commands/storage.py`. If a method needs something for its own work only, an operation of an extension is the better place: it needs no change of FlowKit.

<!-- setup
shim="$(command -v flowkit)"
repo="$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$shim")"
python="$(sed -n '1s/^#!//p' "$shim")"
mkdir -p ~/flowkit/tests ~/flowkit/docs/reference
cp -r "$repo/flowkit" "$repo/scripts" "$repo/pyproject.toml" ~/flowkit/
cp -r "$repo/tests/kernel" "$repo/tests/adapters" ~/flowkit/tests/
cp -r "$repo/docs/reference/commands" ~/flowkit/docs/reference/
find ~/flowkit -name __pycache__ -prune -exec rm -r {} +
sed -i "3s|'.*'|'$HOME/flowkit'|" "$shim"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$HOME/flowkit' exec '$python' -B \"\$@\""; } > "$(dirname "$shim")/python"
chmod +x "$(dirname "$shim")/python"
mkdir -p ~/trial && cd ~/trial
flowkit init
mkdir -p robotics/claims
printf '# Захват\n\n## Почему проскальзывает\n\nГладкая накладка.\n\n## Что проверить\n\n### Сила\n' > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
cd ~/flowkit
-->
## 1. Write the function and the entry

A command is a function `(kernel, session, args)` that returns a mapping. `args` has already been checked against the schema of the entry. This is the whole change, saved as `outline.patch` in the clone:

<!-- file: outline.patch -->
```diff
--- a/flowkit/kernel/commands/storage.py
+++ b/flowkit/kernel/commands/storage.py
@@ -19,1 +19,2 @@
+from ..io.content import read_content
 from ..io.files import project_lock
@@ -299,1 +300,14 @@
+def _outline(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
+    storage = open_storage(kernel)
+    target = storage.resolve(storage.project.instance(args["instance"]), parse_ref(args["ref"]))
+    path = join(target.instance.path, target.path)
+    found = read_content(kernel.root, path)
+    if found is None or found.data is None:
+        raise KernelError("missing_file", f"The file {path} cannot be read. `check` tells what happened to it.",
+                          path=path)
+    lines = found.data.decode("utf-8", errors="replace").splitlines()
+    return {"instance": target.instance.address, "note": target.entry.id, "path": path,
+            "headings": [line for line in lines if line.startswith("#")]}
+
+
 def _map(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
@@ -454,1 +468,4 @@
+    Command("outline", "Show the headings of a note, to choose what to read of a long one.",
+            arguments({"instance": _INSTANCE, "ref": _REF}, ["instance", "ref"]), _outline,
+            positional=("instance", "ref")),
     Command("map", "List the folders and notes of an instance.",
```

The function takes three steps that nearly every command has:

- `open_storage(kernel)` refuses a project that no person has approved, and opens the notes as they are on disk now.
- `resolve` turns the reference into a note. It knows ids, notes of other instances and editions, and it raises the right errors by itself.
- `read_content` reads a file inside the project without following links out of it.

The headings are found in the simplest way: a line that starts with `#`. It also takes such a line inside a block of code. Search has a function that knows better, but the area `search` lets others import only its `api.py`, and the architecture test would refuse it here: [Which part of the kernel may use which?](../architecture/layers.md)

The function only reads, so it takes no lock. A command that changes maps works inside `with changing(kernel, result) as storage:` in the same file; it holds the project lock and tells the observers afterwards.

The entry repeats the description and the schema of its neighbour `read`. `arguments(...)` closes the schema, so an argument that is not declared is refused before the function runs. `positional` lets a shell take both arguments without a flag. The description ends with a full stop and tells an agent when to use the command, because it is all that a tool list shows.

<!-- run -->
```sh
git apply outline.patch
```

## 2. Try it

Use a project outside the repository and a home of its own, as [How do I test a change of FlowKit without touching my own data?](test-a-change.md) describes. In `~/trial` there is a project with the instance `robotics` and the note `grip`:

<!-- run -->
```sh
cd ~/trial
flowkit outline robotics grip
flowkit outline --help | head -5
```

<!-- output -->
```
instance: robotics
note: grip
path: robotics/claims/grip.md
headings:
- '# Захват'
- '## Почему проскальзывает'
- '## Что проверить'
- '### Сила'
usage: flowkit outline [options] INSTANCE REF

Show the headings of a note, to choose what to read of a long one.

positional arguments:
```

`flowkit` stands here for the code of the clone: `uv run --project ~/flowkit python -m flowkit.adapters.cli outline robotics grip`. Nobody has written a parser or a help text. Both come from the entry.

## 3. Write the tests

A test calls the command through `dispatch` in a temporary project. The fixtures in `tests/kernel/conftest.py` and in the folder of the area give you the project: `one` has a connected instance `a`, `note` writes and registers a file, `ok` and `fails` call a command and check how it ends. Save this as `tests/kernel/storage/test_kernel_outline.py`:

<!-- file: ../flowkit/tests/kernel/storage/test_kernel_outline.py -->
```python
"""The headings of a note."""


def test_the_headings_come_in_order(one, note):
    note(one, "a", "x.md", "# Title\n\nText\n\n## Part\n")
    found = one.ok("outline", instance="a", ref="x")
    assert found["headings"] == ["# Title", "## Part"] and found["path"] == "a/x.md"


def test_a_note_without_a_file_says_what_to_do(one, note):
    note(one, "a", "x.md")
    (one.root / "a/x.md").unlink()
    assert "check" in one.fails("outline", "missing_file", instance="a", ref="x")["message"]


def test_an_unknown_note_is_refused(one):
    one.fails("outline", "unknown_note", instance="a", ref="nothing")
```

<!-- run -->
```sh
cd ~/flowkit
python -m pytest -q tests/kernel/storage/test_kernel_outline.py | grep -o "[0-9]* passed"
```

<!-- output -->
```
3 passed
```

In the clone the usual call is `uv run --project . --locked pytest tests/kernel/storage/test_kernel_outline.py`. The tests in `tests/kernel/commands/test_kernel_dispatch.py` look at the new entry too, without a change: that the description ends with a full stop, that each positional argument is declared, that the schema can be written as JSON.

## 4. Tell the tool list that it only reads

A client asks the person less often about a tool that changes nothing, if it knows that. This cannot be seen from the entry, so it is said in `flowkit/adapters/mcp/tools.py`: put `"outline"` into the set `READ_ONLY`. A command that only adds belongs into `ADDITIVE`. One that can take something away stays out of both; then the tool has no hint, which is the careful side.

<!-- run -->
```sh
sed -i 's/^READ_ONLY = frozenset({$/&\n    "outline",/' flowkit/adapters/mcp/tools.py
echo '{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}' | flowkit mcp > tools.json
python -c '
import json
tools = json.load(open("tools.json"))["result"]["tools"]
print(*(json.dumps([tool["name"], tool["annotations"]]) for tool in tools if "outline" in tool["name"]))'
```

<!-- output -->
```
["flowkit_outline", {"readOnlyHint": true, "destructiveHint": false, "openWorldHint": false}]
```

## 5. Write the reference and the documents

<!-- run -->
```sh
python scripts/gen_command_reference.py
grep -A2 '^## `outline`' docs/reference/commands/notes.md
```

<!-- output -->
```
## `outline`

Show the headings of a note, to choose what to read of a long one.
```

The script replaces what stands below the mark on each page and leaves the head to you. `tests/docs` fails as long as the pages are older than the table. Then describe the behaviour in the note that has this topic, here [What do read, map, types and links return?](../contracts/looking-up-notes.md), in the same commit.

**You are done when** the command answers in a shell, stands in the tool list and in the reference, and all tests pass, including those of the wrappers and of the documents.

## When a code is not in the list

Suppose a note without headings should be an error of its own, and you raise `no_headings`:

<!-- run: fails -->
```sh
sed -i 's/^    lines = found.data.decode.*/&\n    if not any(line.startswith("#") for line in lines):\n        raise KernelError("no_headings", "The note has no headings. Read it as a whole.")/' flowkit/kernel/commands/storage.py
python -m pytest -q tests/kernel/commands/test_kernel_dispatch.py > result.txt || { grep "Extra items" -A1 result.txt; exit 1; }
```

<!-- output -->
```
E         Extra items in the left set:
E         'no_headings'
```

The command itself works. The test fails because error codes are promises: agents and programs act on them, so each one stands in `CODES` in `flowkit/kernel/errors.py` with one line that says what it means. Add the line, and the test passes. The opposite is found too, a code in the list that nothing raises.

Ask first whether you need a new code. A reader has to do something different for each of them. `outline` can just as well answer with an empty list, and then nobody has to learn anything.

## Other kinds of commands

**For a person.** Give the entry `audience="human"` when it lets code run, gives a permission or changes something for all projects. `dispatch` then refuses everybody who is not at a terminal, and the command is in no tool list. Call `ask(kernel, …)` from `commands/consent.py` before anything is written, so that the person sees what they agree to. Add the name to the set `HUMAN` in `test_kernel_dispatch.py`; the test there compares both.

**For a program such as git.** `audience="tool"` hides it from agents and lets it run without a person.

**Outside a project.** `project="optional"` lets it run anywhere. Ask `kernel.has_project` before you use `kernel.root`.

**A long one.** Call `kernel.stop_if_cancelled()` in the loop, and before you note something as told. `kernel.progress(done, total, seconds)` shows a person how far it is.

**A list.** Use `paging()` and `cut()` from `commands/limits.py`, so that a thousand notes do not fill the memory of an agent.

**A new group.** Make a module in `flowkit/kernel/commands/` with its own `COMMANDS`, import it in `flowkit/kernel/api.py` and name it in `AREAS`. A title and the name of its reference page go into `GROUPS` in `scripts/gen_command_reference.py`; without them the name of the module is used.

What each field of the entry means, and what happens between the caller and your function, is in [How does one command go from its caller to its answer?](../architecture/command-path.md)
