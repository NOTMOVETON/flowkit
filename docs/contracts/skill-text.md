# What does an agent get when it opens a skill?

`flowkit open <instance>.<skill> --inputs '{…}'` gives one text with everything an executor needs for the job: the resolved brief with the origin of every value, the contracts of input and result, the instructions of all who have a say, the skills and operations that can be called, and the record of the work if one was named. In front of it stand the parts of the [project and instance entry](entries.md) that the session does not have yet. The inputs are checked before anything is given: a brief that breaks its contract is refused, and the session gets no instructions for a job that is not defined.

`flowkit brief <instance>.<skill>` is the smaller answer for a caller: what the skill is for and what it takes and returns, without its instructions.

## The order of the text

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
printf 'skills: {read: {add: Числа всегда с единицами измерения.}}\n' >> robotics/reading/instance.yaml
printf '# Датчик тока\n\nПоказания запаздывают на 5 мс.\n' > robotics/sensor.md
flowkit register robotics sensor.md
flowkit set robotics.reading works.ina title="Прочитать про INA228"
flowkit open robotics.reading
-->

The session here has the entries already, so the answer begins with the skill:

<!-- run -->
```sh
flowkit open robotics.reading.read --work ina \
  --inputs '{source: "Статья об INA228", question: "Какая задержка?", known: ["robotics:sensor"]}'
```

<!-- output -->
```
# robotics.reading.read

Read one source for a question and keep a summary of it

## Brief

From the caller:
...
source: Статья об INA228
question: Какая задержка?
known:
- robotics:sensor
...
Filled by FlowKit:
...
folder: /home/you/wiki/robotics/reading
mode: human
...
Default settings of the extension:
...
length: normal
...
## Inputs
...
Filled by FlowKit, do not pass: `folder`, `mode`.

## Outputs
...
A result may also have `brief` (the brief actually used), `assumptions` and `open_questions` (lists of texts).

## Instructions

When these texts disagree, the later one wins: the instructions of the extension, then the rules of the instance and of its repository, then the instructions of the assignment.

### From the extension `reading-list`
...
# Read a source
...
### Rules of the instance `robotics.reading`

Числа всегда с единицами измерения.

## operation.next · `call robotics.reading next`
...
## Work `ina`
...
title: Прочитать про INA228
status: active
skill: read
...
Keep it current while you work: `set robotics.reading works.ina <field>=<value>`.
```

| Part | Content |
|---|---|
| Entries | What the session does not have of the project part and of the entry of the instance. A session that has both gets none, except sections whose text has changed |
| Address and description | The address as it was called, also when it is a route such as `code.discuss.research` |
| Brief | All values that are known, grouped by who supplied them (below) |
| Inputs, Outputs | Both [contracts](contract-files.md) as their author wrote them, with comments. Below them stands what the text does not say: which fields FlowKit fills, which a route requires besides, that fields under `system` do not belong into a result, and the three fields that every result may have |
| Instructions | One sentence about priority, then the texts by origin: the extension, the calling skill, the instance, the assignment. A heading names each origin. An origin with nothing to say is left out |
| Routes | For every `use` of the skill, those of the extension first and then those [attached by the instance](local-rules.md): address, description, both contracts, and the text the extension adds for the caller. The instructions of the other skill are not here; whoever carries it out opens it |
| Operations | For every operation the skill declares: how to [call](operation-call.md) it, description, both contracts. The code is not shown and not mentioned |
| Work | With `--work`: the whole record as it is after this call |

The parts of the skill are always given, also when the session had them a minute ago. Only the entries in front are left out once they are known. The parts of a skill also stay together: under a [budget](answer-size.md) the skill comes whole or not at all.

## The brief shows who said what

| Heading | Origin | Who can change it |
|---|---|---|
| From the caller | `--inputs` | The caller |
| Filled by FlowKit | Fields under `system` in the contract, such as `folder` and `mode` | Nobody; passing one is refused |
| Settings of the instance | Fields under `settings` whose value stands in `instance.yaml` | The caller for this call, `flowkit settings` for all |
| Default settings of the extension | Fields under `settings` with the default of the extension | The caller, or the instance |

A value of the caller wins over the setting of the instance, and that over the default. A system field without a value in this project, for example `caller.project.code` when no instance calls, is not shown. If the contract requires it, the call is refused with `missing_system_value`. `mode` is `human` for a skill that a session opens itself and `agent` when it was opened through an [assignment](assignments.md).

Placeholders `{{task.<field>}}` in the instructions are filled from this brief. A field nobody supplied leaves `[task.<field> not supplied]` in the text, so the gap is visible. A value is inserted once and as data: `{{…}}` inside a value stays as it is, and a value that is no text, or a text with line breaks or backticks, is written as JSON.

## Whose instructions stand there

- **The extension:** the text the skill declares, with the assemblies that the instance [replaces](local-rules.md) already replaced.
- **The calling skill:** what a route adds under `instructions`, if the skill was reached through one. The sentence about priority does not name this origin; it ranks [with the extension](local-rules.md).
- **The instance:** the `add` for this skill in `instance.yaml`. The general `rules` of the instance and the repository rules are not repeated here, because the entry in front has given them. An executor in another session has no such entry; for it the `rules` stand [in this place](delegated-context.md), before the `add`.
- **The assignment:** its own `instructions`, if the skill was opened through one.

Which text wins when two disagree, and what an instance cannot change, is settled in [Which text wins](local-rules.md).

## With and without inputs

Without `--inputs` the call is a look at the skill, not a job. Nothing is validated, and the brief names what is missing:

<!-- run -->
```sh
flowkit open robotics.reading.read | grep 'not supplied'
```

<!-- output -->
```
Required and not supplied yet: `source`.
```

With `--inputs`, even with an empty `{}`, the brief must fulfil the contract. This is the line between the two: `--inputs '{}'` is a job without a source and is refused.

<!-- run: fails -->
```sh
flowkit open robotics.reading.read --inputs '{question: "Какая задержка?"}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'robotics.reading.read inputs: ''source'' is a required property'
  details:
    label: robotics.reading.read inputs
    pointer: ''
    constraint: required
```

A field that the contract declares with `format: reference` must name a registered note. A name without an address is looked for in the calling instance (`--from`), else in the instance of the skill:

<!-- run: fails -->
```sh
flowkit open robotics.reading.read --inputs '{source: "Статья", known: [sensor]}'
```

<!-- output -->
```
error:
  code: unknown_note
  message: 'known: robotics.reading has no note ''sensor'' in its map.'
  details:
    field: known
    reference: sensor
```

`robotics:sensor` is right here, because the note belongs to `robotics`. A reference with an edition is accepted up to the current edition; the old text itself need not be kept. A name in an ordinary text field is not checked at all, whatever it looks like.

## With a work

`--work <name>` needs a living work of the instance the skill belongs to. The record is shown and the opening is written into it: `skill` becomes the name of the skill, and an `open` work becomes `active`. A work whose prerequisites are not done refuses that with `blocked`; [the rules of works](works.md) have the conditions. The session is then bound to the work and [hears of changes to it](bindings.md). When a budget leaves the skill out, the work was not begun and stays as it was.

This happens without `--inputs` too: who only wants to look at a skill leaves `--work` out. A single call with `ext:` works in no instance, even with `--from`, so `--work` is refused there with `invalid_request`.

## `brief` for the caller

<!-- run -->
```sh
flowkit brief robotics.reading.next
```

<!-- output -->
```
# robotics.reading.next

Return the item that is being read, or start the next waiting one, by priority and then in order

### Inputs

```yaml
# Nothing has to be passed.
properties: {}
```

### Outputs

```yaml
required: [found]
properties:
  found: {type: boolean, description: Whether there is something to read}
  name: {type: string, description: Name of the item in the queue}
  item: {type: object, description: The item as it is now}
```
```

`brief` takes the address of a skill or, as here, of an operation. For a skill it gives the description, both contracts and the inputs that the route requires besides. There are no entries, no values, no instructions and no operations in it. It writes nothing: no work is begun, nothing counts as received, and the result has only the field `text`, without a token. An agent uses it before it hands a job to somebody else. The address of an instance alone is refused with `invalid_request`.

## Refusals

A refused `open` gives no text, begins no work, and leaves what the session has received as it was. The same call may be repeated after the correction.

| Code | When |
|---|---|
| `schema_validation` | A value breaks the contract, a required field is missing, a field is unknown, or a field that the route requires was not passed. `pointer` names the place |
| `system_input` | The caller passed a field that FlowKit fills; `fields` names it |
| `missing_system_value` | The contract requires a system field and the project has no value for it. The caller cannot help; the facts of the instance have to be completed |
| `invalid_note_reference`, `unknown_note` | A reference is malformed, or no registered note has it |
| `unknown_skill`, `skill_disabled` | The address names no skill or route (`known` lists them), or the instance has switched the skill off |
| `not_visible` | The skill belongs to an extension that the calling instance [does not see](visibility.md) |
| `broken_instance`, `unknown_instance` | The instance is disabled, or there is none with this address |
| `route_cycle`, `route_limit` | Routes lead back to where they began, or too many follow each other |
| `unknown_work`, `work_closed`, `blocked` | The work does not exist, is closed, or waits for others |
| `context_overflow` | The answer is larger than `--limit-bytes`, or a budget is too small for anything |

A route that cannot be followed does not refuse the skill that offers it. Its part says `Not available:` with the reason, and the rest is as usual.

## How to detect a violation

Open the skill and compare with the sources: the text under "Inputs" is the contract file, character for character; every value in the brief stands under exactly one origin; `flowkit state <instance> works.<name>` shows the same record as the last part. It would be a violation if instructions were given together with a refusal, if a passed system field took effect, if the text of an instance stood above that of the extension, or if the instructions of a used skill appeared in the text of its caller.
