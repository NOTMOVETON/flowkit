# How do I make a method remember something between sessions?

Declare state parts under `state` in `extension.yaml`. There are three kinds: works for anything started, interrupted and finished; records for a list of named entries of one form; a document for one YAML document. Each instance keeps its own values in files of its `state/` folder, any later session reads them, and agents change all three kinds with `flowkit set`, so state alone needs no code. Notes, decisions and long texts do not belong into state ([state or note](../concepts/state.md)).

The method `decisions` should not lose questions that nobody has decided yet. A session collects them; a later session decides them one by one.

## Starting state

The extension has one skill `decide` with its text in `instructions/decide.md`. It remembers nothing.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts
cat > extensions/decisions/instructions/decide.md <<'Y'
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
Y
-->

## Choose the kinds

| Kind | Use it for | Declared as |
|---|---|---|
| works | Anything started, interrupted and finished | `core.works`, or `{include: core.works, fields: {<name>: <description>}}` for fields of your own |
| records | A list of named entries of one form | `{kind: records, fields: <contract>}` |
| document | One YAML document | `{kind: document, schema: <contract>}` |

Use `core.works` for progress instead of a list of your own: it has the statuses, the order, `now` and `outcome`, and FlowKit shows the open works to every session ([what a work is](../concepts/work.md)). An extension can have one works part only: two would both need the file `works.yaml`, and `validate` refuses the second one with `invalid_manifest`. What each kind can do in detail is in [the kinds of state](../contracts/state-parts.md).

The questions are a list of named entries, so they are records. Its contract describes one record:

<!-- file: extensions/decisions/contracts/question-record.yaml -->
```yaml
# One question in the list.
required: [question, status]
properties:
  question: What has to be decided
  status: {type: string, enum: [waiting, deciding, decided], description: Where it stands}
  urgent: {type: boolean, description: Before all others}
```

The preferences of the owner are one small document. Its contract has no required field, because agents fill it step by step:

<!-- file: extensions/decisions/contracts/habits.yaml -->
```yaml
# What the owner likes, learnt while working.
properties:
  tools: {type: array, items: {type: string}, description: Tools the owner trusts}
  note: What to keep in mind when comparing
```

## Declare them and show them

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
entry: order

assemblies:
  order:
    text: >-
      Collect questions in the list `questions`, then decide them one by one with the skill `decide`.
      A question that takes more than one session is a work.
  waiting: {state_fields: [questions]}
  method: {file: instructions/decide.md}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: [method, waiting]

state:
  works: core.works
  questions: {kind: records, fields: contracts/question-record.yaml}
  habits: {kind: document, schema: contracts/habits.yaml}
```

A section `{state_fields: [questions]}` shows the current content of a part where the section stands; `[habits.note]` shows one field. State is private to the extension, so such a section may not be in texts that go to another skill. The `entry` tells agents when to use the list; without such a sentence nobody knows that it should be filled.

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
```

<!-- output -->
```
valid: true
...
state:
- works
- questions
- habits
...
```

## A session writes

The agent that collects the questions writes them with `set`: the target is `<part>.<name>` for a record or a work, and just `<part>` for a document.

<!-- run -->
```sh
flowkit set choices questions.dds question="Какой DDS взять?" status=waiting
flowkit set choices questions.rtos question="Нужна ли RTOS?" status=waiting urgent=true
flowkit set choices habits tools='[ros2 doctor]'
flowkit set choices works.dds title="Выбрать DDS" now="Собираю замеры задержки"
ls choices/state
```

<!-- output -->
```
instance: choices
target: questions.dds
status: created
fields:
  question: Какой DDS взять?
  status: waiting
...
target: habits
status: changed
fields:
  tools:
  - ros2 doctor
...
habits.yaml
questions.yaml
works.yaml
```

Each part is one file, named after the part unless the declaration gives `file:`. The files are ordinary YAML and go into git with the project ([folders and files](../contracts/folders-and-files.md)). Agents do not edit them by hand: `set` checks every value and notices when another session changed it.

## A later session reads

A new session, here `tomorrow`, enters the instance. It sees the works without asking, with what was last done:

<!-- run -->
```sh
flowkit open choices --session tomorrow
```

<!-- output -->
```
...
## Works

In the order of the queue; `state choices works.<name>` shows one completely.

- `dds` [open] — Выбрать DDS — now: Собираю замеры задержки — also open in another session
```

When it opens the skill, the section `waiting` shows the list:

<!-- run -->
```sh
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}' --session tomorrow
```

<!-- output -->
```
...
instance: choices
state:
  questions:
    dds:
      question: Какой DDS взять?
      status: waiting
    rtos:
      question: Нужна ли RTOS?
      status: waiting
      urgent: true
...
```

`flowkit state choices questions` shows a part at any time. The goal is reached: what one session wrote guides the next one.

## A value that does not fit

`set` checks a change against the contract and writes nothing when it fails:

<!-- run: fails -->
```sh
flowkit set choices questions.dds status=done
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'questions.dds/status: ''done'' is not one of [''waiting'', ''deciding'', ''decided'']'
...
```

A new record must have the required fields, and only declared ones:

<!-- run: fails -->
```sh
flowkit set choices questions.mqtt status=waiting
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'questions.mqtt: ''question'' is a required property'
...
```

<!-- run: fails -->
```sh
flowkit set choices decisions.dds question="Какой DDS взять?"
```

<!-- output -->
```
error:
  code: unknown_part
  message: decisions has no state part 'decisions'.
  details:
    part: decisions
    known:
    - habits
    - questions
    - works
```

Another refusal protects what others did: if a second session changed a field after this one last saw it, `set` answers `field_changed` and the first session reads again before it writes ([what set guarantees](../contracts/set-state.md)). `flowkit set choices questions.dds --remove` takes a record away. A work is never removed: it is closed with `status=done` or `status=cancelled` and goes into the archive.

## What the owner can switch off

An instance may turn a part off. Here the owner does not want FlowKit to keep habits:

<!-- run -->
```sh
printf 'state: {habits: false}\n' >> choices/instance.yaml
```

<!-- run: fails -->
```sh
flowkit set choices habits note="Только открытые решения"
```

<!-- output -->
```
error:
  code: part_disabled
  message: choices has switched the state part habits off.
...
```

A section with `state_fields` of this part is then left out of the texts without an error. So a skill should not depend on a part that only improves it. Write its instructions so that they make sense without it.

## The limits of state

- A single call through `ext:` has no instance and therefore no state ([use a method once](use-method-once.md)).
- Do not keep in state what a person should read or link to. A decision with its reasons is a note; the record only says where it stands.
- State is not a place for secrets: it lies in files that git carries.
- Changing the form of a part is a change that old values must survive. A new version that does so needs a [migration](migrate-state.md).

When a step on the state has to come out the same every time, for example "take the next waiting question, urgent ones first", [write an operation](write-operation.md).
