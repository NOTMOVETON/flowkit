# How do I hand a part of the work to a subagent?

Ask your agent to give that part to a subagent. The agent creates an [assignment](../concepts/assignment.md): a skill and a filled brief. It puts the id of the assignment into the task of the subagent, the subagent opens it and gets the texts it needs, and it sends back a result that FlowKit checks against the outputs of the skill. FlowKit starts no agents: the environment does that.

The participants are the agent you talk to, which owns the assignment, and the subagent, which executes it. The goal: a summary of one source, written by the subagent, with a result the owner can read. The starting state: the reading list `robotics.reading` with a registered source note `dds`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
mkdir -p robotics/reading/sources robotics/reading/summaries
printf '# DDS QoS\n\nDeadline and latency budget.\n' > robotics/reading/sources/dds.md
flowkit register robotics.reading sources/dds.md --type source
-->

## The owner creates the assignment

<!-- run -->
```sh
flowkit assignments.create robotics.reading.read \
  --inputs '{source: dds, question: "От чего зависит задержка?"}' \
  --instructions "Только раздел про QoS." --delegate --request-id read-dds > assignment.txt
cat assignment.txt
```

<!-- output -->
```
...
address: robotics.reading.read
instance: robotics.reading
extension: reading-list@1.0.0
instructions: Только раздел про QoS.
owner_session: reader
session: null
parent_id: null
delegated: true
claimed: false
inputs:
  source: dds
  question: От чего зависит задержка?
status: open
revision: 1
```

The brief is checked now: a missing or wrong field is refused with `schema_validation` and nothing is created. `--request-id` is a key the agent chooses; repeating the command with it after a lost answer returns the same assignment instead of a second one. Here the file only keeps the id for the next commands.

With `--delegate` the first other session that opens the assignment becomes its executor, so the id goes into the task of that subagent only. An environment that knows the session key of the executor beforehand can name it with `--child-session`.

## The executor opens it

The subagent has a session key of its own (`исполнитель` here) and needs nothing but the id:

<!-- run -->
```sh
id=$(sed -n 's/^id: //p' assignment.txt)
flowkit open --assignment $id --session исполнитель
```

<!-- output -->
```
# Working with FlowKit
...
# robotics.reading.read
...
### From the assignment

Только раздел про QoS.
...
Send the result with `assignments.complete`. If the brief cannot be carried out, say why with `assignments.problem`.
```

It got the working rules of FlowKit, the text of the instance that is meant to be passed on, the skill with the filled brief, and the instructions of this assignment, which win over the others ([what is passed](../contracts/delegated-context.md)). The brief says `mode: agent`, so the skill tells it to go on with assumptions rather than to ask. Nobody else can take the assignment now:

<!-- run: fails -->
```sh
id=$(sed -n 's/^id: //p' assignment.txt)
flowkit open --assignment $id --session другой
```

<!-- output -->
```
error:
  code: assignment_claimed
...
```

## The result

The executor writes the summary, registers it and sends what the outputs require. A result with a field missing is not accepted, and the assignment stays open:

<!-- run: fails -->
```sh
id=$(sed -n 's/^id: //p' assignment.txt)
flowkit assignments.complete $id --outputs '{answer: "От настроек QoS."}' --request-id done-1 --session исполнитель
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'robotics.reading.read outputs: ''summary'' is a required property'
...
```

<!-- run -->
```sh
id=$(sed -n 's/^id: //p' assignment.txt)
printf '# Задержка DDS\n\nЗависит от настроек QoS.\n' > robotics/reading/summaries/dds-latency.md
flowkit register robotics.reading summaries/dds-latency.md --type summary --session исполнитель
flowkit assignments.complete $id --outputs '{summary: dds-latency, answer: "От настроек QoS."}' --request-id done-2 --session исполнитель
```

<!-- output -->
```
...
status: completed
revision: 2
outputs:
  summary: dds-latency
  answer: От настроек QoS.
```

The owner reads the same record with `flowkit assignments.get <id>`. No message about the completion is delivered by FlowKit: the owner learns of it when the subagent finishes in its environment, or by asking. The goal is reached when `status` is `completed` and the note named in `outputs` exists. The owner checks the content itself: FlowKit checks only the form.

## If the brief cannot be carried out

The same assignment, but the source turns out to be a stub of two lines. The executor does not guess. Instead of completing, it reports the field, what it expected, what it found and what to change:

<!-- setup
cd ~/wiki
flowkit assignments.create robotics.reading.read --inputs '{source: dds}' --delegate --request-id read-dds-2 > second.txt
flowkit open --assignment $(sed -n 's/^id: //p' second.txt) --session второй
-->

<!-- run -->
```sh
id=$(sed -n 's/^id: //p' second.txt)
flowkit assignments.problem $id --problem '{field: source, expected: "стандарт целиком", actual: "заметка из двух строк", request: "Дай ссылку на спецификацию"}' --request-id p-1 --session второй
```

<!-- output -->
```
...
status: needs_input
revision: 2
problem:
  field: source
  expected: стандарт целиком
  actual: заметка из двух строк
  request: Дай ссылку на спецификацию
```

Nothing that was done is lost, and nothing is completed. Only the owner can answer, with a whole new brief:

<!-- run -->
```sh
id=$(sed -n 's/^id: //p' second.txt)
flowkit assignments.correct $id --inputs '{source: "https://www.omg.org/spec/DDS/"}' --request-id fix-1
```

<!-- output -->
```
...
inputs:
  source: https://www.omg.org/spec/DDS/
status: open
revision: 3
```

The same executor opens the assignment again, reads the new brief and goes on. The owner can also send back a result that is not good enough: `assignments.problem` on a completed assignment removes the outputs and sets `needs_output`, and the executor completes it again.

## What else is refused

| Case | Code |
|---|---|
| The session that created a delegated assignment opens it or completes it before anyone else took it | `assignment_unclaimed` |
| A session with no part in it asks for it after it was taken | `assignment_claimed` |
| The owner opens or completes it after the subagent took it, or the executor corrects the brief | `assignment_forbidden` |
| The skill, its route or the rules of its instance changed since it was created | `assignment_changed`; create a new one |
| The status does not allow the action, such as completing twice with another result | `invalid_transition` |

An assignment can also be made for a single call, `ext:<extension>.<skill>` ([using a method once](use-method-once.md)), and an executor can create children with `--parent-id`; `flowkit assignments.resume <id>` shows that executor the assignment with the results of its children. All rules are [in the contract](../contracts/assignments.md).
