# How is the input or output of a skill described?

By a contract: a small YAML file in the extension that lists the fields which may go in or come out, which of them are required, and who fills them. The same form is used for operations, for the records and the document of the [state](state-parts.md). FlowKit checks every value against it before a skill or an operation begins and before a result is accepted. A field that is not declared is refused.

There are two forms. The **short form** says it in a few lines and lets FlowKit fill fields. The **full form** is JSON Schema 2020-12 for everything that the short form cannot express. A file is read as the full form when `type` or `$schema` stands at its top.

## A complete example

This is the brief of a skill `investigate`, named in the [manifest](extension-yaml.md) as `inputs: contracts/brief.yaml`:

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
mkdir -p extensions/research/contracts robotics/arm/firmware
cat > extensions/research/extension.yaml <<'Y'
format: 2
id: research
version: 1.0.0
description: Answer questions with evidence
skills:
  investigate:
    description: Answer a bounded question with evidence and limits
    inputs: contracts/brief.yaml
    instructions: {text: "Look at the primary sources first."}
Y
-->
<!-- file: extensions/research/contracts/brief.yaml -->
```yaml
# The brief of an investigation.
required: [task]
properties:
  task: What must be found out
  based_on: {type: array, items: {type: string, format: reference}, description: Notes to start from}
  depth: {type: string, enum: [quick, normal, deep], description: How deep to dig}
system:
  code: instance.project.code
  mode: call.mode
settings:
  depth: normal
```
<!-- setup
flowkit approve --path extensions/research
flowkit connect ./extensions/research robotics
printf 'format: 1\nextension: research\nproject: {code: arm/firmware}\nsettings: {depth: deep}\n' > robotics/instance.yaml
-->

A caller gives the task. FlowKit adds the folder of the code, the mode and the depth that this instance has set:

<!-- run -->
```sh
flowkit open robotics.investigate --inputs '{task: Измерь задержку DDS}' | sed -n '/^## Brief/,/^## Inputs/p' | grep '^[A-Za-z]'
```
<!-- output -->
```
From the caller:
task: Измерь задержку DDS
Filled by FlowKit:
code: /home/you/wiki/robotics/arm/firmware
mode: human
Settings of the instance:
depth: deep
```

A field that nobody declared is refused before the skill is given out:

<!-- run: fails -->
```sh
flowkit open robotics.investigate --inputs '{task: Измерь задержку DDS, deadline: завтра}'
```
<!-- output -->
```
error:
  code: schema_validation
  message: 'robotics.investigate inputs: Additional properties are not allowed (''deadline'' was unexpected)'
  details:
    label: robotics.investigate inputs
    pointer: ''
    constraint: additionalProperties
```

## The short form

| Field | Value | Meaning |
|---|---|---|
| `required` | list of fields | Fields that must be there |
| `properties.<field>` | text, or a JSON Schema | What the field holds |
| `system.<field>` | a source from the table below | FlowKit fills the field |
| `settings.<field>` | value | Default of a field that an instance can set |

All four are optional; another key at the top is refused with `invalid_contract`. The names in `settings` have to be in `properties`, those in `required` in `properties` or `system`.

**A text** as the value of a property is its description and allows any value that is not empty: a text that is not blank, a number, `true` or `false`, a list or mapping with something in it. `null` is refused. This is right for most fields, because a brief is read by an agent and not by a parser. **A JSON Schema** narrows the value: `{type: string, enum: [quick, deep]}`. Give it a `description`, because this line is all that a caller sees of the field besides its name.

`properties: {}` declares that nothing may be passed. An empty file is no contract (`invalid_yaml`).

The whole short form becomes one schema with `type: object` and `additionalProperties: false`, so unknown fields are always refused at the top. Inside a field with a schema of its own they are refused only if that schema says so.

### Fields that FlowKit fills: `system`

| Source | Value |
|---|---|
| `instance.address`, `instance.folder`, `instance.description` | The instance whose skill or operation it is |
| `instance.project.code`, `instance.project.docs` | Folders from `project` of its [`instance.yaml`](instance-yaml.md) |
| `caller.address`, `caller.folder` | The instance that calls, named with `--from` |
| `caller.project.code`, `caller.project.docs` | Folders from its `instance.yaml` |
| `project.root` | Folder of the project |
| `call.mode` | `agent` when the skill was opened through an [assignment](assignments.md) or the operation was run by a change rule; else `human`, a session in which a person can be asked |

Folders are absolute paths. A caller cannot pass such a field: `system_input` names it. A source may have no value, for example `caller.address` when nobody called, or `instance.project.code` when the instance names no code. Then the field is left out. If it is in `required`, the call ends with `missing_system_value`, which names the source, so list a system field as required only when the skill makes no sense without it.

A system field needs no entry in `properties`. Give it one to describe it in your own words. In the contract of a result, system fields are dropped: whoever returns a result does not see them.

### Fields that an owner sets: `settings`

A setting is an ordinary field with a default. The value comes from the first of these that has one:

1. the caller, in the brief;
2. `settings` in the `instance.yaml` of the instance;
3. the default here.

The default has to fit the schema of the field (`schema_validation`), and so has a value from any other place. A field cannot be a system field and a setting at the same time. Two skills may declare the same setting with different defaults; an instance then sets the value for both.

`settings` in the contract of an operation work too, but an instance can only set a name that at least one *skill* declares. In the contract of a result, a record or a document they have no effect.

## The full form

A file with `type` or `$schema` at its top is taken as JSON Schema 2020-12 word for word:

```yaml
type: object
additionalProperties: false
required: [samples]
properties:
  samples:
    type: array
    items: {$ref: "#/$defs/sample"}
$defs:
  sample:
    type: object
    required: [value, unit]
    properties: {value: {type: number}, unit: {enum: [ms, us]}}
```

The contract of a skill or an operation has to have `type: object` and `additionalProperties: false` at the top (`invalid_contract`). The contract of a record or a document need not be closed; if it is not, fields that nobody declared are accepted. `system` and `settings` are not possible here. A `$ref` may lead only to places in the same file, and `$schema`, if given, only to version 2020-12 (`invalid_schema`). FlowKit loads nothing from the network to check a contract.

Use the short form as long as it is enough. Any single property in it may already be a schema of any depth; the full form is needed for rules between fields, such as "either `link` or `path`", and for `$defs`.

## Values with a special meaning

### Notes: `format: reference`

`{type: string, format: reference}` on a field, or on the items of a list, says that the value is a [reference to a note](addresses.md). FlowKit checks it when the brief is given: an unknown note or an edition that does not exist yet gives `unknown_note`, a value of another form `invalid_note_reference`. A reference without an address means the instance that calls with `--from`, else the instance of the skill. The check covers fields at the top and lists at the top, not values deeper inside.

<!-- run: fails -->
```sh
flowkit open robotics.investigate --inputs '{task: Измерь задержку DDS, based_on: [dds]}'
```
<!-- output -->
```
error:
  code: unknown_note
  message: 'based_on: robotics has no note ''dds'' in its map.'
  details:
    field: based_on
    reference: dds
```

### Files: an object with only `file` or `path`

An executor in another session may not be able to read a file of the caller. An input that is declared as an object with exactly one field, `file` or `path`, hands it over. The object has to be closed and the field required, as here:

```yaml
properties:
  report:
    type: object
    additionalProperties: false
    required: [file]
    properties: {file: {type: string}}
```

With `file` the content is copied when the [assignment](assignments.md) is created, so later edits do not reach the executor. With `path` the file is read when the executor asks for it. The value is a path relative to the root of the project; the file holds at most 8 MiB of UTF-8 text. A missing one gives `missing_file`, one in `.git`, `.flowkit` or `.secrets` `invalid_attachment`. Such an object may also stand deeper in the brief or in a list. All of this happens for assignments only. A skill opened directly gets the path as a plain value, and nobody checks it.

### Other formats

The formats `date`, `time`, `email`, `idn-email`, `ipv4`, `ipv6`, `uuid` and `regex` of JSON Schema are checked too. A value that breaks one gives `schema_validation`. Any other format, such as `uri` or `date-time`, is only a remark for the reader: `uri` accepts `not a uri`.

## The contracts of Core

A skill may do without `inputs` and `outputs`; an operation has to name them. The two contracts of Core are the defaults of a skill and can be named by both:

| Name | Required | Optional | Filled by FlowKit |
|---|---|---|---|
| `core.brief` | `task` | `context`, `scope`, `criteria` | `mode` |
| `core.result` | `result` | | |

Another `core.<name>` is refused with `invalid_contract`. `core.yaml` and `core.yml` are files of the extension. Core names the two in its own manifest under `contracts`, a field that no other extension may have, so extensions cannot share contracts with each other.

## What every result may hold

The result of a *skill* may always have three fields more, without declaring them:

| Field | Value |
|---|---|
| `brief` | mapping: the brief that was actually used |
| `assumptions` | list of texts: what was assumed because nobody could be asked |
| `open_questions` | list of texts |

A contract that declares one of these names itself keeps its own schema for it. The result of an *operation* does not get them, and it cannot use the names `ok`, `replayed` and `saved`, which are part of the answer of `call` (`invalid_proposal`).

## When what is checked

| Moment | What |
|---|---|
| An extension is loaded, also by `flowkit validate` | The contract itself: its form, its schema, its defaults |
| `instance.yaml` is read | The values under `settings` |
| A skill is opened with `--inputs`, an operation is called, an assignment is created | All values of the brief |
| A skill is opened without `--inputs` | Nothing is refused. The answer shows which required fields are still missing |
| An assignment is completed, an operation answers | The result |
| A record or the document is changed | What was changed |

A session that opens a skill itself and works on it returns its result to nobody, so no program checks that result. The contract is then a description for the agent.

What FlowKit cannot see is whether a value is true or sensible. A text field takes any text. Write into the description what a good value looks like, and into the instructions what to do with a bad one.

A mistake in a contract makes the whole extension invalid. The error names the file:

<!-- run: fails -->
```sh
sed -i 's/required: \[task\]/required: [task, budget]/' extensions/research/contracts/brief.yaml
flowkit validate extensions/research
```
<!-- output -->
```
error:
  code: invalid_contract
  message: 'contracts/brief.yaml: Declare these fields in properties: budget.'
  details:
    fields:
    - budget
    extension: research@1.0.0
    path: contracts/brief.yaml
```
