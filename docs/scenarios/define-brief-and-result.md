# How do I say what a skill takes and returns?

A skill has one input, the brief, and one result. Describe each in a contract file, a short YAML that lists the fields, and name the two files under `inputs` and `outputs` of the skill. Require only the main field of the brief. A skill without contracts takes the brief of Core (`task`, `context`, `scope`, `criteria`) and returns `result`. What a brief is and who fills which field of it is in [what a brief is](../concepts/brief.md); every form a contract file may take is in [how a contract is written](../contracts/contract-files.md).

The example is the author of `decisions`, a method that compares options and recommends one. So far a caller sees only the general brief of Core, and nobody knows that the skill wants a question, or what comes back.

## Starting state

The extension of [the smallest extension](write-smallest-extension.md) is connected in working mode: one skill `decide`, its text in `instructions/decide.md`, and an instance `choices`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
Y
cat > extensions/decisions/instructions/decide.md <<'Y'
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
Y
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
-->

## The two contracts

The brief:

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

The result:

<!-- file: extensions/decisions/contracts/recommendation.yaml -->
```yaml
# What the caller goes on working with.
required: [recommendation, reasons]
properties:
  recommendation: The option to take
  reasons: Why, with the evidence
  note: Address of the note, if one was written
```

The agent sees a contract as you wrote it, with the comments, so write them for the agent. The choices you make in it:

- **Which field is required.** Ask only for what nobody can find out: here `question`. What the skill can look up or assume stays optional.
- **A description or a schema.** `question: What has to be decided` allows any value that is not empty. Write JSON Schema for a field where a wrong value would break the work, such as a choice (`enum`), a number or a list.
- **`system`** fields are filled by FlowKit from the project and the call. A caller cannot pass them. `mode` is `human` in a conversation and `agent` in an assignment, where nobody can be asked. `code` stays out when the instance names no code folder.
- **`settings`** give a field a default that the owner of an instance can change. The value comes from the brief, else from the instance, else from this default.
- **`format: reference`** marks the name of a note. FlowKit refuses a name that it does not find.
- **The result** is what the caller goes on working with, not a report about the work. Every result may also have `brief`, `assumptions` and `open_questions`; do not declare them.

## Name them in the manifest

A list of `instructions` holds names, so give the method text a name under `assemblies` and add `core.framing`, the text of Core that tells an agent what to do with a brief. A second skill, `frame`, turns a short request into a full brief: its `outputs` is the same file as the `inputs` of `decide`.

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

assemblies:
  method: {file: instructions/decide.md}

skills:
  frame:
    description: Turn a short request into a full decision brief without deciding
    outputs: contracts/question.yaml
    instructions: [core.brief_form, core.frame]
  decide:
    description: Compare the options for one question and recommend one
    inputs: contracts/question.yaml
    outputs: contracts/recommendation.yaml
    instructions: [core.framing, method]
```

## See what the caller sees

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit brief choices.decide
```

<!-- output -->
```
valid: true
extension: decisions@1.0.0
...
## Inputs

```yaml
# A question that needs a decision.
required: [question]
...
settings:
  depth: normal
```

Filled by FlowKit, do not pass: `code`, `mode`.

## Outputs

```yaml
# What the caller goes on working with.
required: [recommendation, reasons]
...
```

A result may also have `brief` (the brief actually used), `assumptions` and `open_questions` (lists of texts).
```

Open the skill without `--inputs` to get a preview: nothing is refused, and the answer names what is still missing.

<!-- run -->
```sh
flowkit open choices.decide
```

<!-- output -->
```
...
## Brief

Filled by FlowKit:

```yaml
mode: human
```

Default settings of the extension:

```yaml
depth: normal
```

Required and not supplied yet: `question`.
...
```

## A caller passes a question

Give the instance a code folder and another depth, then call with the question only:

<!-- run -->
```sh
mkdir robot-code
printf 'project:\n  code: ../robot-code\n' >> choices/instance.yaml
flowkit settings choices depth quick
flowkit open choices.decide --inputs '{question: "Какой DDS взять?"}'
```

<!-- output -->
```
...
## Brief

From the caller:

```yaml
question: Какой DDS взять?
```

Filled by FlowKit:

```yaml
code: /home/you/wiki/robot-code
mode: human
```

Settings of the instance:

```yaml
depth: quick
```
...
```

The agent gets every value with its source. `code` appeared because the instance now names it, and `depth` comes from the instance instead of the default. A value in the brief wins over both:

<!-- run -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?", depth: deep}'
```

<!-- output -->
```
...
From the caller:

```yaml
question: Какой DDS взять?
depth: deep
```
...
```

The goal is reached: a caller learns from `flowkit brief` what to pass and what comes back, and the agent that does the work gets the filled brief.

## What FlowKit refuses

A call with `--inputs` is checked before any text is given. The error names the field, nothing is recorded, and the caller repeats the call with a corrected brief.

The main field is missing:

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{context: "Два дня спорим о DDS"}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'choices.decide inputs: ''question'' is a required property'
  details:
    label: choices.decide inputs
    pointer: ''
    constraint: required
```

A value outside the schema:

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?", depth: thorough}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'choices.decide inputs/depth: ''thorough'' is not one of [''quick'', ''normal'', ''deep'']'
...
```

A field that FlowKit fills:

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?", mode: agent}'
```

<!-- output -->
```
error:
  code: system_input
  message: 'choices.decide inputs: FlowKit fills mode; do not pass them.'
...
```

A note that the map of the instance does not have:

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?", based_on: [dds]}'
```

<!-- output -->
```
error:
  code: unknown_note
  message: 'based_on: choices has no note ''dds'' in its map.'
...
```

A field that the contract does not declare is refused too, as `schema_validation`. A system field that is `required` but has no value, for example `code` in an instance without a code folder, gives `missing_system_value`. So require a system field only if the skill is useless without it: a [single call through `ext:`](use-method-once.md) has no instance and therefore none of the `instance.*` values.

## A brief that is valid but thin

FlowKit checks the form, not whether the brief says enough. `{question: "Что делать с роботом?"}` passes. What happens then is up to the agent, and `core.framing` in your instructions tells it how: with a person, say what is unclear and offer to frame first; with another agent (`mode: agent`), go on and state the assumptions in the result; if the brief cannot be carried out, return it and name the field.

For a big job the `frame` skill does that work beforehand. It takes a short request (the brief of Core) and returns the brief of `decide`, without the fields under `system`:

<!-- run -->
```sh
flowkit brief choices.frame
```

<!-- output -->
```
...
## Outputs

```yaml
# A question that needs a decision.
required: [question]
...
```

Leave out the fields under `system`.
...
```

## When the result is checked

FlowKit checks the result of a skill against its contract only when the result comes back through an [assignment](../concepts/assignment.md). Here another session executes the skill and forgets the reasons:

<!-- run: fails -->
```sh
id=$(flowkit assignments.create choices.decide --inputs '{question: "Какой DDS взять?"}' --request-id q1 --delegate --json | sed -E 's/.*"id": *"([0-9a-f]+)".*/\1/')
flowkit open --assignment $id --session executor
flowkit assignments.complete $id --outputs '{recommendation: "Cyclone DDS"}' --request-id r1 --session executor
```

<!-- output -->
```
...
Filled by FlowKit:

```yaml
code: /home/you/wiki/robot-code
mode: agent
```
...
error:
  code: schema_validation
  message: 'choices.decide outputs: ''reasons'' is a required property'
...
```

The executor got `mode: agent`, and its result was refused. The assignment stays open, and the executor completes it with both fields. In a conversation, where the agent just answers the person, nothing checks the result: there the contract is an instruction.

## Changing a contract later

The contracts are what callers rely on. An instance cannot change them ([local rules](../contracts/local-rules.md)). A new required field or a removed one breaks callers, so treat it like any change of an interface and [publish it as a new version](publish-extension.md).
