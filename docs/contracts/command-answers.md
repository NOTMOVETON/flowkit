# What does every command answer, and how is a refusal reported?

Every command gives a mapping of named fields. A success has `ok: true` and the fields of the command; a refusal has `ok: false` and `error` with a stable `code`, a `message` that says what to do next, and `details` for programs. On the command line a success is printed to standard output with exit code 0 and a refusal to standard error with exit code 1. The commands and their schemas are the same in a shell, as [MCP tools](mcp-server.md) and through `flowkit.kernel.api.dispatch`; only the wrapping of the answer differs.

## A success and a refusal

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
printf '# Датчик тока\n\nПоказания запаздывают на 5 мс.\n' > robotics/sensor.md
printf '# Расчёт\n' > robotics/calc.md
flowkit register robotics sensor.md calc.md
-->

<!-- run -->
```sh
flowkit map robotics
```

<!-- output -->
```
instance: robotics
folder: robotics
folders: []
files:
- path: calc.md
  id: calc
  type: note
  edition: 1
- path: sensor.md
  id: sensor
  type: note
  edition: 1
```

<!-- run: fails -->
```sh
flowkit map nowhere
```

<!-- output -->
```
error:
  code: unknown_instance
  message: No instance has the address 'nowhere'.
  details:
    address: nowhere
    known:
    - robotics
```

With `--json` both are one line on standard output, so a program reads a single stream and looks at `ok`:

<!-- run: fails -->
```sh
flowkit map nowhere --json
```

<!-- output -->
```
{"ok": false, "error": {"code": "unknown_instance", "message": "No instance has the address 'nowhere'.", "details": {"address": "nowhere", "known": ["robotics"]}}}
```

| Form | Success | Refusal |
|---|---|---|
| Command line | The field `text` alone if the command gives a text (`open`, `brief`, `wait`, `changed`), else all fields as YAML; without `ok` | YAML under `error:` on standard error |
| Command line with `--json` | One line of JSON with `ok: true` on standard output | One line of JSON with `ok: false` on standard output |
| MCP tool | The same text or YAML as one text content | `isError: true`, first the line `code: message`, then the details as YAML |
| `dispatch(…)` in Python | A dictionary with `ok: true` | A dictionary with `ok: false`; it does not raise for a refusal |

Where a command gives a text, the other fields are visible only with `--json`, for example `omitted` of `open` or `timed_out` of `wait`.

A refusal changes nothing that the command was asked to change. What a command does on the way, such as following a moved file during a check, may have happened; the contract of the command says so. A command for several notes or instances may succeed as a whole and report a trouble of one of them inside its answer, for example `check` under `problems`. So `ok: true` means that the command did its job, not that nothing needs attention.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Done |
| 1 | Refused, or the answer could not be printed because the reader of the pipe is gone |
| 2 | The command line is wrong: unknown command or option, missing argument, a value that is not YAML. The usage stands on standard error, also with `--json`; there is no `code` |
| 130 | Stopped with Ctrl+C |

`flowkit run` is the exception: it ends with the exit code of the [program](programs.md) it started.

<!-- run: fails -->
```sh
flowkit map
```

<!-- output -->
```
usage: flowkit map [options] INSTANCE [FOLDER]
flowkit map: error: the following arguments are required: INSTANCE
```

## Codes are stable, messages are not

A program and an instruction for agents may rely on `code` and on the names in `details`. The words of `message` may change with any version. All codes stand with their meaning in `flowkit/kernel/errors.py`, and a test compares this list with the codes that the kernel raises. The MCP server adds two of its own, `project_mismatch` and `project_required`.

Codes that any command can give:

| Code | Meaning | Repeat the same call? |
|---|---|---|
| `unknown_command` | No command has this name; only programs that call `dispatch` see it | No |
| `human_required` | Only a person in a terminal may run the command. The message has the exact line for them, with secret values replaced by `<value>` | No, [ask the person](human-commands.md) |
| `schema_validation` | An argument has the wrong type or range, or is unknown. `pointer` names it, `constraint` the broken rule | After correcting it |
| `project_not_found` | No `flowkit.yaml` in this folder or above, or not directly in `--root` | From the right folder |
| `project_not_approved` | A person has not approved the project on this machine | After `flowkit allow` |
| `file_error` | The system refused access to a file; `path` names it | After repairing the access |
| `store_busy` | Another process holds the local database or index for too long | Yes, as it is |
| `store_error` | The local database cannot be used | After reading the message |

They are examined in this order: the command, then whether a person is needed, the arguments, the project, its approval, and at last what the command itself requires. An agent that calls a command for people therefore gets `human_required` even if the arguments are wrong as well.

## Arguments on the command line

Three options belong to every command and may stand anywhere on the line before `--`, also as `--root=<folder>`:

| Option | Meaning |
|---|---|
| `--root <folder>` | The project. It must be the folder that holds `flowkit.yaml`. Without it FlowKit takes the nearest such folder from the current one upward |
| `--session <key>` | The [session key](session-keys.md) |
| `--json` | One JSON object instead of text |

`init` takes the given or the current folder and looks no further up. Commands about the user or the installed extensions work outside a project as well: `config`, `set-secret`, `extensions`, `validate`, `install`, `uninstall`, `approve`, `unapprove` and `fetch-model`.

Texts, switches and lists of texts are taken as they are. A list may be given as several words or by repeating the option. Every other argument is read as YAML: numbers, mappings such as `--inputs '{source: "Статья"}'`, and values such as those of `config` and `settings`. There `off` and `no` are texts, `true` is a switch and `5` a number; a text of digits needs quotes inside the argument, as in `'"5"'`. This gives two kinds of mistakes: text that is no YAML ends with exit code 2, and YAML of the wrong kind is refused by the kernel:

<!-- run: fails -->
```sh
flowkit map robotics --limit много
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'map/limit: ''много'' is not of type ''integer'''
  details:
    label: map
    pointer: /limit
    constraint: type
```

`flowkit help <command>` prints the arguments of a command, `flowkit --version` the version. The same arguments stand in the [command reference](../reference/commands/index.md).

## Long lists come in pages

Commands that list things take `--limit` (1 to 1000) and `--offset` (from 0) and say when something is missing:

<!-- run -->
```sh
flowkit map robotics --limit 1 --offset 1
```

<!-- output -->
```
instance: robotics
folder: robotics
folders: []
files:
- path: sensor.md
  id: sensor
  type: note
  edition: 1
total: 2
```

| Command | Shown without `--limit` |
|---|---|
| `map`, `links`, `state`, `notices`, `watchlist`, `assignments.resume` | 100 |
| `secrets` | 50 of each list |
| `check`, `problems` | 20 of each kind for one instance, 5 of each kind for all instances |
| `register`, `accept`, `revert` | Up to 20 notes one by one. With more, `summary` counts them by status and `notes` holds only those that need attention |

- `total` is the length of the one list, `counts` holds the length of each when there are several kinds. **Both appear only when something was left out.** An answer without them is complete.
- A list inside an entry, for example the notes that rely on one changed note, ends after 20. `<name>_not_shown` has the number of the others.
- With several kinds `--offset` counts in each of them separately.
- A page is taken from the state at the time of the call. If notes are registered between two calls, an entry can appear twice or be missed.

Not all numbers named `limit` are pages: [`search`](search.md) has its own `--limit` up to 100, no offset, and says `truncated`; in `assignments.attachment` limit and offset cut a text.

## Who may run a command

Each command has one audience. 49 are for agents, and people may use them too. 19 are for people only and refuse to run without an interactive terminal; [why, and which](human-commands.md). Two are run by programs, `merge-file` by git and `note-status` by the plugins; they work for anybody but are neither offered as tools nor mentioned to agents. `note-status <path> [--before-edit]` tells a plugin what one file is to the project: `instance`, `path`, `id`, `status`, `candidate` for an edit that may be registered without asking, and `outside` for one that was there before.

## How to detect a violation

Run the command with `--json`: the first line on standard output must be a JSON object with `ok`, the exit code 0 exactly when `ok` is true. A Python traceback, a refusal without a `code`, a code that is not in `errors.py`, or a shortened list without `total`, `counts` or `<name>_not_shown` is a defect.
