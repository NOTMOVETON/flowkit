# How do I write the smallest extension?

An extension is a folder with `extension.yaml` and the files that the manifest names. The smallest one is a manifest with five fields and one skill that has a description and a text of instructions. Check the folder with `flowkit validate`, then connect the folder itself to a project: FlowKit reads it where it lies, so every edit counts at once. An extension holds a method and no data of a user; what a method produces lives in the instances ([extension and instance](../concepts/extension-and-instance.md)).

The example is an author who wants agents to prepare decisions the same way every time: name the options, compare them, recommend one. The extension is called `decisions`.

## A project to try it in

Write the extension inside a project, so that you can use each step at once:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions
```

`flowkit init` asks you to confirm and is a command for a person ([how to start a project](start-project.md)). The folder `extensions/decisions` is an ordinary folder of the project. Its place is free, but keep it outside the folders of instances: files inside an instance folder count as notes there.

## The manifest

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

All of this is required. Nothing else is.

| Field | Rule |
|---|---|
| `format` | The number `2` |
| `id` | Starts with a lowercase letter, then lowercase letters, digits, `_` and `-`. `core` is taken |
| `version` | Exactly `X.Y.Z` |
| `description` | Text, not empty |
| `skills` | At least one. Each name follows the same rule as `id` |
| `skills.<name>.description` | Text, not empty |
| `skills.<name>.instructions` | A file of the folder that ends in `.md`, the text itself as `{text: ...}`, or names of texts declared in the manifest ([replaceable texts](let-instances-replace-text.md)) |

Unknown fields are refused, so a typing mistake does not pass in silence. All other fields are listed in [what may stand in extension.yaml](../contracts/extension-yaml.md).

**Descriptions choose the skill.** An agent sees the list of skills of an instance and picks by `description` alone, before it reads any instruction. Say which result the skill gives ("Compare the options for one question and recommend one"), not that it "helps with decisions". Lists show a description on one line and cut it after 200 characters.

`flowkit validate` reads a folder, runs no code and stops at the first mistake. Run it now, before the instruction file exists:

<!-- run: fails -->
```sh
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: missing_file
  message: 'Missing file or directory: instructions/decide.md'
  details:
    path: instructions/decide.md
```

## The instructions

<!-- file: extensions/decisions/instructions/decide.md -->
```markdown
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
```

The text is written to the agent that does the work. It needs no header: the name and the description of the skill are in the manifest.

## Check and connect

<!-- run -->
```sh
flowkit validate extensions/decisions
```

<!-- output -->
```
valid: true
extension: decisions@1.0.0
description: Prepare decisions and record them with their reasons
skills:
- decide
operations: []
programs: []
secrets: []
types: []
relations: []
state: []
```

The answer lists what FlowKit found in each group, so an empty group that you meant to fill shows here. Then connect the folder, not an installed version. The first argument is its path relative to the project. The `./` makes it a path in any case: a single word such as `decisions` would be taken for the id of an installed extension. The second argument is the folder of the new instance.

<!-- run -->
```sh
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
```

<!-- output -->
```
address: choices
path: choices
extension: decisions@1.0.0
reconnected: false
working: true
initialize: ext:core.initialize
initialize_from: choices
```

`working: true` means **working mode**: FlowKit reads the folder directly ([what working mode is](../concepts/working-mode.md)). `initialize` names a skill that gets to know a new instance; the trial instance needs none. In the project, `flowkit.yaml` now names the folder and the instance:

<!-- run -->
```sh
cat flowkit.yaml
```

<!-- output -->
```
format: 2
description: Личная вики
extensions:
  decisions:
    path: extensions/decisions
instances:
  - choices
```

## See what an agent gets

`flowkit brief` shows what a caller sees before calling, `flowkit open` shows what the agent that does the work gets:

<!-- run -->
```sh
flowkit brief choices.decide
```

<!-- output -->
```
# choices.decide

Compare the options for one question and recommend one

## Inputs

```yaml
# The common brief: used by every skill that does not declare its own inputs.
required: [task]
properties:
  task: What must be done or found out
...
## Outputs

```yaml
# The common result: used by every skill that does not declare its own outputs.
required: [result]
properties:
  result: What was done or found out
```
...
```

The skill declares no contracts, so it takes the brief of Core (`task`, `context`, `scope`, `criteria`) and returns `result`. That is enough for a first version; [say what a skill takes and returns](define-brief-and-result.md) when callers have to know more.

<!-- run -->
```sh
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}'
```

<!-- output -->
```
# Working with FlowKit
...
# choices

Extension: decisions@1.0.0, working folder
Folder: `/home/you/wiki/choices`

Решения по роботу

## Skills

- `choices.decide` — Compare the options for one question and recommend one

# choices.decide
...
## Brief

From the caller:

```yaml
task: Какой DDS взять?
```
...
### From the extension `decisions`

# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
```

Read this answer as that agent and do the work once on a real question. Where you had to guess, the instructions are missing something. The goal of this scenario is reached: an agent that opens `choices.decide` gets your method.

## Change it

Edit the text and open the skill again. There is no version to raise and nothing to reinstall. `--full` repeats texts that the session already has, which otherwise are left out.

<!-- run -->
```sh
sed -i 's/Recommend one and/Recommend exactly one and/' extensions/decisions/instructions/decide.md
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}' --full | grep 'exactly one'
```

<!-- output -->
```
3. Recommend exactly one and say what would change your mind.
```

This holds only for a connected folder. A version that was installed with `flowkit install` is a copy; editing the folder it came from changes nothing until a [new version is installed](publish-extension.md).

## When an edit breaks the form

The instance depends on the folder, so a broken manifest switches it off. A misspelled key is enough:

<!-- run -->
```sh
sed -i 's/instructions:/instuctions:/' extensions/decisions/extension.yaml
```

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}'
```

<!-- output -->
```
error:
  code: broken_instance
  message: 'choices is disabled: Invalid fields in skill decide: unknown instuctions; missing instructions.'
...
```

`flowkit status` gives the same reason under `broken`. Only the instances of this extension are off; the rest of the project works ([broken instances](../contracts/broken-instances.md)). The notes of the instance stay where they are. Correct the key and the instance is back, without connecting again:

<!-- run -->
```sh
sed -i 's/instuctions:/instructions:/' extensions/decisions/extension.yaml
flowkit status
```

<!-- output -->
```
...
instances:
- address: choices
  path: choices
  extension: decisions@1.0.0
  description: Решения по роботу
  working: true
broken: []
...
```

`flowkit validate` catches such a mistake before an agent does. The codes it can answer with are listed in [what is refused in extension.yaml](../contracts/extension-yaml.md); the message names the field or the file to correct.

## A folder outside the project

Working mode trusts a folder inside the project, because the project is already approved. A folder elsewhere, such as a checkout next to the project, needs a person first:

<!-- run -->
```sh
cp -r extensions/decisions ~/decisions-elsewhere
```

<!-- run: fails -->
```sh
flowkit connect ../decisions-elsewhere elsewhere
```

<!-- output -->
```
error:
  code: path_not_approved
  message: 'The working folder /home/you/decisions-elsewhere lies outside the project. A person can approve it with: flowkit approve --path /home/you/decisions-elsewhere'
...
```

Nothing was connected. The person runs that command once; later edits need no new approval. [Operations](write-operation.md) of any working folder, inside the project too, need the same approval before they run.

## The same with an agent

The bundled extension `authoring` leads an agent through this work: cutting a practice into skills, writing the manifest and contracts, trying the result. A person installs it, then it is connected like any extension:

<!-- run: fails -->
```sh
flowkit connect authoring authoring
```

<!-- output -->
```
error:
  code: extension_not_installed
  message: 'authoring is not installed. A person can run: flowkit install bundled:authoring.'
...
```

<!-- run -->
```sh
flowkit install bundled:authoring
flowkit connect authoring authoring
```

<!-- output -->
```
Install this extension for all your projects and let agents run its operations as programs on this computer:
  extension: authoring@1.0.0
...
address: authoring
path: authoring
extension: authoring@1.0.0
...
```

Then ask the agent for what you want, for example "make an extension out of the way we take decisions" (it opens `authoring.create`) or "port this skill folder to FlowKit" (`authoring.port`, see [porting](port-skill.md)). The skills `manifest`, `contracts`, `operations` and `testing` of `authoring` are the reference of the format written for agents. New extensions go to `extensions/<id>` of the project. To use `authoring` once without connecting it, open `ext:authoring.create` ([use an extension once](use-method-once.md)).

## What next

The smallest extension has one skill and a text. Add only what the method cannot do without: [its own brief and result](define-brief-and-result.md), [texts an owner can replace](let-instances-replace-text.md), [note types](define-note-types.md), [state](remember-state.md), [operations](write-operation.md). Before others use it, [check it](test-extension.md). The folder `examples/extensions/minimal` of the FlowKit repository is an extension of exactly this size.
