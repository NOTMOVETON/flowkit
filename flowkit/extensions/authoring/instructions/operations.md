# State and operations

Add state when a method has to remember its progress between sessions. Add an operation when a step must come out the same every time and code does it better than an agent. Notes, decisions and texts belong in neither.

## State parts

```yaml
state:
  works: core.works
  queue: {kind: records, fields: contracts/queue.yaml}
  progress: {kind: document, schema: contracts/progress.yaml}
```

- `core.works` is the standard list of works with nesting, order, `now` and `outcome`. Use it for everything that is started, interrupted and finished, instead of a plan or a task list of your own. Fields of your own: `works: {include: core.works, fields: {estimate: Hours of work}}`.
- `records` is a list of named records; the contract describes one record. `document` is one YAML document; its contract must allow an empty or partial document if agents fill it step by step.
- Agents change all of them with `flowkit set <instance> <part>.<record> <field>=<value>`. An operation is not needed for that.
- `{state_fields: [queue]}` in a section shows a part, `[progress.last]` one field of it. Use it in instructions and entries, not in texts for a called skill.
- The files lie in `state/` of the instance as `<part>.yaml`; `file:` chooses another name.

## Operations

```yaml
operations:
  next:
    description: Take the first waiting item from the queue and mark it as being read
    inputs: contracts/next.yaml
    outputs: contracts/item.yaml
    handler: operations/next.py
    timeout: 20
```

The handler is a Python file. It gets one JSON object on standard input and prints one on standard output.

```python
import json
import sys

request = json.load(sys.stdin)
queue = request["state"].get("queue", {})
name = next((key for key, item in queue.items() if item["status"] == "waiting"), None)
answer = {"result": {"found": name is not None}}
if name is not None:
    queue[name]["status"] = "reading"
    answer["result"]["name"] = name
    answer["state"] = {"queue": queue}
json.dump(answer, sys.stdout)
```

- Input: `inputs` as resolved from the contract, `state` with every part of the instance, `system` with `instance`, `folder` and `root`. In a call through `ext:` there is no instance: `state` is empty, `instance` and `folder` are null.
- Output: `result`, checked by the output contract, and `state` with the parts that change. Return a part completely; it is checked. Leave out parts that stay as they are. Others may work meanwhile: their changes to other fields are kept, and a field that both changed fails the call with `state_changed`. The names `ok`, `saved` and `replayed` are taken.
- `files`: an operation of a change rule that writes notes lists them here, as paths relative to the instance folder. They are then registered. Other notes that changed during the run count as somebody else's edits.
- The process runs with isolated Python, no environment variables, the extension folder as working directory, a time limit of 10 seconds unless `timeout` says up to 300, and 1 MiB of output. Rely on the standard library only. Modules next to the handler and in the extension folder can be imported.
- Expected refusals belong in `result`, for example as a field `problem`. When the process fails, the caller gets the exit code and the last 4 KB of standard error, so print there what helps and nothing secret.
- What an operation changed counts as seen by the session that called it, so return in `result` what the agent has to know about it. Other sessions get `field_changed` once when they set such a field.
- The project is not locked while an operation runs. The state it got is a copy from the moment of the call, and what it returns is merged field by field after it ends. So read state only from the input, return only what this step changes, and expect that a call can fail with `state_changed` and be made again. Never call `flowkit` from an operation.
- Effects outside the state, such as written files, are not undone when something fails later. Check first, write last, and let a repeated call with the same inputs do no harm.
- List an operation under `operations` of a skill to show its contract there. It can be called without that too: `flowkit call <instance> next '{}' --request-id <key>`.
- A person approves code: with `flowkit install` for installed versions, with `flowkit approve --path <folder>` once for a working folder.

## Change rules

`on_change` of a type acts when a note of this type is registered or found changed; `on_change` that the owner sets on a folder or file wins. `notify` shows the difference, `{hint: ...}` a short advice, `{operation: ...}` runs an operation with the inputs `path`, `id`, `event` and `edition`; its input contract must declare all four. Prefer a hint: it costs no approval. Changes made by such an operation set off no further rules.

## Moving state to a new version

If a new version changes the form of the state, declare `migrate: <operation>`. `flowkit upgrade` runs it for every instance with the inputs `from` and `to` and the state as the old version left it. Return each part that has to change in its new form. If one instance fails, nothing is switched. Let it accept every older version, and return state that is already in the new form unchanged.
