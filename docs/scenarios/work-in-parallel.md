# What happens when several sessions work in one project?

Nothing is locked and nothing is queued: any number of agents, in different environments too, work at the same time. State is changed field by field, so writes to different works and different fields never collide. When a session is about to replace a value that it has not seen, the command is refused with `field_changed` and shows the current value, and the session decides again. A work that another session touched recently is marked "also open in another session".

The participants are you and two or three agents, here with the session keys `первая`, `вторая` and `третья`. The goal: both write one work and no text of either is lost by accident. The starting state: the instance `robotics.arm` without works.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
-->

## Each session has a key

FlowKit tells sessions apart by their keys, and remembers for each what it was told and what it has seen. The plugins pass the key themselves. On the command line an agent passes `--session <key>`, the same for its whole conversation; two agents under one key are one session, and the protection below does not work between them ([which key is used by default](../contracts/session-keys.md)).

## Two agents, one work

The first starts a work, the second opens the instance:

<!-- run -->
```sh
flowkit set robotics.arm works.часы title="Проверить часы" --session первая
flowkit set robotics.arm works.расчёт title="Расчёт задержки" status=active now="Считаю средний случай" --session первая
flowkit open robotics.arm --session вторая | sed -n '/^## Works/,$p'
```

<!-- output -->
```
...
- `часы` [open] — Проверить часы — also open in another session
- `расчёт` [active] — Расчёт задержки — now: Считаю средний случай — also open in another session
```

The mark says that somebody wrote the work, or opened a skill with it, within the last 12 hours. It is a reason to ask you or to take another work, not a lock. The second agent adds what the work did not have yet. Nothing collides, and `+=` adds to a list without replacing what others added:

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт question="Укладываемся ли в 10 мс?" after+=часы --session вторая
```

<!-- output -->
```
...
status: changed
fields:
  question: Укладываемся ли в 10 мс?
  after:
  - часы
open_in_another_session:
- works.расчёт
```

## A field that both write

The first agent moves on. The second, which last saw the old text of `now`, writes its own:

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт now="Средний случай посчитан" --session первая
```

<!-- run: fails -->
```sh
flowkit set robotics.arm works.расчёт now="Считаю худший случай" title="Расчёт худшей задержки" --session вторая
```

<!-- output -->
```
error:
  code: field_changed
  message: now changed since this session last saw it. Look at the current value and repeat the command to replace it.
  details:
    field: now
    current: Средний случай посчитан
...
```

Nothing of the command is written, the new title neither: a `set` is all or nothing. The answer itself showed the current value, so now the agent decides. Repeating the command replaces the value; writing a text that keeps both is usually better:

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт now="Средний случай посчитан первой сессией, считаю худший" --session вторая
```

<!-- output -->
```
...
  now: Средний случай посчитан первой сессией, считаю худший
...
```

The goal is reached: `flowkit state robotics.arm works.расчёт` holds the text of both. The protection covers a session that never looked, too:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.расчёт now="Пишу отчёт" --session третья
```

<!-- output -->
```
error:
  code: field_changed
...
```

What counts as seen is what FlowKit gave the session: an answer of `state` or `set`, the record shown when it opened a skill with the work, or the title, `now` and status in the lists of works that its entries show. It protects `set` with `=` on a field that already has a value. `+=` and `-=` are applied to whatever the list holds now.

## When the other session closes the work

The second agent finishes. The first still holds the work in mind and writes it:

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт status=done outcome="4 мс" --session вторая
```

<!-- run: fails -->
```sh
flowkit set robotics.arm works.расчёт now="Перепроверяю" --session первая
```

<!-- output -->
```
error:
  code: work_closed
  message: 'The work расчёт is closed: done on <date>. Reopen it, or use another name for new work.'
...
```

The first agent learns the outcome from the error and nothing is revived by accident ([carrying a work](carry-work.md)).

## What FlowKit does not do here

- It does not tell a session what others did unless the session is bound to it: it carries the work, or it [follows the instance](follow-instance.md). Without that, the difference shows at its next `state`, `set` or entry.
- It does not lock or merge note files. Two agents that edit one file at once write over each other as with any editor; give them different notes.
- It does not divide the work between agents. That is what [an assignment](hand-work-to-subagent.md) or your own instruction does.

Sessions in different git branches or worktrees do not see each other at all until the [branches are merged](merge-branches.md).
