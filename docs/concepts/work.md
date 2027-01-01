# What is a work?

A work is a record of something started that has to be finished: a discussion, a calculation, a feature. It says what the question is, what is going on now, what is still open and what came out, so that another session, or you a week later, can go on without the earlier conversation. A work lives in the [state](state.md) of one instance until it is done or cancelled, and then in the archive.

## A work, and what is not one

| You have | It is |
|---|---|
| "Find out whether we fit into 10 ms" | a work: it can be finished, and the result matters |
| the answer, with the reasons for it | a [note](note.md); the work names it under `materials` |
| one item of a reading queue | a record of another state part: it has the fields its extension declares and none of the rules below |
| a small question that came up on the way | a line under `open` of the work |
| a big question that came up on the way | a child work of its own |
| a part of the job handed to a subagent | an [assignment](assignment.md), which may name the work |

The difference between the last two lines of questions is whether the question has a life of its own: something to do "now", materials, an outcome. If it can be answered in passing, it is a line.

## How works relate to each other

Three things order works, and they differ in how hard they are.

- `parent` puts a work under another one. The parent may be a plain group with no skill, such as a feature, so that its discussions and its implementation lie in one subtree. A parent cannot be closed while a work below it is alive.
- `after` is a dependency: the work cannot begin before those works are closed. FlowKit refuses it with `blocked`.
- The order among works with the same parent is the queue you intend, changed with [`move`](../reference/commands/state.md#move). `urgent=true` does not move a work: it comes first among the active works of the project, and news of it is urgent. Neither stops anybody from starting another.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit set robotics works.обмен title="Обмен сообщениями"
flowkit set robotics works.выбор title="Выбрать транспорт" parent=обмен
flowkit set robotics works.прототип title="Собрать прототип" parent=обмен after=[выбор]
```

<!-- run: fails -->
```sh
flowkit set robotics works.прототип status=active
```

<!-- output -->
```
error:
  code: blocked
  message: прототип has to wait for выбор.
...
```

## What follows

- A work starts as `open`. It becomes `active` when a session takes it up, can be `paused`, and ends as `done`, which needs an `outcome`, or `cancelled`.
- A closed work leaves the live state for `archive/works.yaml` with the editions of the notes it used, so what it rested on stays readable. A closed child leaves one line with its outcome in its parent. It can be reopened.
- A session that takes a work up hears of changes to it and to its materials; see [binding](binding.md).
- A cancelled prerequisite no longer blocks. FlowKit names it when the dependent work begins, because its result will never come.

The rules in full are in [works](../contracts/works.md), the fields in [works.yaml](../contracts/works-yaml.md), and the way from start to end, step by step, in [carry a work](../scenarios/carry-work.md).
