# What may stand in extension.yaml?

`extension.yaml` is the manifest of an extension: the one file that says what the method consists of. It names skills, the texts they are built from, operations, programs, needs for secrets, types of notes and links, first folders, and parts of the state. Whatever is not named here does not exist for FlowKit, even if a file for it lies in the folder. Required are `format: 2`, `id`, `version`, `description` and at least one skill.

FlowKit checks the manifest as a whole, together with all files it names, each time the extension is loaded. So an extension is either valid in every part or cannot be used at all. [`flowkit validate <folder>`](../reference/commands/extensions.md#validate) runs the same check without installing anything. How to build an extension step by step is shown in [How do I write the smallest extension](../scenarios/write-smallest-extension.md); this is the full list of what is allowed.

## A complete example

This manifest uses every field that may stand at the top. The files it names lie in the same folder.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
E=extensions/research; mkdir -p $E/instructions $E/contracts $E/operations $E/templates $E/programs
for i in order method record; do echo "Text of $i." > $E/instructions/$i.md; done
echo "# Title" > $E/templates/report.md
printf 'required: [task]\nproperties:\n  task: What must be found out\n' > $E/contracts/brief.yaml
printf 'required: [found]\nproperties:\n  found: What was found\n' > $E/contracts/report.yaml
printf 'required: [title]\nproperties:\n  title: What was measured\n  value: The value\n' > $E/contracts/sample.yaml
printf 'properties:\n  last: The last step that was finished\n' > $E/contracts/progress.yaml
printf 'properties:\n  from: Old version\n  to: New version\n' > $E/contracts/versions.yaml
printf 'import json, sys\njson.dump({"result": {"found": "nothing"}}, sys.stdout)\n' > $E/operations/count.py
cp $E/operations/count.py $E/operations/migrate.py
echo 'print("samples")' > $E/programs/chart.py
-->
<!-- file: extensions/research/extension.yaml -->
```yaml
format: 2
id: research
version: 1.0.0
description: Answer questions with evidence
requires: {core: ">=1.0,<2"}
entry: order                              # given when an instance is entered

assemblies:                               # named texts
  order: {file: instructions/order.md}
  method: {file: instructions/method.md}
  delivery: {text: "Give the answer first, then the evidence."}
  record: {file: instructions/record.md}

skills:
  frame:
    description: Turn a short request into a full brief
    outputs: contracts/brief.yaml
    instructions: [core.brief_form, core.frame]
  investigate:
    description: Answer a bounded question with evidence and limits
    inputs: contracts/brief.yaml
    outputs: contracts/report.yaml
    instructions: [core.framing, method, delivery, record]
    use:
      prepare: {target: frame, instructions: {text: "Name the units."}, required_inputs: [task]}
    operations: [count]
    delegation: {context: [core.flowkit, core.behaviour, order]}

operations:
  count:
    description: Count the samples
    inputs: core.brief
    outputs: contracts/report.yaml
    handler: operations/count.py
    timeout: 20
    secrets: [archive-key]
  migrate:
    description: Bring old state into the form of this version
    inputs: contracts/versions.yaml
    outputs: contracts/report.yaml
    handler: operations/migrate.py

programs:
  chart:
    description: A page with the samples
    run: [python3, programs/chart.py]
    secrets: [archive-key]
    url: http://127.0.0.1:8400/

secrets:
  archive-key: {description: Key of the archive of samples, as: value, required: false}

types:
  report:
    description: The finished answer to one question
    when: At the end of an investigation
    template: templates/report.md
    on_change: {hint: "Notes based on this report may need a review."}

relations:
  supports: {description: "The source gives evidence for the target.", from: [report], to: [report, core.note]}

layout:
  reports: Finished reports

state:
  works: {include: core.works, fields: {estimate: Hours of work}}
  samples: {kind: records, fields: contracts/sample.yaml}
  progress: {kind: document, schema: contracts/progress.yaml, file: progress.yaml}

migrate: migrate
initialize: frame
```
<!-- run -->
```sh
flowkit validate extensions/research
```
<!-- output -->
```
valid: true
extension: research@1.0.0
description: Answer questions with evidence
skills:
- frame
- investigate
operations:
- count
- migrate
programs:
- chart
secrets:
- archive-key
types:
- report
relations:
- supports
state:
- works
- samples
- progress
```

## The fields at the top

| Field | Value | Default | Meaning |
|---|---|---|---|
| `format` | the number `2`, required | | Version of the format |
| `id` | name, required | | Name of the extension. `core` belongs to Core: an extension with this id cannot be installed or connected (`reserved_id`) |
| `version` | `X.Y.Z`, required | | Three numbers without leading zeros, as text. `1.0` is refused |
| `description` | text, required | | What the method is for. People choose the extension by it, and an instance without a description of its own shows it |
| `requires.core` | comparisons joined by commas | any | Versions of Core it works with |
| `entry` | section | nothing | Text for every session that enters an instance |
| `assemblies` | mapping: name to section | empty | Texts with a name |
| `skills` | mapping, at least one | | What an agent can do with the method |
| `operations` | mapping | empty | Code that a skill or an agent calls |
| `programs` | mapping | empty | Code that a person starts |
| `secrets` | mapping | empty | Keys that operations and programs need |
| `types`, `relations` | mapping | empty | Kinds of notes and of links |
| `layout` | mapping: folder to text | empty | First folders of an instance |
| `state` | mapping | empty | What the method remembers beside its notes |
| `migrate` | name of an operation | none | Converts the state during an [upgrade](upgrading-extensions.md) |
| `initialize` | name of a skill | the skill `initialize`, else the one of Core | Offered after `connect` |

Names everywhere in the manifest begin with a small Latin letter and go on with small Latin letters, digits, `_` and `-`. Paths are relative to the folder of the extension and stay in it. A file cannot be used when a part of its path begins with a dot or is `__pycache__` or `node_modules`, because these are not installed. A field `process` is accepted and ignored; any other unknown field is refused.

`requires.core` compares with `>=`, `<=`, `==`, `>` and `<`, each followed by one to three numbers: `">=1.0,<2"`. Missing numbers count as 0. With a Core outside the range the extension cannot be loaded (`core_incompatible`). Only `core` may be required. For another extension there is no such field; an extension that calls one names it in `use`, and the project decides whether it is there.

## Sections: how texts are written

`entry`, an assembly, `instructions` and `delegation.context` take a section. It has one of these forms:

| Form | Meaning |
|---|---|
| `{text: "…"}` | The text itself |
| `{file: instructions/order.md}` | A file of the extension |
| `instructions/order.md` | The same: a string that ends in `.md` is a file |
| `{assemble: [order, method]}` | Assemblies in this order |
| `[order, method]` or `order` | The same: any other string is the name of an assembly |
| `{state_fields: [works, progress.last]}` | The content of parts of the state at the moment of opening, whole or one field |

A plain string is never the text itself: `instructions: Be brief` is taken for the name of an assembly and refused with `invalid_assembly`. Write `{text: Be brief}`.

A name in a list is one of three things:

- an assembly of this extension;
- `core.<name>`, one of Core, such as `core.framing`;
- a text that FlowKit makes: `instance.metadata`, `project.description`, `project.instructions`, `project.code`, `project.docs`, `project.rules`.

An assembly may be made of others. Beside `assemble`, the same mapping may define further names that hold only inside it: `{assemble: [intro, method], intro: {text: "Start here."}}`. A name that is not known gives `unknown_assembly`, a circle `assembly_cycle`, and more than 96 levels or 4,096 names in one text `assembly_limit`. An owner of an instance can [replace](local-rules.md) any named text that a skill uses, so give a name of its own to what others may want to change. Text written directly into `instructions` has no name and cannot be replaced.

A text and a file may contain `{{task.<field>}}` for a field of the brief, and `{{task.<field>.<field>}}` for a part of one. The name is checked against the input contract of the skill (`invalid_template`). In `entry` there is no brief, so no such mark is allowed. If the caller left the field out, `[task.<field> not supplied]` stands in its place.

`state_fields` cannot be used in `use.<alias>.instructions` and `use.<alias>.assemble`, because these texts cross from one skill to another and the state must not. `validate` does not notice the mistake; it shows as `invalid_assembly` later: with `instructions` when the route is opened, with `assemble` when the calling skill is opened.

## Skills

| Field | Value | Default | Meaning |
|---|---|---|---|
| `description` | text, required | | The result that the skill gives. Agents choose by it |
| `instructions` | section, required | | How to do it |
| `inputs` | [contract](contract-files.md) | `core.brief` | What the brief may hold |
| `outputs` | contract | `core.result` | What the result has to hold |
| `use` | list of skills, or mapping of aliases | none | Skills it may call |
| `operations` | list of names | none | Operations that are shown with the skill |
| `delegation.context` | section | none | Texts for an executor in [another session](delegated-context.md) |

`use: [frame, check]` offers two skills of the same extension under their own names. A mapping gives each an alias, and says more about the call:

| Field | Value | Meaning |
|---|---|---|
| `target` | a skill, or `ext:<extension>.<skill>` | What is called; by default the skill named like the alias. `prepare: frame` is short for `prepare: {target: frame}` |
| `instructions` | section | Added to the called skill, only on this route |
| `assemble` | names of assemblies | Texts for the one who calls, shown beside the call |
| `required_inputs` | list of fields | Fields that the caller has to fill on this route, although the contract does not demand them |

A skill of Core is called like one of any other extension, `ext:core.frame`. A target in the same extension has to exist, and `required_inputs` have to be fields that a caller may pass. Of a target in another extension only the form is checked here. Whether that extension is there shows when the skill is opened: the call is then marked as not available, and the rest of the skill works.

## Operations

| Field | Value | Meaning |
|---|---|---|
| `description` | text, required | What it does |
| `inputs`, `outputs` | contract, required | There is no default: name `core.brief` or `core.result` if they fit |
| `handler` | a `.py` file, required | The code |
| `timeout` | whole number from 1 to 300 | Seconds until it is stopped; 10 by default |
| `secrets` | list of needs | What it needs from `secrets` |

A skill and an operation cannot have the same name, because both are called by it. What the handler gets and returns is described in [What does an operation receive](operation-call.md).

## Programs

| Field | Value | Meaning |
|---|---|---|
| `description` | text, required | What it is good for |
| `run` | list of words, at least one, required | The command line |
| `secrets` | list of needs | What it needs from `secrets` |
| `url` | text | Where to see it once it runs. `{{settings.<name>}}` inserts a setting that the input contract of a skill declares |
| `several` | `true` or `false`, by default `false` | Whether it may run more than once at a time for one instance |

A word of `run` with a slash or the ending `.py` names a file of the extension, which has to exist and is passed with its full path. Words that begin with `/` or `-` or contain `://` are passed as they are. Any other word is a file only if the extension has one of that name, and otherwise stays, like `python3`. No shell reads the line, so `|`, `$HOME` and `*` have no meaning. The words are a list and not one text: `run: python3 programs/chart.py` is refused.

## Secrets

`secrets.<need>` describes a key that the code needs. The extension never has the key itself.

| Field | Value | Meaning |
|---|---|---|
| `description` | text, required | What key it is and where to get it. A person reads this when they are asked to allow it |
| `as` | `value` (default) or `file` | The code gets the text of the secret, or the path of its file |
| `required` | `true` (default) or `false` | Without a required secret the operation or program does not start |

Each need is listed by at least one operation or program, and each listed one is described here. Two needs must not have the same environment variable, so `api-key` and `api_key` exclude each other when both have the same `as`. The operation under `migrate` cannot use secrets. A breach of these rules is `invalid_manifest`. How code reads a secret: [How does code get a secret](secret-delivery.md).

## Types, relations and folders

| Field | Value | Meaning |
|---|---|---|
| `types.<name>.description` | text, required | What kind of note it is |
| `types.<name>.when` | text | When to write one |
| `types.<name>.template` | file, has to exist | Text to start a new note of this type from |
| `types.<name>.on_change` | change rule | For all notes of this type that have no nearer rule |
| `relations.<name>.description` | text, required | What a link of this kind says, read from the source to the target |
| `relations.<name>.from`, `.to` | list of types | Which types it may join; absent means any |
| `layout.<folder>` | text | A folder with its description |

`from` and `to` name own types, or types of Core as `core.note`. Types of an instance and of other extensions cannot be named. The names that Core has already defined, the type `note` and the relations `based_on`, `part_of`, `requires`, `refines`, `illustrates` and `about`, cannot be declared again.

`layout` is copied into the [map](map-yaml.md) when an instance is connected. From then on it belongs to the instance: a later version of the extension with another layout does not change it. The folders themselves are not created.

A change rule is `notify`, `{hint: <text>}` or `{operation: <name>}`. The last two may have `urgent: true` beside them, which tells an agent to handle the change now. The operation has to be declared here, which is checked, and to accept the inputs `path`, `id`, `event` and `edition`, which `validate` does not check: with another contract the operation fails each time the rule fires. The rules are explained in [Which change rule applies to a file](change-rules.md).

## State

| Form | Meaning |
|---|---|
| `core.works` | [Works](works-yaml.md) |
| `{include: core.works, fields: {<name>: <description>}}` | Works with fields of your own. They take any value |
| `{kind: records, fields: <contract>}` | Named records; the contract describes one |
| `{kind: document, schema: <contract>}` | One document |

The contracts here are files of the extension; `core.brief` and `core.result` cannot be used. `file` gives records and a document another name than `<part>.yaml` in the state folder. Each part has a file of its own. Works always use `works.yaml`, so a second part of works is refused. What the kinds can do is described in [Which kinds of state are there](state-parts.md).

`migrate` names an operation that gets `from` and `to`, the two versions, when a project goes to another version of the extension. Declare it when a new version cannot read the state of an old one.

## What is refused

`validate` stops at the first mistake:

<!-- run: fails -->
```sh
sed -i 's/operations: \[count\]/operations: [tally]/' extensions/research/extension.yaml
flowkit validate extensions/research
```
<!-- output -->
```
error:
  code: invalid_manifest
  message: skill investigate uses undeclared operation 'tally'.
  details:
    field: skill investigate
```

| Code | When |
|---|---|
| `invalid_manifest` | `format` is not 2; no skill; a name that is used but not declared; a type or relation that Core has; a rule about secrets or parts of the state is broken; a skill and an operation share a name |
| `invalid_fields` | An unknown field, or a required one is missing |
| `invalid_name`, `invalid_version`, `invalid_value` | A name, a version or a value has the wrong form |
| `invalid_use`, `invalid_address` | A route leads to a skill that does not exist or names fields it does not take; an `ext:` target has the wrong form |
| `invalid_assembly`, `unknown_assembly`, `assembly_cycle`, `assembly_limit` | A section has the wrong form or names what is not there |
| `invalid_template` | `{{…}}` names a field that the contract does not have |
| `invalid_contract`, `invalid_schema`, `schema_validation` | A [contract](contract-files.md) is wrong |
| `invalid_handler` | The handler is no `.py` file |
| `missing_file`, `invalid_path` | A named file is not there or cannot belong to the extension |
| `core_incompatible` | This Core is outside `requires.core` |

In a project, the instances of an invalid extension are broken with the same code, while the others go on. An installed version was valid when it was installed. A folder in working mode is read anew each time, so there a half-finished edit disables its instances until it is complete.

A valid manifest is not proof that the method works. The check does not run handlers or programs, does not look whether a `url` answers, and cannot say whether the instructions are good. See [How do I check an extension before others use it](../scenarios/test-extension.md).
