# What rules does a work follow from open to closed?

A work has one of five values of `status`: `open`, `active` and `paused` while it lives, `done` and `cancelled` when it is closed. FlowKit lets it start only when every work named under `after` is closed, lets it become `done` only with an `outcome` and with no living work below it, and moves it to the archive in the same step. A closed work changes no more; `reopen` brings it back.

What a work is and when something deserves one is in [What is a work?](../concepts/work.md), the way through a whole work in [How do I carry a work from its start to its end?](../scenarios/carry-work.md), and every field of the file in [What stands in works.yaml](works-yaml.md). Works are changed with [`flowkit set`](set-state.md), so the rules about values, `field_changed` and "all or nothing" hold here too.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Роборука"
flowkit connect reading-list robotics/reading
printf '# Задержки\n\nШина CAN отвечает за 2 мс.\n' > robotics/arm/latency.md
flowkit register robotics.arm latency.md --about "Задержки шин руки"
-->

## The states

| From | To | Condition | What FlowKit does |
|---|---|---|---|
| nothing | any | A `title`, and what the rows for `open` ask for the status it gets; without `status` it is `open` | Adds it at the end of the queue, or closes it at once |
| `open`, `paused` | `active` | Every work in `after` is closed | The session [carries the work](bindings.md) |
| `open` | `done` | The same, and an `outcome` and no living work below | Closes it |
| `active`, `paused` | `done` | An `outcome` and no living work below | Closes it |
| `open`, `active`, `paused` | `cancelled` | No living work below | Closes it |
| `open`, `active`, `paused` | `paused` or `open` | None | Nothing else |
| `done`, `cancelled` | `open` | By `reopen` only | Takes it out of the archive |

Status and other fields may change in one command. The rules look at the work as it is after the command, so `status=done outcome="…" after-=wiring` is one step.

FlowKit never changes a status by itself, with one exception: opening a skill for an `open` work makes it `active` (below). It does not start the next work when one is finished, and closing the last child does not close the parent.

## The name

A name is unique in the instance among living **and** closed works, and it does not change. Letters of any alphabet, digits, `_` and `-` are allowed. The name of a closed work gives `work_closed` with its `status` and `outcome`:

- the same thing goes on: `reopen` it;
- it is a new thing: take another name.

A new work needs a title of one line. A misspelt name in `set` therefore does not create a work by accident, unless the command also has a title:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.arn now="Меняю подшипник"
```

<!-- output -->
```
error:
  code: invalid_fields
  message: There is no work 'arn' yet. A new one needs a title.
  details:
    field: arn
    missing:
    - title
    known: []
```

## Parent and order

`parent=<name>` puts a work below another one, `after=[<name>, …]` makes it wait.

<!-- run -->
```sh
flowkit set robotics.arm works.arm title="Собрать руку"
flowkit set robotics.arm works.wiring title="Развести провода" parent=arm
flowkit set robotics.arm works.motors title="Выбрать моторы" parent=arm
flowkit set robotics.arm works.firmware title="Прошить контроллер" parent=arm after='[wiring, motors]'
```

<!-- output -->
```
...
target: works.firmware
status: created
fields:
  title: Прошить контроллер
  parent: arm
  after:
  - wiring
  - motors
  status: open
  updated: '2026-12-31'
```

| | `parent` | `after` |
|---|---|---|
| Names | One living work of the same instance | Any works of the same instance, living or closed |
| Effect | The parent cannot close before the child | This work cannot start before the others are closed |
| Does not mean | That the parent has to be active, or that the child inherits anything | That FlowKit starts this work when the others are closed |
| Wrong name | `unknown_work`, or `work_closed` for a closed parent | `unknown_work` |

The names are checked when they are set, by `set` or by an [operation](operation-call.md). An [edit of the file by hand](works-yaml.md) is not checked against other works; [`flowkit problems`](problems.md) lists a name that leads nowhere under `unknown_works`.

Works of different instances cannot wait for each other. Nor can a work wait for something that is not a work.

**No circles.** A work waits for those in `after`, and to close it waits for its children. A change that would make a work wait for itself in any mix of these is refused. So a child cannot wait for its own parent:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.wiring after+=arm
```

<!-- output -->
```
error:
  code: work_cycle
  message: 'These works would wait for each other: wiring → arm → wiring.'
  details:
    works:
    - wiring
    - arm
    - wiring
```

`reopen` is refused in the same way. A closed work waits for nobody and keeps its relations, so in the meantime another work may have got one that leads back to it. The message then names a command that takes a relation out of a living work; after it `reopen` goes through.

A circle can still come from an edit by hand, or from git: two branches may each add one half of it, and the [merge](merging.md) looks at every field alone. `flowkit problems` lists it under `work_circles`. Works in an `after` circle are `blocked`; works that are each other's parent cannot close. Take one relation out with `after-=<name>` or `parent=`.

## Starting

`status=active` is refused while a work in `after` is not closed:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.firmware status=active
```

<!-- output -->
```
error:
  code: blocked
  message: firmware has to wait for wiring, motors.
  details:
    work: firmware
    by:
    - work: wiring
      status: open
    - work: motors
      status: open
```

`by` names every work that is in the way. The status `unknown` there means that no work has this name; take it out with `after-=<name>`.

The check happens at the moment of the start, and only then:

- `open` → `done` counts as a start as well, so a work cannot be finished past its prerequisites;
- `paused` → `active` is checked anew, `active` → `done` is not;
- a prerequisite that is added to an `active` work, or reopened after the start, does not stop it. Pause the work yourself if that is what you mean.

**A cancelled prerequisite does not block**, because its result will never come. Whoever starts the work is told, once, and has to judge whether the work still makes sense:

<!-- run -->
```sh
flowkit set robotics.arm works.wiring status=done outcome="Провода разведены, экран на шине CAN" materials+=latency
flowkit set robotics.arm works.motors status=cancelled outcome="Взяли готовый привод"
flowkit set robotics.arm works.firmware status=active
```

<!-- output -->
```
...
target: works.firmware
status: changed
fields:
  status: active
cancelled_prerequisites:
- work: motors
  outcome: Взяли готовый привод
```

FlowKit limits neither the number of active works nor who may set the status. A second session that sets `status=active` on an active work gets `unchanged`, but from then on that session [carries the work](bindings.md) and the first does not.

### Starting by opening a skill

`flowkit open <instance>.<skill> --work <name>` shows the record of the work and notes the skill in the field `skill`. An `open` work becomes `active`, under the conditions above; with `blocked` the skill is not opened, and nothing changes. A `paused` work stays `paused`: continue it with `status=active`. If a prerequisite was cancelled, the text says so below the record: "It came after works that were cancelled: … Check that it still makes sense."

<!-- run -->
```sh
flowkit set robotics.reading works.kalman title="Прочитать про фильтр Калмана"
flowkit open robotics.reading.read --work kalman --inputs '{source: "https://example.org/kalman"}' > /dev/null
flowkit state robotics.reading works.kalman
```

<!-- output -->
```
...
target: works.kalman
status: created
fields:
  title: Прочитать про фильтр Калмана
  status: open
  updated: '2026-12-31'
instance: robotics.reading
state:
  works.kalman:
    title: Прочитать про фильтр Калмана
    status: active
    skill: read
    updated: '2026-12-31'
```

`skill` holds only the last skill, by its name without the address. It is a note for the next session, not a rule: `set` may change it, and any skill may be opened for the work.

The work has to live in the instance of the skill. A name that does not exist there gives `unknown_work`, and none is created.

## Closing

`status=done` needs an `outcome`, in the same command or from before:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.firmware status=done
```

<!-- output -->
```
error:
  code: outcome_required
  message: Say in outcome what came out of firmware to mark it done.
  details:
    work: firmware
```

`cancelled` does not need one, but a reason helps whoever starts a work that waited for it.

A work with living works below it stays open, also for `cancelled`; FlowKit does not close the children along with it:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.arm status=cancelled
```

<!-- output -->
```
error:
  code: open_children
  message: 'Close these works below arm first: firmware.'
  details:
    work: arm
    children:
    - firmware
```

When the conditions hold, one step does all of this:

1. The work moves from `works.yaml` to the file of the same name in the archive folder of the instance, with the date in `closed`. The answer has `status: closed`, all `fields` and the `file`.
2. Its `materials` are pinned to the editions of this moment, `latency` becomes `latency@1`, and FlowKit keeps those texts even when the notes change ([When is the text of an old edition kept?](editions.md)).
3. A living parent gets a line under `done`: the outcome in one line, for a cancelled work `cancelled: <outcome>`, or `cancelled` alone when it has none. When the parent closes later, these lines go into the archive with it.
4. The sessions that had the work open no longer count as busy with it.

<!-- run -->
```sh
flowkit state robotics.arm works.arm
flowkit state robotics.arm works.wiring
```

<!-- output -->
```
instance: robotics.arm
state:
  works.arm:
    title: Собрать руку
    status: open
    done:
      wiring: Провода разведены, экран на шине CAN
      motors: 'cancelled: Взяли готовый привод'
    updated: '2026-12-31'
instance: robotics.arm
state:
  works.wiring:
    title: Развести провода
    parent: arm
    status: done
    materials:
    - latency@1
    outcome: Провода разведены, экран на шине CAN
    updated: '2026-12-31'
    closed: '2026-12-31'
```

The archive is written before the work leaves `works.yaml`. If the computer stops between the two, the work stands in both files, and never in none. It counts as living then: close it once more with the same command, which replaces the record in the archive.

Materials that cannot be found prevent the closing. The error has the code of the lookup, such as `unknown_note`, with `work` and `material`, and nothing was moved. If the note is gone for good, close without it: `materials-=<reference> status=done outcome="…"`. The same way out serves for a note whose file is larger than 16 MiB: FlowKit keeps no text of such a file, so there is nothing to pin, and the work cannot be closed with it (`edition_unavailable`).

## Materials

`materials` lists the notes a work relies on, `<id>` for the own instance, `<address>:<id>` for another one. The note must exist when it is added (`unknown_note`). The current edition is meant, so a reference with an edition gives `invalid_value`; the editions are recorded at the end.

While a work lists a note, the note is protected: it cannot get another id (`id_in_use`), and `forget` refuses it (`note_in_use`) unless forced. The same holds for closed works, since they name the note too. A material that was lost all the same is listed by [`problems`](problems.md).

A session that carries the work [hears of changes](bindings.md) in its materials.

## Bringing a work back

<!-- run -->
```sh
flowkit reopen robotics.arm works.wiring
```

<!-- output -->
```
instance: robotics.arm
target: works.wiring
status: reopened
fields:
  title: Развести провода
  parent: arm
  status: open
  materials:
  - latency
  outcome: Провода разведены, экран на шине CAN
  updated: '2026-12-31'
deleted_editions:
- latency@1
```

The work is `open` again and stands at the **end** of the queue. It keeps its `outcome`, which the next closing may replace. `closed` is gone, `materials` follow the current editions, and the line under `done` of the parent is removed. `deleted_editions` lists the kept texts that nobody else needed; the field is absent when there are none. Nor can a living work have a field that the extension no longer declares, as a closed one can: such fields are taken out, and `dropped_fields` gives them with their values, so that you can write down what still matters.

Works that started in the meantime because this one was closed go on. A parent that is closed itself stays closed; reopen it too if it should wait. `reopen` of a living work gives `invalid_request`, of an unknown one `unknown_work` with the closed works under `known`.

## The queue

The order of works in the file is the order of the queue. It is a wish and blocks nobody. `urgent=true` marks a work and does not move it; the entry of the project lists urgent active works first. `move` changes the place among works with the same parent:

<!-- run -->
```sh
flowkit move robotics.arm works.wiring before firmware
```

<!-- output -->
```
instance: robotics.arm
target: works.wiring
order:
- wiring
- firmware
```

`order` holds the siblings in their new order. Two works with different parents, or a work and itself, give `invalid_request`; a closed one gives `work_closed`.

## Who else has this work open

Nothing is locked. FlowKit remembers for 12 hours which sessions touched a living work with `set`, `reopen`, `move` or `open --work`, and tells the others: `open_in_another_session` in the answers of `set` and `state`, "also open in another session" in the overviews.

<!-- run -->
```sh
flowkit --session second state robotics.arm works.wiring
```

<!-- output -->
```
...
open_in_another_session:
- works.wiring
```

It is a hint to agree with the other session, or to take another work. It does not say that the other session is still running, and its absence does not say that nobody works on it: reading a work with `state` leaves no trace.

## What is listed where

The overview of an instance lists the first 20 living works, children under their parent, and counts the rest. The overview of the project lists only `active` works, at most 20 of all instances. `flowkit state <instance>` gives all of them, in [pages](set-state.md). Closed works are not listed anywhere; `state` finds one by its name, and [search](search.md) looks through them with `--archive`.

`updated` is the local date of the last command that changed the work. It is no time and does not tell who it was.

## Errors

After each of these nothing has changed.

| Code | Cause | What to do |
|---|---|---|
| `blocked` | A work in `after` is not closed; `by` names them | Do those first, or take them out of `after` |
| `outcome_required` | `done` without an outcome | Say what came out |
| `open_children` | Living works below; `children` names them | Close or move them first |
| `work_closed` | The name belongs to a closed work | `reopen`, or another name |
| `unknown_work` | No such work; `known` lists the living ones | Correct the name |
| `work_cycle` | A work would wait for itself; `works` shows the circle | Leave one of the relations out; for `reopen` the message has the command |
| `invalid_fields` | A new work without a title, or an unknown field | See `missing` and `known` |
| `system_input` | `done`, `updated` or `closed` was set | FlowKit fills them; to finish, set `status` |
| `invalid_value` | An unknown status, a title of several lines, a number where text belongs, a material with an edition | Follow the message |
| `unknown_note`, `edition_unavailable` and other codes of a lookup | A material does not lead to a note, or its text is not kept | Correct it, or remove it with `materials-=` |
