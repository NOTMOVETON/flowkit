# Contracts

A contract file says what goes into a skill or operation, or what comes out. Agents see it exactly as you wrote it, comments included, so write it for them.

```yaml
# The brief of an investigation.
required: [question]
properties:
  question: What must be found out
  context: The situation, what we see, what we expect, what was tried
  depth: {type: string, enum: [quick, normal, deep], description: How deep to dig}
  based_on: {type: array, items: {type: string, format: reference}, description: Notes to start from}
system:
  folder: instance.folder
  code: caller.project.code
  mode: call.mode
settings:
  depth: normal
```

## Fields

- A plain description means any value that is not empty. A mapping is JSON Schema for this field. Use a schema where a wrong value would break the work, such as a choice or a number; use a description everywhere else.
- Require only the main field. Everything a skill can find out or assume is optional.
- Other fields than the declared ones are refused. A file with a top-level `type` or `$schema` is read as complete JSON Schema; it must have `type: object` and `additionalProperties: false`, and it cannot have `system` or `settings`.

## Three owners of a field

| Kind | Filled by | Can the caller change it |
|---|---|---|
| ordinary | the caller | yes |
| `system` | FlowKit | no, passing it is an error |
| `settings` | the caller, else the instance, else the default here | yes |

- System sources: `instance.address`, `instance.folder`, `instance.description`, `instance.project.code`, `instance.project.docs`, the same without `description` for `caller`, `project.root` and `call.mode`. Folders are absolute paths. A source without a value leaves the field out, for example `instance.*` in a call through `ext:`. Require such a field only if the skill is useless without it.
- `call.mode` is `agent` when the skill was opened through an assignment, so nobody can be asked. In a session of its own it is `human`, with or without `--from`.
- A setting is for a choice that a team makes once. Its default must fit its schema. The value of an instance is set with `flowkit settings <instance> <name> <value>` and applies to every skill that declares the same name.

## Results

- Declare what the caller goes on working with, not a report about the work.
- Every result may also have `brief`, `assumptions` and `open_questions`. Do not declare them.
- A skill without `inputs` takes the brief of Core: `task`, `context`, `scope`, `criteria`. One without `outputs` returns `result`. To say so in the manifest, or to use them for an operation, write `core.brief` and `core.result` in place of a file.
- A `frame` skill has the contract of the big skill as its `outputs`. Its `system` fields are left out there.
- FlowKit checks a result only when it comes through `flowkit assignments.complete` or from an operation.

## Notes and files as inputs

- `format: reference` marks the name of a note, on a text field or on the items of a list. FlowKit refuses a name it does not find. A name without an address is looked up in the instance that calls, or in the instance of the skill when it is opened directly; a note elsewhere is `<address>:<id>`. In all other fields a name is just text.
- An object with the single field `file` or `path` hands over a file with an assignment: `{type: object, additionalProperties: false, required: [file], properties: {file: {type: string}}}`. `file` is copied when the assignment is created, `path` is read when it is needed.
