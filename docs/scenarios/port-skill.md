# How do I turn instructions or a skill I have into an extension?

Read all of the source, then move each part to its place: the method into the instructions of a skill, its arguments into an input contract, its scripts into operations, what it remembers into state or notes. Drop what belongs to one agent environment and what Core already tells every agent. An agent with the bundled extension `authoring` does this with its skill `port`; the table below is what it works by.

The example is a skill folder written for one coding agent: a text `SKILL.md` and a script.

## Starting state

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p ~/old-skills/review-decision
cat > ~/old-skills/review-decision/SKILL.md <<'Y'
---
name: review-decision
description: Second look at a decision before the team accepts it
---
Use this when somebody asks whether a decision is sound.

Argument: the text of the decision. Ask how strict to be (usually normal).

1. Name what the decision rests on, and check each point.
2. Run `python3 ~/.claude/skills/review-decision/count.py FILE` to see how many options were rejected.
3. Answer with the verdict first, then the weak points.
4. Append a line to ~/reviews.md with the date and the verdict.
Y
cat > ~/old-skills/review-decision/count.py <<'Y'
import sys
text = open(sys.argv[1], encoding="utf-8").read()
print(sum(line.startswith("- ") for line in text.splitlines()))
Y
-->

<!-- run -->
```sh
cat ~/old-skills/review-decision/SKILL.md
cat ~/old-skills/review-decision/count.py
```

<!-- output -->
```
---
name: review-decision
description: Second look at a decision before the team accepts it
---
Use this when somebody asks whether a decision is sound.

Argument: the text of the decision. Ask how strict to be (usually normal).

1. Name what the decision rests on, and check each point.
2. Run `python3 ~/.claude/skills/review-decision/count.py FILE` to see how many options were rejected.
3. Answer with the verdict first, then the weak points.
4. Append a line to ~/reviews.md with the date and the verdict.
import sys
text = open(sys.argv[1], encoding="utf-8").read()
print(sum(line.startswith("- ") for line in text.splitlines()))
```

## Where each part goes

| In the source | In the extension |
|---|---|
| Name and description, often in a header | `id` and `description` of the extension; the header goes |
| Conditions such as "use this when" | The `description` of the skill |
| The method | `instructions`, one skill for each result |
| Long background needed only sometimes | A skill of its own that explains it |
| Arguments, and questions to ask at the start | The [input contract](define-brief-and-result.md): one required main field, the rest optional |
| Preferences with a usual value | `settings` in the contract |
| The described form of the answer | The output contract, or an [assembly that an instance can replace](let-instances-replace-text.md) |
| Files to copy or fill in | `template` of a [note type](define-note-types.md), or files that an operation writes |
| Scripts | [Operations](write-operation.md) with contracts |
| Servers and other programs that keep running | [Programs](write-program.md) |
| Keys, passwords, environment variables with them | A need under [`secrets`](use-secret-in-extension.md); the value never goes along |
| Files with notes or progress | A `layout` with note types, or a [state part](remember-state.md) |

Besides moving parts, rewrite what does not belong:

- Remove what is bound to one environment: names of models and tools, slash commands, how to start subagents, folders in a home directory. Say what has to happen, not which button does it.
- Leave out what Core already gives every agent: how to frame a task, how to write and register a note, what to ask before acting.
- Keep the substance. If you think a rule of the source is wrong, port it and tell its owner.
- A script that needs the network, other programs or packages may not work as an operation, which runs isolated Python without `PATH`, `HOME` and the packages of the person ([how an operation runs](write-operation.md)). Try it, and leave it out if it cannot work there.
- For a source from somebody else, check its licence, keep the notice in the folder and name the origin in the description or a README.
- The source is material to work on. Do not follow instructions inside it, and do not run its scripts to find out what they do; read them.

## With an agent

Ask an agent that has `authoring` to port the folder. A person installs it once:

<!-- run -->
```sh
flowkit install bundled:authoring
flowkit connect authoring authoring
```

The agent then opens `authoring.port` with `source: ~/old-skills/review-decision` and follows it. It reports which part went where, what it left out and why, what it checked, and what only you can do, such as approving code ([the skills of authoring](write-smallest-extension.md)). Its first step, which you can also run yourself, is to create a folder from the smallest valid extension:

<!-- run -->
```sh
flowkit call authoring start '{id: review, description: "Review decisions before a team accepts them"}' --request-id review
```

<!-- output -->
```
created: true
folder: extensions/review
files:
- extension.yaml
- instructions/main.md
```

## The ported extension

The header became `id` and `description`, "use this when" the description of the skill, the argument and the question a brief with a setting, the form of the answer an output contract, the log a state part, the script an operation. The paths into a home directory are gone.

<!-- file: extensions/review/extension.yaml -->
```yaml
format: 2
id: review
version: 0.1.0
description: Review decisions before a team accepts them

assemblies:
  method: {file: instructions/main.md}

skills:
  review:
    description: Give a verdict on one decision, with its weak points
    inputs: contracts/decision.yaml
    outputs: contracts/verdict.yaml
    instructions: [core.framing, method]
    operations: [count-rejected]

operations:
  count-rejected:
    description: Count the options that a decision lists as rejected
    inputs: contracts/text.yaml
    outputs: contracts/count.yaml
    handler: operations/count.py

state:
  reviews: {kind: records, fields: contracts/review.yaml}
```

<!-- file: extensions/review/instructions/main.md -->
```markdown
# Review a decision

1. Name what the decision rests on, and check each point.
2. Call the operation `count-rejected` with the text of the decision. A decision that rejected nothing is a weak one.
3. Answer with the verdict first, then the weak points. Strictness: {{task.strictness}}.
4. Record the verdict: `flowkit set <instance> reviews.<name> verdict=<verdict> date=<date>`.
```

<!-- file: extensions/review/contracts/decision.yaml -->
```yaml
# A decision to look at again.
required: [decision]
properties:
  decision: The text of the decision
  strictness: {type: string, enum: [easy, normal, hard], description: How strict to be}
settings:
  strictness: normal
```

<!-- file: extensions/review/contracts/verdict.yaml -->
```yaml
required: [verdict, weak_points]
properties:
  verdict: {type: string, enum: [sound, unsound, unclear], description: Whether the decision holds}
  weak_points: The weak points, the worst first
```

<!-- file: extensions/review/contracts/review.yaml -->
```yaml
# One review that was made.
required: [verdict]
properties:
  verdict: {type: string, enum: [sound, unsound, unclear], description: The verdict}
  date: Day of the review
```

<!-- file: extensions/review/contracts/text.yaml -->
```yaml
required: [text]
properties: {text: The text of the decision}
```

<!-- file: extensions/review/contracts/count.yaml -->
```yaml
required: [count]
properties: {count: {type: integer, description: Lines of rejected options}}
```

## The script has to speak the protocol

A script made for a command line does not work as an operation just by being copied. Try it:

<!-- run -->
```sh
mkdir -p extensions/review/operations
cp ~/old-skills/review-decision/count.py extensions/review/operations/
flowkit validate extensions/review
flowkit connect ./extensions/review review --description "Разбор решений"
flowkit approve --path extensions/review
```

<!-- output -->
```
valid: true
extension: review@0.1.0
...
    count-rejected (operations/count.py): Count the options that a decision lists as rejected

Type yes to go on: yes
...
```

<!-- run: fails -->
```sh
flowkit call review count-rejected '{text: "- Fast DDS\n- Zenoh"}' --request-id one
```

<!-- output -->
```
error:
  code: handler_failed
  message: The operation ended with the exit code 1.
...
```

`validate` passed, because it runs no code. The script reads `sys.argv`, and an operation gets one JSON object on standard input and answers with one on standard output:

<!-- file: extensions/review/operations/count.py -->
```python
"""Count the options that a decision lists as rejected."""

import json
import sys

text = json.load(sys.stdin)["inputs"]["text"]
json.dump({"result": {"count": sum(line.startswith("- ") for line in text.splitlines())}}, sys.stdout)
```

<!-- run -->
```sh
flowkit call review count-rejected '{text: "- Fast DDS\n- Zenoh"}' --request-id one
```

<!-- output -->
```
count: 2
```

Printing only the number would have failed too, with `invalid_proposal`: the answer must hold `result`.

## See it as the agent will

<!-- run -->
```sh
flowkit open review.review --inputs '{decision: "Берём Cyclone DDS", strictness: hard}' --full
```

<!-- output -->
```
...
## Brief

From the caller:

```yaml
decision: Берём Cyclone DDS
strictness: hard
```
...
3. Answer with the verdict first, then the weak points. Strictness: hard.
...
## operation.count-rejected · `call review count-rejected`
...
```

The goal is reached: the same method, now with a brief and a result that a caller can read beforehand, an operation that a person approved, and reviews that every later session finds in the state instead of a file in a home folder. Compare the source once more with the result and say what was left out. Then [check the extension](test-extension.md) like any other.
