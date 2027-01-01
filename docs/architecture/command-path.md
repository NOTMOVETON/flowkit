# How does one command go from its caller to its answer?

Every caller, the command line, the MCP server, a hook or a test, calls one function: `dispatch(name, arguments, session=…)` in `flowkit/kernel/api.py`. It finds the command in the table `COMMANDS`, checks who asks and what they pass, builds a `Kernel` for the project, runs the function of the command and returns a dictionary. The answer is always a dictionary with `ok`; `dispatch` turns every expected failure into one and does not raise it.

The table is the single declaration of a command. The shell interface, the MCP tools and the command reference are made from it, so none of them has a list of its own to keep in step.

## The declaration

An entry is an immutable object `Command` from `flowkit/kernel/commands/base.py`:

| Field | Meaning |
|---|---|
| `name`, `description` | As agents and people see them. A dot groups commands: `assignments.create` |
| `arguments` | JSON Schema of the arguments, closed: a key that is not declared is refused |
| `run` | The function `run(kernel, session, args)`; it returns a mapping |
| `audience` | `agent`: everybody. `human`: only a person at a terminal. `tool`: callable, but not offered to agents, because a hook or git calls it |
| `project` | `required`: stop when no project is found. `optional`: run without one; `kernel.has_project` is then false and `kernel.root` raises `project_not_found`. `new`: the command makes the project |
| `positional` | Arguments that the command line takes without a flag |
| `standing` | Only for a human command: a function that tells whether a person has allowed exactly this call for good |

The modules in `flowkit/kernel/commands/` each export a tuple `COMMANDS`. `api.py` names the modules in `AREAS`, joins their tuples when it is imported and raises `ValueError` if two commands have one name. After that the table cannot be changed.

## One call, step by step

Take `flowkit register robotics claims/grip.md --about "Why the gripper slips"`, typed by an agent in a shell.

1. **The wrapper reads its own form.** `adapters/cli/parser.py` has built an `argparse` parser from the table and turns the words into `register` and `{"instance": "robotics", "paths": ["claims/grip.md"], "about": "Why the gripper slips"}`. It also decides the session key. An MCP call arrives at the same point from a JSON message.
2. **`dispatch` finds the entry.** An unknown name is `unknown_command`, and the details list the known names.
3. **It checks the audience.** `register` is for agents, so nothing happens here. A human command without `human=True` ends with `human_required` and with the exact line a person can type.
4. **It checks the arguments** against the schema. A mistake is `schema_validation`.
5. **It finds the project.** Without `root` it looks for `flowkit.yaml` in the working folder and upwards. A given `root` must itself be the folder of the project, no search upwards happens.
6. **It builds the `Kernel`** and lets every module of `AREAS` register its parts, then the caller's own `setup`.
7. **It calls `run`.** `_register` in `commands/storage.py` checks through the kernel that a person approved the project, takes the project lock, lets storage do the work and returns a mapping.
8. **After the lock is released** the observers of changes run: search takes the new text into its index, notices are written, a change rule may fire. This belongs to storage and is described in [How does a change reach a session that is asleep?](events.md)
9. **`dispatch` closes the answer.** It puts `"ok": true` in front of the mapping and checks that all of it can be written as JSON.
10. **The wrapper prints it** in the form of its reader, and the command line ends with exit code 0.

<!-- setup
flowkit init
mkdir -p robotics && flowkit connect core robotics --name robotics --description "Wiki about robots"
mkdir -p robotics/claims && echo "# Захват" > robotics/claims/grip.md
bin="$(dirname "$(command -v flowkit)")"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$bin/flowkit")' exec '$(sed -n '1s/^#!//p' "$bin/flowkit")' \"\$@\""; } > "$bin/python"
chmod +x "$bin/python"
-->
The same path can be walked without any wrapper. `python` stands for the interpreter of the environment FlowKit is installed in, for example `uv run --project ~/flowkit python`. The folder has a project with the instance `robotics`.

<!-- file: path.py -->
```python
from flowkit.kernel.api import dispatch, dump

def show(name, arguments):
    answer = dispatch(name, arguments, session="reader")
    print(dump(answer if answer["ok"] else {name: answer["error"]["code"], "message": answer["error"]["message"]}))

show("register", {"instance": "robotics", "paths": ["claims/grip.md"], "about": "Why the gripper slips"})
show("register", {"instance": "robotics", "path": "claims/grip.md"})
show("revoke", {})
show("registr", {})
```

<!-- run -->
```sh
python path.py
```

<!-- output -->
```
ok: true
instance: robotics
notes:
- status: new
  path: claims/grip.md
  id: grip
  type: note
  about: Why the gripper slips
  edition: 1

register: schema_validation
message: 'register: Additional properties are not allowed (''path'' was unexpected)'

revoke: human_required
message: 'Only a person can run revoke, in an interactive terminal: flowkit revoke'

registr: unknown_command
message: Unknown command 'registr'.
```

The first call went the whole way. The second stopped at step 4 because the argument is called `paths`, the third at step 3 and the fourth at step 2. None of these three built a `Kernel`, so nothing of the project was read.

## What `Kernel` is

A `Kernel` is made for one command and thrown away with it. It holds what a command needs to know about its surroundings:

- `root`, `user` (the folders of the user), `config` and `approvals`;
- `author`, the session whose work the changes of this command are;
- `services`, which open the notes, the state and the search of the project;
- the lists and tables in which areas register, described in [Which parts of the kernel can be replaced, and where are they registered?](extension-points.md)

It opens things late. `kernel.project()` reads `flowkit.yaml` and all instances as they are on disk at that moment. `kernel.open_storage()` and `kernel.open_state(storage)` give new objects at every call. A command that has waited for the project lock therefore opens storage inside the lock and sees what others wrote before.

The callbacks of the caller are also here. `kernel.confirm(text)` shows a person what is about to happen and raises `not_confirmed` if they do not agree. `kernel.enter(prompt)` lets them type a secret. `kernel.progress(...)` reports how far a download is. `kernel.stop_if_cancelled()` raises `cancelled` when the caller has given the call up; commands ask it before they note anything as told.

## Who checks what

| Check | Where | Code when it fails |
|---|---|---|
| Form of the message or of the shell line | wrapper | of the wrapper: a JSON-RPC error, or the usage text and exit code 2 |
| The session key can be used | the MCP server for its calls; for others the kernel, when a command uses the key | `invalid_session` |
| The command exists | `dispatch` | `unknown_command` |
| A person is there, or allowed this call for good | `dispatch` | `human_required` |
| Names and types of arguments | `dispatch` | `schema_validation` |
| There is a project | `dispatch` | `project_not_found`, `invalid_path` |
| A person approved the project | the function of the command, through `kernel.require_approved()` | `project_not_approved` |
| The instance exists and is sound | project | `unknown_instance`, `broken_instance` |
| The request makes sense for these notes, state or code | the area | a code of the area |

The approval of the project is asked by the commands and not by `dispatch`. `status` has to work in a project that nobody has approved yet, because that is how its reader learns what to do. A new command that gives content of the project to an agent must call `kernel.require_approved()` itself, or open storage with `open_storage(kernel)` from `commands/storage.py`, which does it.

Whether a person is there is decided by the wrapper and believed by `dispatch`. The command line passes `human=True` only when input and output are a terminal, and a human command then shows its question through `confirm`; the few calls that ask nothing are in [What does a command for a person guarantee?](../contracts/human-commands.md) The MCP server and the hooks never pass it. The one way around a present person is `standing`: `flowkit run` for a service that a person has enabled. If `standing` cannot be decided, for example because the project does not load, the answer is `human_required` too.

## Errors on the way back

| What happened | What the caller gets |
|---|---|
| `KernelError` anywhere | `{"ok": false, "error": {"code", "message", "details"}}` |
| `OSError`, such as a missing permission or a full disk | the same with the code `file_error` and the path |
| Any other exception | it leaves `dispatch`: a mistake in the program, not an answer |

The last line is deliberate. A `KeyError` in a command must not look like a refusal that an agent could act on. A hook that meets it prints a line and lets the agent go on, the MCP server answers this one call with an internal error and stays connected, and the command line ends with a traceback.

Up to step 7 an error normally means that nothing happened: a command checks first and writes last. Step 8 runs after the notes are already in the map, so a failure there is no error of the command but a part of its answer. The example adds an observer that fails, through the argument `setup`:

<!-- file: late.py -->
```python
from flowkit.kernel.api import KernelError, dispatch, dump

def setup(kernel):
    def broken(changes):
        raise KernelError("store_busy", "The database is busy.")
    kernel.change_observers.insert(0, broken)

arguments = {"instance": "robotics", "paths": ["claims/sensor.md"], "about": "Which sensor sees the slip"}
print(dump(dispatch("register", arguments, session="reader", setup=setup)))
print(dump(dispatch("register", arguments, session="reader")))
```

<!-- run -->
```sh
echo "# Датчик" > robotics/claims/sensor.md
python late.py
```

<!-- output -->
```
ok: true
instance: robotics
notes:
- status: new
  path: claims/sensor.md
  id: sensor
  type: note
  about: Which sensor sees the slip
  edition: 1
effects:
- problem:
    code: store_busy
    message: 'The change is saved, but a step after it failed (store_busy): notices about it, events or its change rule may be missing, and repeating the command does not make up for them. `links` shows which notes rely on the changed one.'
    details:
      reason: The database is busy.

ok: true
instance: robotics
notes:
- status: unchanged
  path: claims/sensor.md
  id: sensor
  type: note
  about: Which sensor sees the slip
  edition: 1
```

The first answer names the note and, under `effects`, what failed after it was registered. The other observers were called all the same. Repeating is safe and gives `unchanged`, but it does not make up for what the failed observer would have done: for an unchanged note no observer is called, so notices or events of that edition are missing. Search is the exception, because it compares its index with the maps before every search, and it swallows its own failure in this step. A change rule whose operation fails has the `problem` in its own effect.

## What is made from the table

| Reader | Made by | Takes from the entry |
|---|---|---|
| A person or an agent in a shell | `adapters/cli/parser.py`, at every start | All commands. Positional arguments, `--flags`, help texts |
| An agent with a plugin | `adapters/mcp/tools.py`, when the server lists its tools | Only commands with the audience `agent`. The name becomes `flowkit_assignments_create`, the schema goes over as it is with the two arguments `_session` and `project_root` added |
| A reader of the documents | `scripts/gen_command_reference.py`, run by hand after a change | All commands; the result is [the command reference](../reference/commands/index.md) |

Two things do not follow from the table. The MCP server tells its client whether a tool only reads or only adds, and these two sets are lists in `adapters/mcp/tools.py`; a command in neither gets no such hint. The heads of the reference pages are written by hand. What a new command needs in each place is in [How do I add a command?](../scenarios/add-command.md)

## The same command from three callers

`register` from a shell, from a tool call and from the hook after an edit runs the same function with the same checks. What differs is what the wrapper adds: the session key, the project and the form of the answer. That is why a rule about notes belongs into the kernel. A rule that sits in the parser would hold in a shell and be missing in the plugin. Which duties do belong to the outer side is in [What does a wrapper do, and what does the kernel not leave to it?](wrappers.md)
