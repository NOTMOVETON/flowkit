# How do I test a change of FlowKit without touching my own data?

Set `FLOWKIT_HOME` to an empty temporary folder in every shell before any code of FlowKit runs, run the four test folders with `pytest`, and try the changed program by hand in a project outside the repository. With `FLOWKIT_HOME` set, approvals, installed extensions, secrets, settings and the cache of the program all lie in that folder, and your own stay as they are.

You need this as soon as you use FlowKit yourself on the computer where you change it. A test script without the variable would install its sample extensions for you, or approve a project that you have never seen.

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
## 1. Protect your own data

You are in a clone of the repository, here `~/flowkit`.

<!-- run -->
```sh
cd ~/flowkit
export FLOWKIT_HOME=$(mktemp -d)
flowkit config > /dev/null
echo "home: ${FLOWKIT_HOME:+a temporary folder}"
```

<!-- output -->
```
home: a temporary folder
```

The variable holds for this shell only. A second terminal, a script started by cron or a call by an agent that opens a new shell for each command needs it again. Write it into the same line or script as the command, and not only once at the beginning of your work.

`FLOWKIT_HOME` moves three folders of the user at once: settings with approvals and secrets, installed extensions, and the cache with downloaded models. What it does not move:

- **The project.** Notes, maps and state are changed where the project lies. Hence a trial project and not a real one.
- **Units of `systemd`.** `flowkit service-enable` writes them below the configuration folder of the user, whatever `FLOWKIT_HOME` says. Do not try this command by hand. The tests use a false `systemctl` and another `HOME`.
- **Settings of the environments.** Installing a plugin in Claude Code or Codex changes their own files.

## 2. Run the tests

```sh
export FLOWKIT_HOME=$(mktemp -d)
uv run --project . --locked pytest tests/kernel tests/adapters tests/extensions tests/docs
```

Name the four folders. A plain `pytest` also collects the files directly in `tests/` and the folder `tests/engine`, which belong to another, older program in the same repository.

| Folder | What fails there when something is wrong |
|---|---|
| `tests/kernel` | A command, a file format, a border between modules |
| `tests/adapters` | An option of the command line, a tool of the MCP server, a hook, a file of a plugin |
| `tests/extensions` | A text or an operation of Core, of `authoring` or of an example |
| `tests/docs` | An example in a document that prints something else now, a broken link, an old command reference |

While you work, run only what is near. The folders of `tests/kernel` have the names of the areas of the code, and `result.txt` tells what failed:

<!-- run -->
```sh
cd ~/flowkit
export FLOWKIT_HOME=$(mktemp -d)
python -m pytest -q tests/kernel/sessions > result.txt && echo "sessions: all passed"
python -m pytest -q tests/kernel/test_kernel_architecture.py > result.txt && echo "borders: all passed"
```

<!-- output -->
```
sessions: all passed
borders: all passed
```

The second file checks the borders and takes a second or two. Run it after every new import: [Which part of the kernel may use which?](../architecture/layers.md)

Every test gets its own `FLOWKIT_HOME`, its own `HOME` and an empty working folder from `tests/kernel/conftest.py`. You set the variable all the same, because it protects you from code that runs before a fixture, and from a new test that forgets one. The tests need neither network nor Claude Code nor Codex. One file, `test_kernel_search_quality.py`, needs real search models and is skipped unless `FLOWKIT_TEST_MODELS` names the folder with them.

## 3. Write a test for your change

A command is tested through `dispatch`, as wrappers call it, and not through its inner function. The fixture `project` is an approved empty project, `sample` has a small extension installed. Their methods `ok` and `fails` call a command and check the outcome. This is `tests/kernel/storage/test_kernel_two_folders.py`:

<!-- file: tests/kernel/storage/test_kernel_two_folders.py -->
```python
"""Notes of one name in two folders."""


def test_two_notes_of_one_name_get_different_ids(project):
    project.ok("connect", extension="core", folder="robotics")
    project.write("robotics/claims/grip.md", "# Grip\n")
    project.write("robotics/tests/grip.md", "# Test of the grip\n")
    done = project.ok("register", instance="robotics", paths=["claims/grip.md", "tests/grip.md"])
    assert [note["id"] for note in done["notes"]] == ["grip", "grip-2"]


def test_a_note_outside_the_instance_is_refused(project):
    project.ok("connect", extension="core", folder="robotics")
    project.write("elsewhere.md", "# Elsewhere\n")
    project.fails("register", "invalid_path", instance="robotics", paths=["../elsewhere.md"])
```

<!-- run -->
```sh
cd ~/flowkit
export FLOWKIT_HOME=$(mktemp -d)
python -m pytest -q tests/kernel/storage/test_kernel_two_folders.py | grep -o "[0-9]* passed"
```

<!-- output -->
```
2 passed
```

The first test covers what shall work, the second what shall be refused and with which code. A change needs both. Logic without files, such as a merge or a parser, gets a test of the function itself.

The methods call `dispatch(..., human=True)`, which answers for the person. That is right in a folder that the test throws away. **Never use it to approve something in a real project:** the question exists so that a person sees what they allow.

## 4. Try the program by hand

The command `flowkit` on your computer may be an installed version and not your clone. Name the clone:

```sh
export FLOWKIT_HOME=$(mktemp -d)
mkdir -p /tmp/trial && cd /tmp/trial
uv run --project ~/flowkit python -m flowkit.adapters.cli init
uv run --project ~/flowkit python -m flowkit.adapters.cli status
```

`init` is a command for people and asks in the terminal, so it does not work in a script or for an agent. An agent that changes FlowKit writes a short Python script for the trial project:

<!-- file: ../trial/prepare.py -->
```python
import os
from pathlib import Path

from flowkit.kernel.api import dispatch

assert os.environ.get("FLOWKIT_HOME"), "Set FLOWKIT_HOME to a temporary folder first."
root = Path.home() / "second-trial"
root.mkdir()
print(dispatch("init", {}, human=True, root=root)["ok"])
print(dispatch("connect", {"extension": "core", "folder": "robotics"}, human=True, root=root)["address"])
```

<!-- run -->
```sh
export FLOWKIT_HOME=$(mktemp -d)
cd ~/trial
python prepare.py
```

<!-- output -->
```
True
robotics
```

Keep the trial project outside the repository. Inside it FlowKit could take another folder for the project, and your trial files could end up in a commit.

If you try a wrapper, its hooks and its MCP server have to start your clone too. `FLOWKIT_BIN` names the program that the plugins for Claude Code and Codex start, and that programs of extensions are given.

## 5. What a change has to bring along

- Type hints, and a docstring on every public function. The code runs with Python 3.10. No code that nothing uses.
- A test for every command through `dispatch`, without network and without the real home folder.
- A new error code stands in `flowkit/kernel/errors.py`. Codes do not change afterwards, since wrappers and extensions compare them. The message says what to do next.
- The document that promises the behaviour, in the same commit. After a change of a command also `uv run --project . python scripts/gen_command_reference.py`.

**You are done when** the four folders pass, and the new test fails without your change. Check the second as well. A test that passes both ways proves nothing.

## When you forgot the variable

Suppose `python prepare.py` ran in a shell without it. The line with `assert` stops the script before it calls FlowKit:

<!-- run: fails -->
```sh
cd ~/trial
unset FLOWKIT_HOME
python prepare.py 2>&1 | grep Error
exit 1
```

<!-- output -->
```
AssertionError: Set FLOWKIT_HOME to a temporary folder first.
```

Without such a line the trial would have written into `~/.config/flowkit` and `~/.local/share/flowkit`. Nothing of yours is overwritten by that, but there is an approval of a folder that you will delete, and perhaps an extension that you did not want. Take them back with `flowkit revoke` in the trial project and `flowkit uninstall <id>@<version>`. Do not remove the two folders as a whole: your real approvals and secrets are in them.
