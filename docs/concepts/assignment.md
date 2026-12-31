# How does an assignment differ from opening a skill?

Opening a skill gives its texts to the session that asks, and nobody keeps a record of what was asked. An assignment hands the job to somebody: it records who asked, what was asked and who does it, gives the executor the texts it needs, and checks the form of the result before accepting it. Use it when one agent gives a part of its work to another, such as a subagent that has not seen the conversation.

| | `open <skill>` | assignment |
|---|---|---|
| Who does the job | the session itself | the executor, which the owner of the assignment chose |
| The brief | used and gone | stored; the owner can correct it |
| The result | whatever the agent says | sent with `assignments.complete` and checked against the contract of the skill |
| "I cannot do this" | said in the conversation | `assignments.problem`, which the owner reads |
| When the skill or its rules change | the next opening gets the new ones | the assignment can still be read but no longer carried out (`assignment_changed`) |

FlowKit starts no agent. The environment does: the one who creates the assignment puts its id into the task of a subagent, and the subagent opens it.

## One round

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit assignments.create robotics.frame --inputs '{task: "Разобраться с задержкой DDS"}' --delegate --request-id задержка --session главный --json > ~/assignment.json
sed 's/.*"id": "\([0-9a-f]*\)".*/\1/' ~/assignment.json > ~/id
flowkit open --assignment $(cat ~/id) --session помощник
```

<!-- output -->
```
...
mode: agent
...
## Assignment
...
status: open
...
```

The session `помощник` became the executor by opening the assignment. It got the context that the skill names for executors, the brief with `mode: agent`, which tells it to go on with stated assumptions instead of asking, and the skill. It did not get the conversation of its caller. A second session that opens the same id is refused with `assignment_claimed`: the random id is the permission to take the job, so it goes to the executor alone. An environment that knows the session key of the subagent in advance can name it with `--child-session` instead of `--delegate`.

A result of the wrong form is not accepted:

<!-- run: fails -->
```sh
flowkit assignments.complete $(cat ~/id) --outputs '{answer: "4 мс"}' --request-id первая --session помощник
```

<!-- output -->
```
error:
  code: schema_validation
...
```

<!-- run -->
```sh
flowkit assignments.complete $(cat ~/id) --outputs '{task: "Измерить задержку обмена под нагрузкой"}' --request-id вторая --session помощник
flowkit assignments.get $(cat ~/id) --session главный
```

<!-- output -->
```
...
status: completed
...
outputs:
  task: Измерить задержку обмена под нагрузкой
```

FlowKit checked the form, not the content. Whether the result is good is for the owner to judge, who can send the problem back with `assignments.problem`.

## Where the line is

The difference is not whether another agent is involved but whether there is something to hand over and check. A skill that you open and follow yourself needs no assignment, even if you asked a subagent to look something up on the way. An assignment may be given to the session that creates it, when you want the form of your own result checked: without `--delegate` and `--child-session` the executor is the owner.

A [work](work.md) is something else: it is a record of what has to be finished, lies in the state and travels with git. An assignment is one hand-over of a job; it is kept in `.flowkit/` of this machine and may name a work. All transitions and refusals are in [assignments](../contracts/assignments.md), what the executor receives in [delegated context](../contracts/delegated-context.md), and the steps in [hand work to a subagent](../scenarios/hand-work-to-subagent.md).
