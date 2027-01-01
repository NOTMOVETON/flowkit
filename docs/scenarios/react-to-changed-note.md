# How does an extension react when a note changes?

Give the note type an `on_change` rule. `notify` shows the difference, `{hint: <text>}` gives your advice, and `{operation: <name>}` runs an operation of the extension. What an agent sees at each moment is said in [the contract of change rules](../contracts/change-rules.md). The report reaches the sessions that are bound to the note, for example the one that wrote it or one that follows the instance ([what a session hears](../contracts/bindings.md)). Prefer a hint: it runs no code and needs no approval.

The method `decisions` wants two things when a decision changes: that the agent who wrote it checks what relies on it, and that a list of all decisions stays up to date.

## Starting state

The extension has a skill `decide`. Its manifest gets a type `decision` with a rule:

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
-->

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

assemblies:
  method: {file: instructions/decide.md}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: [method, core.write_note]

types:
  decision:
    description: One decision with its reasons and the options that were rejected
    when: A question was decided
    on_change: {hint: "Check the notes and works that rely on this decision."}
```

<!-- run -->
```sh
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
mkdir choices/decided
```

## A hint

A session writes a decision and registers it. The registration already answers with the hint, and `flowkit follow` without a name shows that the session is now bound to the note, because it wrote a note that has a rule:

<!-- run -->
```sh
printf '# DDS: Fast DDS\n' > choices/decided/dds.md
flowkit register choices decided/dds.md --type decision
flowkit follow
```

<!-- output -->
```
...
effects:
- instance: choices
  path: decided/dds.md
  id: dds
  event: new
  edition: 1
  action: hint
  hint: Check the notes and works that rely on this decision.
bound:
- instance: choices
  why: wrote
  note: dds
  path: decided/dds.md
```

Later the owner edits the note in an editor. An agent environment tells FlowKit that the file was saved; here `changed` does that by hand:

<!-- run -->
```sh
printf '# DDS: Cyclone DDS\n' > choices/decided/dds.md
flowkit changed choices/decided/dds.md
```

<!-- output -->
```
`choices:dds` (decided/dds.md) changed. It is registered as edition 2.
...
-# DDS: Fast DDS
+# DDS: Cyclone DDS
...
Check the notes and works that rely on this decision.

If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.
```

The session gets the difference and your hint in one text. The edit was registered without a question to the owner: a file with a change rule is one where an edit is expected ([how a changed file is noticed](../contracts/change-detection.md)). How a session learns of a change without being asked depends on the environment ([environments](../contracts/environments.md)); `flowkit wait` waits for the next event.

## An operation instead

A hint leaves the work to the agent. If a step must happen every time, run code. FlowKit calls the operation with four inputs, `path`, `id`, `event` and `edition`, and its input contract must declare all of them:

<!-- file: extensions/decisions/contracts/changed.yaml -->
```yaml
# What FlowKit passes to the operation of a change rule.
required: [path, id, event, edition]
properties:
  path: Path of the note in the instance
  id: Id of the note
  event: What happened to it
  edition: {type: integer, description: Edition after the change}
```

<!-- file: extensions/decisions/contracts/indexed.yaml -->
```yaml
required: [listed]
properties: {listed: {type: integer, description: Decisions in the list}}
```

<!-- file: extensions/decisions/operations/index.py -->
```python
"""Keep the list of decisions in decided/index.md up to date."""

import json
from pathlib import Path
import sys

request = json.load(sys.stdin)
folder = Path(request["system"]["folder"]) / "decided"
titles = [f"- [{path.read_text(encoding='utf-8').splitlines()[0].lstrip('# ')}]({path.name})"
          for path in sorted(folder.glob("*.md")) if path.name != "index.md"]
(folder / "index.md").write_text("# Решения\n\n" + "\n".join(titles) + "\n", encoding="utf-8")
json.dump({"result": {"listed": len(titles)}, "files": ["decided/index.md"]}, sys.stdout)
```

The handler names under `files` the notes it wrote, relative to the instance folder. FlowKit registers those that were registered before and sets off no rules for them. Declare the operation, and put it in place of the hint. `urgent: true` beside a hint or an operation tells the agent to handle the change now instead of mentioning it; use it only for what cannot wait.

<!-- run -->
```sh
cat >> extensions/decisions/extension.yaml <<'Y'

operations:
  index:
    description: Rewrite the list of decisions
    inputs: contracts/changed.yaml
    outputs: contracts/indexed.yaml
    handler: operations/index.py
Y
sed -i 's/on_change: .*/on_change: {operation: index, urgent: true}/' extensions/decisions/extension.yaml
printf '# Решения\n' > choices/decided/index.md
flowkit register choices decided/index.md
printf '# DDS: Zenoh\n' > choices/decided/dds.md
flowkit register choices decided/dds.md
```

<!-- output -->
```
...
  action: operation
  operation: index
  problem:
    code: code_not_approved
...
```

A rule that runs code needs the approval of a person. The note is registered all the same, and the operation did not run. A registration is not repeated: approving later does not run the operation for it, so let the next change run it, or call it with `flowkit call` and register the files it wrote yourself, because a call registers none. Only an edit that is not registered yet is tried again, at every check ([when a rule fires](../contracts/change-rules.md)). A person approves, and the next change runs it:

<!-- run -->
```sh
flowkit approve --path extensions/decisions
printf '# DDS: Zenoh, проверено\n' > choices/decided/dds.md
flowkit register choices decided/dds.md
cat choices/decided/index.md
```

<!-- output -->
```
...
effects:
- instance: choices
  path: decided/dds.md
  id: dds
  event: changed
  edition: 4
  action: operation
  operation: index
  result:
    listed: 1
  registered:
  - decided/index.md
# Решения

- [DDS: Zenoh, проверено](dds.md)
```

The goal is reached: the list follows the decisions without anybody asking for it.

This works because `index.md` was a note before the run. A file that the operation creates stays `unregistered` in the effect, for the agent to register with a type. A file that changed during the run and is not named counts as somebody else's edit (`changed_meanwhile`). So name exactly what the code wrote; every case is in [what an operation of a rule may write](../contracts/change-rules.md).

## A contract without one of the inputs

FlowKit passes the four inputs each time the rule fires. An extension whose contract does not take them is refused before anything can fail. Leave `edition` out:

<!-- run: fails -->
```sh
sed -i 's/required: \[path, id, event, edition\]/required: [path, id, event]/; /edition:/d' extensions/decisions/contracts/changed.yaml
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: invalid_manifest
  message: 'type decision on_change: FlowKit calls index with the inputs path, id, event, edition, but its contract does not have edition.'
...
```

In [working mode](../concepts/working-mode.md) the instances of the extension are disabled with this error until the contract is right. A rule that an owner writes into `instance.yaml` or a map is not checked against the contract: there the mistake shows as a `problem` of the effect when the rule fires, and the registration stands.

## Where the rule applies

`on_change` of a type is the default for notes of that type. The owner of an instance may set another rule on a folder or on one note, and the one closest to the file wins ([which change rule applies](../contracts/change-rules.md), [what a change rule is](../concepts/change-rule.md)). The rule fires when a command notices the change, whoever ran it; FlowKit has no process that watches files. A session that is not bound to the note does not hear of it, but the operation has run all the same. If the method depends on these events, let a skill or the `entry` say when to run `flowkit follow <instance>`.
