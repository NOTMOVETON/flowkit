# How does one skill call another?

Declare a route under `use` of the calling skill: a name and a `target`, which is a skill of your extension or `ext:<extension>.<skill>`. The agent that carries out the caller then sees the contracts of the target under that name and opens it as `<instance>.<skill>.<name>`. A route is an offer. FlowKit does not call anything: your instructions say when to take it.

The method `decisions` should not read long sources itself. The example extension `reading-list` has a skill `read` that reads one source for a question, so `decide` offers it.

## Starting state

The extension has a skill `decide`. The project has no instance of `reading-list`, and it is not installed.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions
printf '# Decide\n\n1. Name the options.\n2. Compare them with evidence.\n3. Recommend one.\n' > extensions/decisions/instructions/decide.md
-->

## Declare the route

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
  evidence: {text: "When a claim needs a source, hand the reading to `use.check`. Then decide."}
  before_reading: {text: "Write down the exact question before you hand over the reading."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: [method, evidence]
    use:
      check:
        target: ext:reading-list.read
        required_inputs: [question]
        instructions: {text: "Read only what bears on the decision."}
        assemble: [before_reading]
    delegation: {context: [core.flowkit, core.behaviour, order]}
```

| Field of a route | Goes to |
|---|---|
| `target` | The skill that is called. A route written as a plain string is its target; a list of names offers own skills under their own names |
| `instructions` | The called skill, as a layer of instructions from the calling skill |
| `assemble` | The caller: named texts shown beside the route |
| `required_inputs` | The caller: fields that must be filled on this route, in addition to the contract of the target |

Neither kind of text may show state, and placeholders in them follow the contract they are filled from ([replaceable texts](let-instances-replace-text.md)).

Connect the extension and open `decide`. The route leads to an extension that is not installed yet:

<!-- run -->
```sh
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}'
```

<!-- output -->
```
...
## use.check · `choices.decide.check`

Not available: reading-list is not installed. A person can run: flowkit install <source>, where the source is its folder or git+<url>.
```

The skill still opens: a route that cannot be followed is marked, and the rest of the instructions stays. So write the instructions so that the method does not break without the helper. A person installs it:

<!-- run -->
```sh
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}' --full
```

<!-- output -->
```
...
## use.check · `choices.decide.check`

Read one source for a question and keep a summary of it

### Inputs

```yaml
# What to read and what for.
required: [source]
...
```

Filled by FlowKit, do not pass: `folder`, `mode`.

Required on this route: `question`.

### Outputs
...
Write down the exact question before you hand over the reading.
...
```

The caller gets the contracts and your `assemble` text, and not the method of `read`: that stays with whoever carries it out.

## Take the route

The agent opens the address of the route with the brief of the target:

<!-- run -->
```sh
flowkit open choices.decide.check --inputs '{source: "https://example.org/dds", question: "Что там про задержку?"}'
```

<!-- output -->
```
...
# choices.decide.check

Read one source for a question and keep a summary of it
...
### From the extension `reading-list`
...
# Read a source
...
### From the calling skill

Read only what bears on the decision.
...
```

The target is used here without an instance of `reading-list`, as a single call: it has no state, default settings and no `instance.*` values, which is why `folder` was not filled ([use an extension once](use-method-once.md)). It is the version that the project declares for `reading-list`, otherwise the newest one installed, so do not rely on details of one version. A route may also lead to a connected instance, if the owner attaches one in `instance.yaml` ([change an instance](adjust-instance.md)).

The goal is reached: `decide` offers reading with its contract, and the reading follows the method of `reading-list` with your restriction added. A required input that is missing is refused before anything is given:

<!-- run: fails -->
```sh
flowkit open choices.decide.check --inputs '{source: "https://example.org/dds"}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'choices.decide.check inputs: this route also requires question.'
...
```

## An executor in another session

An agent that hands `decide` to a subagent creates an [assignment](../concepts/assignment.md). The executor has not entered your instance, so it gets the skill and the texts of `delegation.context`, not the `entry`:

<!-- run -->
```sh
id=$(flowkit assignments.create choices.decide --inputs '{task: "Какой DDS взять?"}' --request-id a1 --delegate --json | sed -E 's/.*"id": *"([0-9a-f]+)".*/\1/')
flowkit open --assignment $id --session subagent
```

<!-- output -->
```
# Working with FlowKit
...
## What you decide
...
Collect questions first, then decide them one by one with the skill `decide`.

# choices.decide
...
mode: agent
...
## use.check · `choices.decide.check`
...
```

`order` arrived because `delegation.context` lists it. Without the field the executor gets the skill and the rules of the instance, and may not know how to work with FlowKit. For a skill that is usually handed out, write `delegation: {context: [core.flowkit, core.behaviour, <your order of work>]}` ([which texts an executor gets](../contracts/delegated-context.md)).

## When the route cannot be used

An instance may limit which other extensions it uses. The route then shows as not available, and opening it is refused:

<!-- run -->
```sh
printf 'extensions: none\n' >> choices/instance.yaml
```

<!-- run: fails -->
```sh
flowkit open choices.decide.check --inputs '{source: x, question: y}'
```

<!-- output -->
```
error:
  code: not_visible
  message: 'ext:reading-list.read cannot be used from choices: its instance file does not make reading-list visible.'
...
```

`validate` checks routes to your own skills: an unknown target or a required input that the target does not declare.

<!-- run: fails -->
```sh
sed -i 's/target: ext:reading-list.read/target: reed/' extensions/decisions/extension.yaml
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: invalid_use
  message: skill decide use check targets unknown skill 'reed'.
...
```

A route into another extension, `ext:...`, is checked only when it is opened, because the extension may be installed later. So open every such route once before you publish. Routes that lead back to where they started give `route_cycle` ([what an agent gets when it opens a skill](../contracts/skill-text.md)).
