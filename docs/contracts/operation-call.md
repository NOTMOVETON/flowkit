# What does an operation receive, and what may it return?

An operation is a Python file of an extension that answers one request. FlowKit starts it as a process of its own, gives it one JSON object on standard input with `inputs`, `state` and `system`, and expects one JSON object on standard output with `result` and, if it wants to change something, `state` and `files`. FlowKit checks both sides against contracts, and stores a new state only when the whole answer is right. An operation is started by `flowkit call` or by a [change rule](change-rules.md), in both cases only after a person [approved the code](approvals.md).

How to write one is in [How do I write an operation?](../scenarios/write-operation.md), when an operation is the right thing at all in [Is it an operation or a program?](../concepts/operation-and-program.md). What happens when a request is repeated or others change the state in the meantime has [a note of its own](operation-conflicts.md).

## The declaration

```yaml
operations:
  add:
    description: Записать измерение и вернуть среднее
    inputs: contracts/value.yaml
    outputs: contracts/average.yaml
    handler: operations/add.py
    timeout: 20
    secrets: [service-token]
```

`description`, `inputs`, `outputs` and `handler` are required. `timeout` is a number of seconds from 1 to 300, by default 10. `secrets` names the needs of the extension whose values this operation gets ([How does code get a secret](secret-delivery.md)). All fields are described in [What may stand in extension.yaml?](extension-yaml.md).

An agent finds the operations of a skill in the text of the skill, with their contracts, when the skill lists them under `operations`. `flowkit brief <instance>.<operation>` shows the contract of any operation.

## An example

The extension `lab` keeps the measurements of a stand as a document. Its operation `add` appends a value and refuses values above the limit of the stand.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/contracts lab/operations
echo "Измерь ток и запиши его операцией add." > lab/measure.md
-->

<!-- file: lab/extension.yaml -->
```yaml
format: 2
id: lab
version: 1.0.0
description: Измерения на стенде
skills:
  measure: {description: Измерить ток привода, instructions: measure.md, operations: [add]}
state:
  stand: {kind: document, schema: contracts/stand.yaml}
operations:
  add:
    description: Записать измерение и вернуть среднее
    inputs: contracts/value.yaml
    outputs: contracts/average.yaml
    handler: operations/add.py
```

<!-- file: lab/contracts/stand.yaml -->
```yaml
properties:
  limit: {type: number}
  values: {type: array, items: {type: number}}
```

<!-- file: lab/contracts/value.yaml -->
```yaml
required: [value]
properties:
  value: {type: number, description: Ток в амперах}
```

<!-- file: lab/contracts/average.yaml -->
```yaml
required: [accepted]
properties:
  accepted: {type: boolean}
  average: {type: number}
  reason: Почему значение не принято
```

<!-- file: lab/operations/add.py -->
```python
import json
import sys

request = json.load(sys.stdin)
value = request["inputs"]["value"]
stand = request["state"]["stand"]

if value > stand.get("limit", 10):
    answer = {"result": {"accepted": False, "reason": "больше предела стенда"}}
else:
    stand["values"] = [*stand.get("values", []), value]
    average = sum(stand["values"]) / len(stand["values"])
    answer = {"result": {"accepted": True, "average": average}, "state": {"stand": stand}}

json.dump(answer, sys.stdout)
```

<!-- setup
flowkit connect ./lab robotics/lab
flowkit approve --path ./lab
flowkit set robotics.lab stand limit=5
-->

<!-- run -->
```sh
flowkit call robotics.lab add '{value: 2.4}' --request-id first
flowkit call robotics.lab add '{value: 2.8}' --request-id second
```

<!-- output -->
```
accepted: true
average: 2.4
saved:
- stand
accepted: true
average: 2.5999999999999996
saved:
- stand
```

The answer of the command is the `result` of the operation, with `saved` added: the names of the state parts that changed.

## What the operation receives

Because the interface is plain JSON, a handler can be tried without FlowKit. This is a complete request:

<!-- run -->
```sh
echo '{"inputs": {"value": 3.8},
  "state": {"stand": {"limit": 5, "values": [2.4, 2.8]}},
  "system": {"instance": "robotics.lab", "folder": "/home/you/wiki/robotics/lab", "root": "/home/you/wiki"}}' |
  python3 lab/operations/add.py
```

<!-- output -->
```
{"result": {"accepted": true, "average": 3.0}, "state": {"stand": {"limit": 5, "values": [2.4, 2.8, 3.8]}}}
```

The object has always these three keys and no other:

| Key | Type | Content |
|---|---|---|
| `inputs` | Object | The fields of the `inputs` contract, checked. Where each value comes from is in the next table |
| `state` | Object: name of a part → its content | Every part of the instance that is switched on, whole. An empty part is `{}`. Works and records are objects by name, a document is the object itself |
| `system.instance` | Text or `null` | The address of the instance |
| `system.folder` | Text or `null` | The absolute path of the folder of the instance |
| `system.root` | Text | The absolute path of the project |

`system.instance` and `system.folder` are `null` only in a call [without an instance](#without-an-instance).

| Field in `inputs` | Value |
|---|---|
| Passed by the caller | As passed. This wins over a setting |
| Named under `settings` in the contract | That of the instance, else the default of the contract |
| Named under `system` in the contract | Filled by FlowKit. `call.mode` is `human` for `flowkit call` and `agent` otherwise |
| Neither passed nor filled | The key is missing |

The caller is not always an agent with `call`. A [change rule](change-rules.md) passes `path`, `id`, `event` and `edition`. An operation that is `migrate` gets `from` and `to` during an [upgrade](upgrading-extensions.md), and `state` then holds the parts as the old version declared them, those that are switched off too.

The inputs are checked like the brief of a skill ([How is the input or output of a skill described?](contract-files.md)): a missing or superfluous field gives `schema_validation`, a value for a system field `system_input`, a required system field that the project has no value for `missing_system_value`, a reference to a note that does not exist `unknown_note`. The operation is not started then.

FlowKit sets no limit on the size of the request. Dates in the state are text, `"2027-01-05"`.

**The process**

| | |
|---|---|
| Interpreter | The Python that runs FlowKit, in isolated mode: `PYTHONPATH` and packages in the folder of the user are ignored, no bytecode is written, UTF-8 everywhere |
| Working folder | The folder of the extension, not that of the instance |
| Imports | The standard library, what is installed next to FlowKit, then files beside the handler and in the folder of the extension. A file named like a standard module does not replace it |
| Environment | Only the secrets of this operation. No `PATH`, no `HOME`; the interpreter itself may add a variable about the locale |
| Rights | Those of the user. **An operation is not locked in**: it can read and write files and use the network |

A package that lies next to FlowKit today is no promise. An extension that needs a library should bring it in its own folder.

Without `PATH`, Python finds another program only in `/bin` and `/usr/bin`. Start others by their absolute path, or set `PATH` yourself. FlowKit gives the operation no command to change notes or maps; an operation that writes files names them under `files` (below).

## What it returns

| Key | Type | Required | Meaning |
|---|---|---|---|
| `result` | Object | Yes, `{}` if there is nothing to say | The answer, which has to fit the `outputs` contract. The names `ok`, `replayed` and `saved` belong to FlowKit |
| `state` | Object: name of a part → object | No | New content of parts. Each part is the **complete** new content, not a difference: a record that is missing in it is deleted. Leave out parts that do not change |
| `files` | List of texts | No | Paths of the files it wrote, relative to the folder of the instance |

Any other key is refused. The output must be one strict JSON object: no text before or after it, no key twice, no `NaN` or `Infinity`. Use standard error for messages. If the text of a delivered secret stands in the answer, FlowKit [replaces it](secret-delivery.md) before the checks.

A returned part is checked as a whole: each record and the document against its contract, works against the [rules for their form](works-yaml.md). What it changed in `parent` and `after` must name existing works and make no circle, and a new work cannot take the name of a closed one, [as for `set`](works.md). An operation **cannot close a work**: it may change `now` or `status: paused`, but `done` and `cancelled` are refused, because closing also writes the archive. Ask the agent to close it with `set`.

FlowKit compares the parts with what it gave. An equal part is not written and does not appear in `saved`; when nothing changed, `saved` is missing. A changed order of works counts as a change, since it is their queue.

`files` matters after a change rule: FlowKit registers those files, so the change that the operation made itself is not taken for the edit of a person ([Which change rule applies to a file](change-rules.md)). After `flowkit call` FlowKit only checks that the paths are in order, and does nothing more with the list. Name written files in the `result`, so the agent can register them.

## A refusal that is expected

An operation that cannot do what was asked, but is not broken, says so in its `result`, with fields that its contract declares:

<!-- run -->
```sh
flowkit call robotics.lab add '{value: 7}' --request-id third
```

<!-- output -->
```
accepted: false
reason: больше предела стенда
```

The command succeeds (exit code 0), the caller reads the reason, and nothing is stored, because the answer had no `state`. An exit code other than 0 is for failures of the program: the caller then gets a trace instead of a reason, and the result is lost.

## When it fails

Suppose the handler stops with an error when the stand has no limit yet:

<!-- run: fails -->
```sh
sed -i 's/^stand = .*/&\nif "limit" not in stand:\n    sys.exit("У стенда нет предела: поле limit пусто")/' lab/operations/add.py
flowkit set robotics.lab stand limit= > /dev/null
flowkit call robotics.lab add '{value: 3}' --request-id fourth
```

<!-- output -->
```
error:
  code: handler_failed
  message: The operation ended with the exit code 1.
  details:
    exit_code: 1
    stderr: 'У стенда нет предела: поле limit пусто'
```

`stderr` holds the last 4096 bytes of what the process wrote to standard error, where Python puts the cause of a trace. When there was more, `stderr_cut` says how much: `The last 4096 of … bytes.` Text on standard error of a successful operation is thrown away.

| Code | Cause |
|---|---|
| `handler_failed` | The process could not be started, ended with an exit code other than 0 (`exit_code`), or wrote more than 1 MiB to standard error |
| `handler_timeout` | It did not finish within its `timeout`. FlowKit ends the process and all processes of its group, also when only a child it started still holds the output open |
| `invalid_proposal` | The output is larger than 1 MiB, is not one strict JSON object, has another key, a `result` with a reserved name, or a `state` or `files` of the wrong form |
| `schema_validation` | The `result` or a returned part does not fit its contract; `label` and `pointer` name the place |
| `unknown_part`, `part_disabled` | The answer has a part that the extension does not declare, or that the instance switched off |
| `invalid_value`, `invalid_fields` | A returned list of works breaks the form of works |
| `unknown_work`, `work_cycle`, `work_closed` | A returned work names a `parent` or a work in `after` that does not exist or would wait for itself, or a new one has the name of a closed one |
| `invalid_path` | A path in `files` that is not relative or leads out of the instance |

After each of them **the state is as it was**, and the request leaves no receipt, so the same `--request-id` may be used again. What the process did outside the state remains: a file it wrote, a message it sent. FlowKit cannot undo that. An operation that does such things should do them last, or be able to recognize that they are done already.

Before the start these can happen: `unknown_operation` (`known` lists them), `code_not_approved` with the command for the owner, and the errors of [secrets](secret-grants.md). Nothing has run then.

## Without an instance

`flowkit call ext:<extension> <operation>` runs an operation of an installed extension that is not connected here.

- `state` is `{}`, and `system.instance` and `system.folder` are `null`. `system.root` is the project.
- An answer with `state` is refused with `invalid_proposal`: there is nowhere to keep it.
- Settings have the defaults of the contract, since no instance has changed them.
- A required secret cannot be granted without an instance, so such an operation gives `secret_not_granted`.
- `--from <instance>` says for which instance the call is made. The extension must then be [visible](visibility.md) from it, otherwise `not_visible`.
- The address has no skill: `ext:lab.measure` gives `invalid_request`.

Receipts work as with an instance.

## What a call does not do

It does not make the agent wait in a queue behind other operations: two operations of one project may run at the same time, and the project is not locked while they do. It does not tell the caller about progress; the answer comes at the end. And it is no way to keep something running; for that there are [programs](programs.md). When the operation ends, FlowKit ends all processes that it started and left behind. A child that keeps the output of the operation open makes FlowKit wait for it until the `timeout`. Only a process that leaves the process group, for example with `start_new_session`, goes on, and nobody lists it or stops it.
