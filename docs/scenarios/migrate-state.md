# How do I publish a version whose state has another form?

Raise `version`, declare an operation under `migrate` that turns the old form into the new one, and test the upgrade on a copy of a project with real state. `flowkit upgrade` runs that operation for every instance with the inputs `from` and `to` and the state as the old version left it, checks what it returns against the new contracts, and switches all instances that can be loaded, or none ([what upgrade guarantees](../contracts/upgrading-extensions.md)).

In version 1.0.0 of `decisions` a question is `waiting`, `deciding` or `decided`. Version 2.0.0 keeps only `open` and `decided`.

## Starting state

Version 1.0.0 is installed and two instances use it. Each holds a question:

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
cat > extensions/decisions/contracts/question-record.yaml <<'Y'
required: [question, status]
properties:
  question: What has to be decided
  status: {type: string, enum: [waiting, deciding, decided], description: Where it stands}
Y
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md

state:
  questions: {kind: records, fields: contracts/question-record.yaml}
Y
flowkit install ./extensions/decisions
flowkit connect decisions choices --description "Решения по роботу"
flowkit connect decisions software --description "Решения по софту"
flowkit set choices questions.dds question="Какой DDS взять?" status=waiting
flowkit set software questions.ci question="Где собирать?" status=deciding
-->

<!-- run -->
```sh
flowkit state choices questions
flowkit state software questions
```

<!-- output -->
```
instance: choices
state:
  questions:
    dds:
      question: Какой DDS взять?
      status: waiting
instance: software
state:
  questions:
    ci:
      question: Где собирать?
      status: deciding
```

A project that uses the folder of the extension itself has no fixed version, so `flowkit upgrade` refuses it with `invalid_request`. To try an upgrade there, first [move the project to the installed old version](try-extension-folder.md), before you change the folder.

## A changed version needs a new number

Change the contract and try to install the folder as it is:

<!-- run: fails -->
```sh
sed -i 's/enum: \[waiting, deciding, decided\]/enum: [open, decided]/' extensions/decisions/contracts/question-record.yaml
flowkit install ./extensions/decisions
```

<!-- output -->
```
...
error:
  code: version_conflict
  message: decisions@1.0.0 is already installed with other content. Publish a new version or uninstall it first.
...
```

A version means one content. Raise `version` with every change that you hand out.

## The migration

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 2.0.0
description: Prepare decisions and record them with their reasons
migrate: migrate

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md

operations:
  migrate:
    description: Bring the list of questions into the form of this version
    inputs: contracts/versions.yaml
    outputs: contracts/nothing.yaml
    handler: operations/migrate.py

state:
  questions: {kind: records, fields: contracts/question-record.yaml}
```

<!-- file: extensions/decisions/contracts/versions.yaml -->
```yaml
# Filled by `flowkit upgrade`.
required: [from, to]
properties:
  from: The version the state was written by
  to: This version
```

<!-- file: extensions/decisions/contracts/nothing.yaml -->
```yaml
properties: {}
```

The first try renames only `waiting`:

<!-- file: extensions/decisions/operations/migrate.py -->
```python
"""The status waiting is now called open."""

import json
import sys

questions = json.load(sys.stdin)["state"].get("questions", {})
for item in questions.values():
    if item["status"] == "waiting":
        item["status"] = "open"
json.dump({"result": {}, "state": {"questions": questions}}, sys.stdout)
```

The migration is an ordinary [operation](write-operation.md) with these rules:

- It gets the state of one instance, all parts, also those that the instance has switched off. It returns under `state` every part that has to change, each one complete.
- It may not use [secrets](use-secret-in-extension.md), and it may not return a part that the new version does not declare.
- `from` can be any older version, and also a newer one when an owner goes back to this version. Accept every older one, and let state that is already in the new form come out unchanged.
- To rename a part, return its content under the new name. The file of the old part stays in the folder, and FlowKit no longer reads it.
- A part that does not change needs no mention. A new version whose contracts still accept the old state, for example with a new optional field, needs no migration at all.

## Test it on a copy

The person who upgrades cannot repair your handler, so try it first on a copy of a project that has real state. The copy is another folder, so it needs its own approval with `flowkit allow`. Installing a version changes no project; each project stays on its version until `upgrade`.

<!-- run -->
```sh
flowkit validate extensions/decisions
cp -r ~/wiki ~/wiki-copy && cd ~/wiki-copy
flowkit allow
flowkit install ~/wiki/extensions/decisions
```

<!-- output -->
```
valid: true
extension: decisions@2.0.0
...
extension: decisions@2.0.0
...
status: installed
...
approved_operations:
- name: migrate
  description: Bring the list of questions into the form of this version
  handler: operations/migrate.py
```

<!-- run: fails -->
```sh
flowkit upgrade decisions
```

<!-- output -->
```
...
error:
  code: upgrade_failed
  message: 'Nothing was changed. software cannot move to decisions@2.0.0: questions.ci/status: ''deciding'' is not one of [''open'', ''decided'']'
...
```

The migration forgot `deciding`. `details.instances` names every instance that cannot move, with the reason. Nothing was switched, `choices` included, although its state could move:

<!-- run -->
```sh
flowkit state choices questions
grep -A2 '^  decisions' flowkit.yaml
```

<!-- output -->
```
instance: choices
state:
  questions:
    dds:
      question: Какой DDS взять?
      status: waiting
  decisions:
    version: 1.0.0
    source: extensions/decisions
```

Fix the handler. The faulty 2.0.0 is installed, so the same number with other content is refused again. No project uses it yet, so remove it, install and upgrade the copy:

<!-- run -->
```sh
sed -i 's/if item\["status"\] == "waiting":/if item["status"] in ("waiting", "deciding"):/' ~/wiki/extensions/decisions/operations/migrate.py
flowkit uninstall decisions@2.0.0
flowkit install ~/wiki/extensions/decisions
flowkit upgrade decisions
flowkit state software questions
```

<!-- output -->
```
...
extension: decisions
from: 1.0.0
to: 2.0.0
status: upgraded
instances:
- instance: choices
  migrated: true
- instance: software
  migrated: true
replacements_to_review: []
code_approved: true
instance: software
state:
  questions:
    ci:
      question: Где собирать?
      status: open
```

Once a version has left your machine, do not reuse its number: publish 2.0.1.

## Upgrade the real project

<!-- run -->
```sh
cd ~/wiki && flowkit upgrade decisions
flowkit state choices questions
```

<!-- output -->
```
Switch the instances of an extension in this project to another version; its operation migrate may change their state:
...
Type yes to go on: yes
extension: decisions
from: 1.0.0
to: 2.0.0
status: upgraded
instances:
- instance: choices
  migrated: true
- instance: software
  migrated: true
...
      status: open
```

The goal is reached: every instance of the project uses 2.0.0 and its state has the new form. The changed `state/` files and `flowkit.yaml` are ordinary changes to review and commit.

## There is no way back by default

The owner can name an older version with `--to`. That runs the migration of the *target* version, and 1.0.0 has none, so its contracts must accept the state as it is now:

<!-- run: fails -->
```sh
flowkit upgrade decisions --to 1.0.0
```

<!-- output -->
```
...
error:
  code: upgrade_failed
  message: 'Nothing was changed. choices cannot move to decisions@1.0.0: questions.dds/status: ''open'' is not one of [''waiting'', ''deciding'', ''decided'']'
...
```

So tell owners to commit before they upgrade. How they upgrade, compare replaced texts and go back is in [moving a project to a new version](upgrade-extension.md).
