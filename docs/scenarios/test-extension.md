# How do I check an extension before others use it?

Check the form with `flowkit validate`, connect the folder as a trial instance, and read what a caller and an agent get from it: `brief`, `open --full`, a single call through `ext:`, an executor in another session and an instance with local rules. Run each operation once with good and bad input. Then do the work once on a real case as the agent that has to follow your texts. `validate` checks the form only; it judges no text and runs no code.

## Starting state

The author has a folder `extensions/decisions` with one skill `decide`, whose brief has the fields `question` and `depth`, two named texts `method` and `criteria`, and an operation `count`. Its handler has a mistake that nobody has seen yet.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
cat > extensions/decisions/contracts/question.yaml <<'Y'
required: [question]
properties:
  question: What has to be decided
  depth: {type: string, enum: [quick, normal, deep], description: How far to compare}
system:
  folder: instance.folder
  mode: call.mode
settings:
  depth: normal
Y
printf 'properties: {}\n' > extensions/decisions/contracts/nothing.yaml
printf 'required: [count]\nproperties: {count: {type: integer, description: Open questions}}\n' > extensions/decisions/contracts/count.yaml
printf 'import json, sys\njson.dump({"result": {"count": 0}}, sys.stdout\n' > extensions/decisions/operations/count.py
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

assemblies:
  method: {file: instructions/decide.md}
  criteria: {text: "Compare by effort, risk and how hard it is to go back."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    inputs: contracts/question.yaml
    instructions: [core.framing, method, criteria]
    operations: [count]

operations:
  count:
    description: Count the open questions
    inputs: contracts/nothing.yaml
    outputs: contracts/count.yaml
    handler: operations/count.py
Y
-->

## 1. The form

<!-- run -->
```sh
flowkit validate extensions/decisions
```

<!-- output -->
```
valid: true
extension: decisions@1.0.0
...
```

`validate` checks fields, files, contracts, placeholders, assembly names, the routes into your own skills and that each handler file exists. It stops at the first error and names the place. What it does not see is what the next steps are for.

## 2. A trial instance

Connect the folder as an instance that you will throw away. It is a [working folder](try-extension-folder.md), so edits count at once. A scratch project is best; in a project in use, agree with the owner first.

<!-- run -->
```sh
flowkit connect ./extensions/decisions trial --description "Проба"
flowkit brief trial.decide
```

<!-- output -->
```
...
# trial.decide

Compare the options for one question and recommend one

## Inputs
...
Filled by FlowKit, do not pass: `folder`, `mode`.
...
```

`brief` is everything a caller sees before calling. Ask: would somebody who sees only this know what to pass and what comes back? Then take a real question and open the skill:

<!-- run -->
```sh
flowkit open trial.decide --inputs '{question: "Какой DDS взять?"}' --full
```

<!-- output -->
```
# Working with FlowKit
...
## Brief

From the caller:

```yaml
question: Какой DDS взять?
```
...
# Decide

Compare the options and recommend one.

Compare by effort, risk and how hard it is to go back.
...
```

`--full` is all that the agent gets; without it, texts that the session already has are left out. Read it as that agent: is anything missing that you know and the text does not say?

## 3. Without an instance, and in another session

A skill can be used once through `ext:`, without an instance. It then has no state, default settings and no `instance.*` values; `--from <instance>` adds the `caller.*` values. The skill should still make sense, or say what it needs:

<!-- run -->
```sh
flowkit open ext:decisions.decide --inputs '{question: "Какой DDS взять?"}' --full
```

<!-- output -->
```
...
# ext:decisions.decide
...
mode: human
...
## operation.count · `call ext:decisions count`
...
```

`folder` is gone, because there is no instance. An executor that gets the skill as an [assignment](../concepts/assignment.md) has not entered your instance:

<!-- run -->
```sh
id=$(flowkit assignments.create trial.decide --inputs '{question: "Какой DDS взять?"}' --request-id t1 --delegate --json | sed -E 's/.*"id": *"([0-9a-f]+)".*/\1/')
flowkit open --assignment $id --session executor
```

<!-- output -->
```
# trial.decide

Compare the options for one question and recommend one
...
```

It starts with your skill and has no manual of FlowKit, because this skill has no `delegation.context` ([a route to another skill](call-another-skill.md) shows how to add it). Is everything there that the skill relies on?

## 4. Local rules of an owner

Put into the trial instance what an owner would put there, and check that it fits:

<!-- run -->
```sh
printf 'rules: Отвечай по-русски.\nsettings: {depth: quick}\nskills:\n  decide:\n    add: Назови цену ошибки.\n    replace:\n      criteria: {text: "Сравнивай по задержке."}\n' >> trial/instance.yaml
flowkit rules trial --check
flowkit open trial.decide --inputs '{question: "Какой DDS взять?"}' --full
```

<!-- output -->
```
instance: trial
file: /home/you/wiki/trial/instance.yaml
valid: true
problems: []
...
Settings of the instance:

```yaml
depth: quick
```
...
Сравнивай по задержке.

### Rules of the instance `trial`

Назови цену ошибки.
...
```

If there is a part that a team would want to change and you cannot replace it, [give it a name](let-instances-replace-text.md).

## 5. Operations

A person approves the folder once; then call each operation:

<!-- run -->
```sh
flowkit approve --path extensions/decisions
```

<!-- run: fails -->
```sh
flowkit call trial count '{}' --request-id try
```

<!-- output -->
```
error:
  code: handler_failed
  message: The operation ended with the exit code 1.
...
```

`validate` had passed: the handler file exists, and it has a syntax error. Only a call finds that. Fix it and call again; a failed request is not recorded, so the same id can be used:

<!-- run -->
```sh
printf 'import json, sys\njson.dump({"result": {"count": 0}}, sys.stdout)\n' > extensions/decisions/operations/count.py
flowkit call trial count '{}' --request-id try
```

<!-- output -->
```
count: 0
```

Then try wrong input, the same request id twice, and the expected refusals. If the extension declares secrets, try the operation without the secret and with a made-up one; `flowkit secrets trial` lists every need. A change rule fires only on a real change, and [`validate` does not check its inputs](react-to-changed-note.md).

## What else to try

- State: create, change and remove a record with `flowkit set`, and try a value that must be refused.
- Notes: write one note of every type from its template, register it and link it with every relation.
- Programs: start each with `flowkit run`, end it with Ctrl-C, and look at what [`flowkit programs`](write-program.md) shows meanwhile.
- Routes into other extensions: open each once, because `validate` does not check them.
- The likely wrong turn: a brief without the optional fields, and a request that belongs to a neighbouring skill.

## What the owner sees when an edit breaks the form

An extension that has become invalid switches off its own instances, not the project:

<!-- run -->
```sh
sed -i 's/instructions:/instuctions:/' extensions/decisions/extension.yaml
flowkit status
sed -i 's/instuctions:/instructions:/' extensions/decisions/extension.yaml
```

<!-- output -->
```
...
broken:
- address: trial
  path: trial
  extension: decisions
  reason:
    code: invalid_fields
    message: 'Invalid fields in skill decide: unknown instuctions; missing instructions.'
...
```

The codes of `validate` and what each means are in [what is refused in extension.yaml](../contracts/extension-yaml.md).

## Clean up and report

Remove the trial instance. Its extension leaves the project too, when nothing else uses it:

<!-- run -->
```sh
flowkit disconnect trial
rm -r trial
```

<!-- output -->
```
address: trial
path: trial
connected: false
extension_removed: decisions
```

Say what you ran, what you saw and what was not tried. The goal is reached when somebody who did not write the extension could use it from `brief` and `open` alone, every operation has run, and the local rules of an owner fit. A new version of an installed extension needs one more step: [test the upgrade on a copy](migrate-state.md) if the state changed.
