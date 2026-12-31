# How do I write an operation?

Declare it under `operations` in `extension.yaml` with a description, an input contract, an output contract and a Python file, the handler. The handler reads one JSON object from standard input and prints one on standard output. An agent runs it with `flowkit call <instance> <operation>` after a person has approved the code. Write an operation when a step has to come out the same every time and code does it better than an agent; agents already change state with `flowkit set`, so state alone needs no code.

The method `decisions` keeps open questions in a list. "Take the next one: urgent first, then in the order they were added, and mark it as being decided" is such a step: two agents should never pick differently.

## Starting state

The extension has a skill `decide`, and a state part `questions` of records with the fields `question`, `status` (`waiting`, `deciding`, `decided`) and `urgent` ([remembering between sessions](remember-state.md)).

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
cat > extensions/decisions/instructions/decide.md <<'Y'
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
Y
cat > extensions/decisions/contracts/question-record.yaml <<'Y'
required: [question, status]
properties:
  question: What has to be decided
  status: {type: string, enum: [waiting, deciding, decided], description: Where it stands}
  urgent: {type: boolean, description: Before all others}
Y
-->

## Contracts, handler, manifest

Both directions have a contract, even an empty input:

<!-- file: extensions/decisions/contracts/nothing.yaml -->
```yaml
# This operation needs no input.
properties: {}
```

<!-- file: extensions/decisions/contracts/next.yaml -->
```yaml
# The question to decide now.
required: [found]
properties:
  found: {type: boolean, description: Whether a question is left}
  name: Name of the record
  question: What has to be decided
```

A field with only a description accepts any value that is not empty, a number as well as a text. Give a field a schema, as `found` has, where a wrong type would break the caller.

<!-- file: extensions/decisions/operations/next.py -->
```python
"""Take the next waiting question, urgent ones first, and mark it as being decided."""

import json
import sys

request = json.load(sys.stdin)
questions = request["state"].get("questions", {})
waiting = [name for name, item in questions.items() if item["status"] == "waiting"]
# sorted() keeps the order of the list among questions of the same urgency.
waiting.sort(key=lambda name: not questions[name].get("urgent", False))
if waiting:
    name = waiting[0]
    questions[name]["status"] = "deciding"
    answer = {"result": {"found": True, "name": name, "question": questions[name]["question"]},
              "state": {"questions": questions}}
else:
    answer = {"result": {"found": False}}
json.dump(answer, sys.stdout)
```

The request holds `inputs` (checked against the input contract, with system fields and settings filled in), `state` (every part that the instance has not switched off, which is why the handler uses `get`) and `system` (`instance`, `folder`, `root`). The answer holds `result`, checked against the output contract, and, when something changes, `state` with each changed part complete: a record that is missing in it is deleted. An operation may change works too, but not close them; that is left to `flowkit set`. An operation of a change rule may also list the `files` it wrote ([reacting to a changed note](react-to-changed-note.md)). The exact form is in [what an operation receives and may return](../contracts/operation-call.md).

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
    operations: [next]

operations:
  next:
    description: Return the next waiting question, urgent ones first, and mark it as being decided
    inputs: contracts/nothing.yaml
    outputs: contracts/next.yaml
    handler: operations/next.py

state:
  questions: {kind: records, fields: contracts/question-record.yaml}
```

`operations: [next]` under the skill shows the contracts of `next` to the agent that carries out `decide`. The operation can be called without that too. The description is what a caller chooses by, so say what the operation does and what it changes. A name may not be that of a skill.

## Approve the code

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit set choices questions.dds question="Какой DDS взять?" status=waiting
flowkit set choices questions.rtos question="Нужна ли RTOS?" status=waiting urgent=true
```

<!-- output -->
```
valid: true
...
operations:
- next
...
notices:
- code: code_not_approved
  message: 'The code of decisions will not run until a person runs: flowkit approve --path /home/you/wiki/extensions/decisions'
...
```

`validate` checks that the handler file exists; it runs no code. `connect` already says what is missing. `flowkit brief choices.next` shows the two contracts as a caller sees them. Calling before the approval is refused:

<!-- run: fails -->
```sh
flowkit call choices next '{}' --request-id first
```

<!-- output -->
```
error:
  code: code_not_approved
  message: 'The code of decisions@1.0.0 is not approved on this machine. A person must review it and run: flowkit approve --path /home/you/wiki/extensions/decisions'
...
```

A person approves the folder once, in a terminal. The approval covers later edits of the code, so you are not asked again while you develop. An installed version is approved by `flowkit install` instead ([what a person must approve](../contracts/approvals.md)).

<!-- run -->
```sh
flowkit approve --path extensions/decisions
```

<!-- output -->
```
Let agents run the operations of this folder as programs on this computer, now and after any change in it:
...
  operations:
    next (operations/next.py): Return the next waiting question, urgent ones first, and mark it as being decided

Type yes to go on: yes
...
approved: true
...
```

## Call it

<!-- run -->
```sh
flowkit call choices next '{}' --request-id first
```

<!-- output -->
```
found: true
name: rtos
question: Нужна ли RTOS?
saved:
- questions
```

The urgent question came first, although it was added second. `saved` names the state parts that were written. Every call needs `--request-id`, a key of your own choice. Repeating a call with the same id returns the stored answer and does not run the code again, so a lost answer is safe to repeat:

<!-- run -->
```sh
flowkit call choices next '{}' --request-id first
```

<!-- output -->
```
found: true
name: rtos
question: Нужна ли RTOS?
saved:
- questions
replayed: true
```

A new id is a new call. The other question comes, and then nothing is left:

<!-- run -->
```sh
flowkit call choices next '{}' --request-id second
flowkit call choices next '{}' --request-id third
```

<!-- output -->
```
found: true
name: dds
question: Какой DDS взять?
saved:
- questions
found: false
```

"Nothing is left" is an expected answer, so the handler returns it in `result`. Put every expected refusal there, for example as a field `problem`, with a text that tells the caller what to do. The goal is reached: any agent that calls `next` gets the same question and leaves the list in order.

While you edit the handler of a working folder, use a new request id for each try: as long as the version in the manifest is the same, the same id returns the stored answer even though the code changed.

## When the handler is wrong

A caller can get the input wrong, and FlowKit refuses it before the code runs (`schema_validation`). A misspelled operation gives `unknown_operation` with the names that exist. What the handler does wrong shows after it ran. Add a question and break the handler so that it reads a field that does not exist:

<!-- run: fails -->
```sh
flowkit set choices questions.mqtt question="Нужен ли MQTT?" status=waiting
sed -i 's/questions\[name\]\["question"\]}/questions[name]["title"]}/' extensions/decisions/operations/next.py
flowkit call choices next '{}' --request-id fourth
```

<!-- output -->
```
...
error:
  code: handler_failed
  message: The operation ended with the exit code 1.
  details:
    exit_code: 1
...
```

`details.stderr` holds the end of standard error, at most 4096 bytes, so print there what helps to repair and nothing secret. Nothing was stored. An answer that does not fit the output contract is refused the same way:

<!-- run: fails -->
```sh
sed -i 's/questions\[name\]\["title"\]}/questions[name]["question"]}/; s/"found": True/"found": "yes"/' extensions/decisions/operations/next.py
flowkit call choices next '{}' --request-id fourth
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'next result/found: ''yes'' is not of type ''boolean'''
...
```

The handler changed the question to `deciding`, but none of it was saved, and the failed id can be used again:

<!-- run -->
```sh
flowkit state choices questions.mqtt
```

<!-- output -->
```
instance: choices
state:
  questions.mqtt:
    question: Нужен ли MQTT?
    status: waiting
```

A handler that does not finish in time gives `handler_timeout`, and one whose output is not a single JSON object of the right form gives `invalid_proposal`.

## The process the handler runs in

What this means for the code; the full list is in [the contract](../contracts/operation-call.md):

- Python of FlowKit in isolated mode: use the standard library only. Modules next to the handler and in the extension folder can be imported.
- No environment variables except the [secrets](use-secret-in-extension.md) the operation lists, so no `PATH` and no `HOME` either. The working directory is the extension folder.
- No sandbox: the code has the rights of the person, their files and the network. That is why a person approves it.
- 10 seconds, unless the operation says `timeout:` up to 300. At most 1 MiB of output.
- The names `ok`, `saved` and `replayed` in `result` are taken by FlowKit.
- The project is not locked while the handler runs, and other sessions may change the state meanwhile. Return only the parts that this step changes: changes of others to other fields are kept, and a field that both changed makes the call fail with `state_changed` and store nothing ([repeats and conflicts](../contracts/operation-conflicts.md)). So do not call `flowkit` from a handler, and read state only from the request.
- Files that the handler writes are not undone when the call fails. Check first, write last, and let a repeated call do no harm.

A call through `ext:decisions` has no instance: `state` is empty and `instance` and `folder` are null, so `next` would answer `found: false` there. An operation that returns `state` in such a call fails.
