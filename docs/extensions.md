# Writing an extension

An extension is a folder with `extension.yaml` and the files it names. It holds a method and no data of a user. This guide builds one, `decisions`, which prepares a decision and records it. Every step is a working extension. All fields are listed in [File formats](reference/formats.md#extensionyaml).

You do not have to write by hand. The bundled extension `authoring` leads an agent through the same work: run `flowkit connect authoring authoring` and ask "make an extension out of the way we take decisions".

- [The smallest extension](#the-smallest-extension)
- [Briefs and results](#briefs-and-results)
- [Texts an instance may replace](#texts-an-instance-may-replace)
- [Types, relations, layout](#types-relations-layout)
- [State](#state)
- [Operations](#operations)
- [Secrets](#secrets)
- [Programs](#programs)
- [Change rules](#change-rules)
- [Calling other skills](#calling-other-skills)
- [New versions and `migrate`](#new-versions-and-migrate)
- [Checking and trying](#checking-and-trying)
- [Porting instructions or a skill](#porting-instructions-or-a-skill)
- [Handing it out](#handing-it-out)
- [Examples to read](#examples-to-read)

## The smallest extension

Work in a project, so that you can try each step at once:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
```

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
```

<!-- file: extensions/decisions/instructions/decide.md -->
```markdown
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
```

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
```

<!-- output -->
```
address: choices
path: choices
extension: decisions@1.0.0
reconnected: false
working: true
```

The instance is in **working mode**: FlowKit reads the folder directly, so an edit counts at once and no version has to be raised. `flowkit open choices.decide --inputs '{task: "..."}'` shows what an agent gets.

Agents choose a skill by its `description` alone. Say which result it gives.

## Briefs and results

A skill has one input, the brief, and one result. Without contracts of its own it takes the brief of Core (`task`, `context`, `scope`, `criteria`) and returns `result`. Write contracts when callers have to know more:

<!-- file: extensions/decisions/contracts/question.yaml -->
```yaml
# A question that needs a decision.
required: [question]
properties:
  question: What has to be decided
  context: The situation, what we see, what we expect, what was tried
  options: Options that are already known
  based_on: {type: array, items: {type: string, format: reference}, description: Notes to start from}
  depth: {type: string, enum: [quick, normal, deep], description: How far to compare}

system:
  code: instance.project.code
  mode: call.mode

settings:
  depth: normal
```

<!-- file: extensions/decisions/contracts/recommendation.yaml -->
```yaml
# What the caller goes on working with.
required: [recommendation, reasons]
properties:
  recommendation: The option to take
  reasons: Why, with the evidence
  note: Address of the note, if one was written
```

The agent sees a contract as you wrote it, with the comments.

- A plain text as the value of a field is its description and allows any value that is not empty. A mapping is JSON Schema for this field.
- **`required`**: ask only for the main field. What the skill can find out or assume is optional.
- **`system`** fields are filled by FlowKit; passing one is an error. `code` stays out when the instance names no code. `mode` is `human` in a conversation and `agent` in an assignment, where nobody can be asked.
- **`settings`** give a default that an owner can change for an instance. The value comes from the brief, else from the instance, else from here.
- `format: reference` marks the name of a note. FlowKit refuses a name it does not find.
- Every result may also have `brief`, `assumptions` and `open_questions`. Do not declare them.

A caller that sends too little does not fail: the instructions `core.framing` tell the agent to ask a person, to go on with stated assumptions, or to return the brief as unusable. For a big job add a skill `frame` whose `outputs` is the brief of the big skill; it turns a short request into a full brief.

## Texts an instance may replace

`instructions` can be a file or a list of named texts, called assemblies. An owner can replace a named text for one instance, so give a name to each part where teams differ: the form of the answer, the criteria, the way of delivery.

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
entry: order

assemblies:
  order: {text: "Collect questions first, then decide them one by one with the skill `decide`."}
  method: {file: instructions/decide.md}
  criteria: {text: "Compare by effort, risk and how hard it is to go back."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    inputs: contracts/question.yaml
    outputs: contracts/recommendation.yaml
    instructions: [core.framing, method, criteria, core.write_note]
```

- `core.<name>` includes a text of Core: `core.framing` (what to do with a brief), `core.write_note`, `core.flowkit`, `core.behaviour`, `core.initialize`.
- `entry` is what every session gets when it enters an instance. Keep it to the order of work.
- `{{task.question}}` in an instruction inserts a field of the brief. The whole brief is shown above the instructions anyway.

The owner of an instance then writes:

<!-- file: choices/instance.yaml -->
```yaml
format: 1
extension: decisions
description: Решения по роботу
settings: {depth: quick}
skills:
  decide:
    add: Для каждого варианта назови цену ошибки.
    replace:
      criteria: {text: "Сравнивай по задержке и по надёжности."}
```

<!-- run -->
```sh
flowkit rules choices --check
flowkit open choices.decide --inputs '{question: "Какой DDS взять?"}'
```

<!-- output -->
```
question: Какой DDS взять?
```

What the skill takes and returns, the meaning of types and relations, and the code of operations cannot be changed in an instance. A renamed assembly breaks the instances that replace it, so treat names as part of your interface.

## Types, relations, layout

A type says what a note is, when to write one and how it looks. A relation says what a link means and which way it points. `layout` is the first set of folders.

```yaml
types:
  decision:
    description: One decision with its reasons and the options that were rejected
    when: A question was decided
    template: templates/decision.md

relations:
  replaces: {description: "The source is in force instead of the target. From the new decision to the old one.", from: [decision], to: [decision]}

layout:
  decided: Decisions, one note for each
```

- Add a type only if agents have to find such notes, link them by rule or treat them differently. `core.note` fits everything else.
- Core has the relations `based_on`, `part_of`, `requires`, `refines`, `illustrates` and `about`. `from` and `to` accept types of your extension and `core.note`; without them any note is allowed.
- `layout` is copied into the map when an instance is connected and is never applied again. From then on the owner decides about folders. An instance that already exists does not get it.

## State

State is what a method must remember between sessions. Notes, decisions and long texts do not belong there.

| Kind | Use it for | Declared as |
|---|---|---|
| works | Anything started, interrupted and finished | `works: core.works`, or `{include: core.works, fields: {<name>: <description>}}` for fields of your own |
| records | A list of named entries of one form | `{kind: records, fields: <contract>}` |
| document | One YAML document | `{kind: document, schema: <contract>}` |

Agents change every kind with `flowkit set`, so state alone needs no code.

<!-- file: extensions/decisions/contracts/question-record.yaml -->
```yaml
# One question in the list.
required: [question, status]
properties:
  question: What has to be decided
  status: {type: string, enum: [waiting, deciding, decided], description: Where it stands}
  urgent: {type: boolean, description: Before all others}
```

## Operations

Write an operation when a step has to come out the same every time. This one takes the next question from the list:

<!-- file: extensions/decisions/contracts/nothing.yaml -->
```yaml
# This operation needs no input.
properties: {}
```

<!-- file: extensions/decisions/contracts/next.yaml -->
```yaml
# The question to decide now.
required: [found]
properties:
  found: {type: boolean, description: Whether a question is left}
  name: Name of the record
  question: What has to be decided
```

<!-- file: extensions/decisions/operations/next.py -->
```python
import json
import sys

request = json.load(sys.stdin)
questions = request["state"].get("questions", {})
waiting = [name for name, item in questions.items() if item["status"] == "waiting"]
waiting.sort(key=lambda name: not questions[name].get("urgent", False))
if waiting:
    name = waiting[0]
    questions[name]["status"] = "deciding"
    answer = {"result": {"found": True, "name": name, "question": questions[name]["question"]},
              "state": {"questions": questions}}
else:
    answer = {"result": {"found": False}}
json.dump(answer, sys.stdout)
```

The complete manifest now:

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
entry: order

assemblies:
  order: {text: "Collect questions first, then decide them one by one with the skill `decide`."}
  method: {file: instructions/decide.md}
  criteria: {text: "Compare by effort, risk and how hard it is to go back."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    inputs: contracts/question.yaml
    outputs: contracts/recommendation.yaml
    instructions: [core.framing, method, criteria, core.write_note]
    operations: [next]

operations:
  next:
    description: Return the next waiting question, urgent ones first, and mark it as being decided
    inputs: contracts/nothing.yaml
    outputs: contracts/next.yaml
    handler: operations/next.py

types:
  decision:
    description: One decision with its reasons and the options that were rejected
    when: A question was decided
    on_change: {hint: "Check the notes and works that rely on this decision."}

relations:
  replaces: {description: "The source is in force instead of the target. From the new decision to the old one.", from: [decision], to: [decision]}

layout:
  decided: Decisions, one note for each

state:
  works: core.works
  questions: {kind: records, fields: contracts/question-record.yaml}
```

A person approves the folder once, in a terminal. Later edits of the code run without another question.

<!-- run -->
```sh
flowkit approve --path extensions/decisions
flowkit set choices questions.dds question="Какой DDS взять?" status=waiting
flowkit set choices questions.rtos question="Нужна ли RTOS?" status=waiting urgent=true
flowkit call choices next '{}' --request-id first
```

<!-- output -->
```
found: true
name: rtos
question: Нужна ли RTOS?
saved:
- questions
```

The handler reads one JSON object from standard input and writes one to standard output.

| Input | Content |
|---|---|
| `inputs` | The input, checked against the contract, with system fields and settings filled in |
| `state` | All state parts of the instance; empty in a call through `ext:` |
| `system` | `instance`, `folder` and `root`; the first two are null in a call through `ext:` |

| Output | Content |
|---|---|
| `result` | The answer, checked against the contract |
| `state` | Optional. Each part that changes, complete. Parts that stay the same are left out |
| `files` | Optional, for an operation of a [change rule](#change-rules). Paths of the notes it wrote, relative to the instance folder |

- The process has isolated Python, no environment variables but its [secrets](#secrets), the extension folder as its working directory, 10 seconds unless `timeout` says up to 300, and 1 MiB for its output. Use the standard library only.
- Return an expected refusal in `result`. When the process fails, the caller gets the exit code and the end of standard error.
- The project is not locked while an operation runs, and other sessions may change the state meanwhile. Changes to different fields are combined; if both changed the same field, the call fails with `state_changed` and nothing is stored.
- `--request-id` makes a repeated call safe: the same id returns the stored answer with `replayed: true` instead of running again. Files the handler writes itself are not undone when something fails.

## Secrets

If an operation needs a key, a password or a login file, the extension says what it needs, never the value or where a user keeps it:

```yaml
operations:
  publish:
    description: Send a decision to the board of the team
    inputs: contracts/decision.yaml
    outputs: contracts/published.yaml
    handler: operations/publish.py
    secrets: [board-key, board-login]

secrets:
  board-key: {description: Key of the board with the right to write}
  board-login: {description: Login file of the board, as: file, required: false}
```

The handler finds them in its environment, the only variables that FlowKit puts there:

```python
key = os.environ["FLOWKIT_SECRET_BOARD_KEY"]              # as: value, the text
login = os.environ.get("FLOWKIT_SECRET_BOARD_LOGIN_FILE")  # as: file, the absolute path
```

- `as: file` is for what other programs read as a file: SSH keys, JSON, configurations.
- Without a required secret the operation does not start, and the error tells the person what to run. Without an optional one the variable is absent.
- The owner stores the secret, may choose [another name](using.md#secrets) for an instance, and allows it. Name a need after its purpose, and list it only for the operations that use it: when a new version gives it to other operations, the owner is asked again.
- A [program](#programs) lists its needs in the same way and finds them in the same variables.
- A call through `ext:` has no instance and gets no secrets; nor does `migrate`.
- Do not return, print or store a secret or a part of it. FlowKit replaces its exact text in the answer and in the error text by `[secret]`, but it does not see what you write into files or send away.

The smallest working case is the example [`signature`](../examples/extensions/signature/extension.yaml).

## Programs

An operation answers one call and ends. Something that keeps running, such as a page that shows the works of an instance or a program that fetches mail, is a program:

```yaml
programs:
  board:
    description: A page in the browser with the works and the queue
    run: [python3, programs/board.py]
    url: http://127.0.0.1:8321/
```

A person starts it with `flowkit run <instance> board`, or keeps it running [as a service](using.md#programs-of-extensions). Agents see it in `flowkit programs` and cannot start it. An extension has no schedules.

The program runs in the folder of the instance, with the terminal and the environment of the person, any packages of theirs, and no time limit. In addition it gets:

| Variable | Content |
|---|---|
| `FLOWKIT_PROJECT_ROOT` | Folder of the project |
| `FLOWKIT_INSTANCE`, `FLOWKIT_INSTANCE_FOLDER` | Address and folder of the instance |
| `FLOWKIT_EXTENSION_FOLDER` | Folder of the extension |
| `FLOWKIT_SETTINGS` | The settings in effect, as a JSON object |
| `FLOWKIT_BIN` | Full path of the `flowkit` program |
| `FLOWKIT_SESSION` | Its own session key, `program:<address>.<name>` |
| `FLOWKIT_SECRET_...` | Its [secrets](#secrets) |

- Read and change the project only with `$FLOWKIT_BIN <command> --root "$FLOWKIT_PROJECT_ROOT" --json`. The key in the environment marks this as work of the program. A note it saves becomes known with `register`, and sessions that [follow the instance](using.md#which-session-hears-of-what) hear of it.
- To hand something to an agent, register a note in a folder with a change rule, or create a work with `set`. Say in your `entry` or a skill when to run `flowkit follow`.
- End on Ctrl-C and SIGTERM. The exit code reaches the shell.
- A page that listens on `127.0.0.1` can be opened by every user and program of the machine. Show there nothing you would not show them.

The complete case is [`board.py`](../examples/extensions/reading-list/programs/board.py) of the reading list.

## Change rules

`on_change` of a type says what happens when a note of this type changes: `notify` shows the difference, `{hint: <text>}` adds advice, `{operation: <name>}` runs an operation with the inputs `path`, `id`, `event` and `edition`, all of which its contract must declare. The owner can set another rule for a folder or note. Prefer a hint: it needs no approval. `urgent: true` beside a hint or an operation tells the agent to handle the change now; use it only for what cannot wait.

A change reaches only the sessions [bound to it](using.md#which-session-hears-of-what).

If the operation of a rule writes notes, it names them under `files` in its answer. FlowKit then registers them without setting off their rules. A note that changed during the run and is not named counts as somebody else's edit: it stays unregistered and the agent is told.

## Calling other skills

`use` offers other skills to the agent that carries out a skill, with their contracts:

```yaml
    use:
      check: {target: ext:reading-list.read, required_inputs: [question], instructions: {text: "Read only what bears on the decision."}}
```

The target is a skill of your extension or `ext:<extension>.<skill>`. `instructions` go to the called skill, `assemble` lists texts for the caller, `required_inputs` names fields that must be filled on this route. Your instructions say when to take it.

An executor in another session gets the skill and `delegation.context`, not the entry. For a skill that is usually handed out write `delegation: {context: [core.flowkit, core.behaviour, order]}`.

## New versions and `migrate`

Raise `version` with every change you hand out: the same version with other content is refused. If the form of the state changes, name an operation under `migrate`. It gets the inputs `from` and `to`, and the state as the old version left it; it returns every part that has to change.

Here the status `waiting` becomes `open`:

<!-- run -->
```sh
flowkit install ./extensions/decisions
flowkit disconnect choices
flowkit connect decisions choices
sed -i 's/^version: .*/version: 2.0.0/; s/^state:/migrate: migrate\n\nstate:/' extensions/decisions/extension.yaml
sed -i 's/^operations:/operations:\n  migrate:\n    description: Bring the list of questions into the form of this version\n    inputs: contracts\/versions.yaml\n    outputs: contracts\/nothing.yaml\n    handler: operations\/migrate.py/' extensions/decisions/extension.yaml
sed -i 's/waiting/open/g' extensions/decisions/contracts/question-record.yaml extensions/decisions/operations/next.py
```

<!-- file: extensions/decisions/contracts/versions.yaml -->
```yaml
# Filled by `flowkit upgrade`.
required: [from, to]
properties:
  from: The version the state was written by
  to: This version
```

<!-- file: extensions/decisions/operations/migrate.py -->
```python
import json
import sys

questions = json.load(sys.stdin)["state"].get("questions", {})
for item in questions.values():
    if item["status"] == "waiting":
        item["status"] = "open"
json.dump({"result": {}, "state": {"questions": questions}}, sys.stdout)
```

<!-- run -->
```sh
flowkit install ./extensions/decisions
flowkit upgrade decisions
flowkit state choices questions
```

<!-- output -->
```
from: 1.0.0
to: 2.0.0
status: upgraded
instances:
- instance: choices
  migrated: true
...
    dds:
      question: Какой DDS взять?
      status: open
```

If the migration of one instance fails, no instance is switched. Let it accept every older version, and leave state that is already in the new form unchanged. Test it on a copy of a project with real state.

## Checking and trying

| Command | What it shows |
|---|---|
| `flowkit validate <folder>` | The first error in the form: fields, files, contracts, placeholders. It runs no code and does not judge texts |
| `flowkit brief choices.decide` | All that a caller sees before calling |
| `flowkit open choices.decide --inputs '{...}' --full` | All that the agent gets |
| `flowkit open ext:decisions.decide` | A single call without an instance: no state, default settings, no `instance.*` fields. |
| `flowkit rules choices --check` | Whether local rules still fit |

An edit that breaks the form switches off the instances of this extension only; `flowkit status` gives the reason.

<!-- run -->
```sh
mkdir broken
sed 's/instructions:/instuctions:/' extensions/decisions/extension.yaml > broken/extension.yaml
```

<!-- run: fails -->
```sh
flowkit validate broken
```

<!-- output -->
```
error:
  code: invalid_fields
```

Read the answer of `open` as the agent that has to work by it, then do the work once on a real case. Correct the text where you had to guess.

## Porting instructions or a skill

Ask an agent with `authoring` connected to port a folder or file, or do it by this table:

| In the source | In the extension |
|---|---|
| Name and description | `id` and `description`; the header goes |
| "Use this when" | The `description` of the skill |
| The method | `instructions`, one skill for each result |
| Arguments, questions at the start | The input contract, one field required |
| Preferences with a usual value | `settings` in the contract |
| The described form of the answer | The output contract, or an assembly that an instance can replace |
| Templates | `template` of a note type |
| Scripts | Operations with contracts |
| Servers and other programs that keep running | [Programs](#programs) |
| Keys, passwords, environment variables with them | A need under `secrets` |
| Files with notes or progress | `layout` and types, or a state part |

Remove what belongs to one environment: names of models and tools, slash commands, folders in a home directory. Leave out what Core already says, such as how to frame a task. A script that needs the network or other packages may not work as an operation. For a third-party source check its licence and keep its notice.

## Handing it out

Others install the folder or a git address, for example `flowkit install git+https://example.org/methods.git@v2.0.0#decisions`. Installing shows a person the operations and programs and approves them. Projects keep their version until somebody runs `flowkit upgrade`.

## Examples to read

- [`minimal`](../examples/extensions/minimal/extension.yaml): a manifest and one instruction.
- [`reading-list`](../examples/extensions/reading-list/extension.yaml): a brief with a system field and a setting, a `frame` skill, two note types with templates, a relation, a change hint, a layout, works and a queue, an operation, a program and an `initialize` skill.
- [`signature`](../examples/extensions/signature/extension.yaml): an operation with a secret.
- [`authoring`](../flowkit/extensions/authoring/README.md): its skills `manifest`, `contracts`, `operations` and `testing` are the same reference in the form agents read.
