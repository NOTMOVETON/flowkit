# How do I carry a work from its start to its end?

Create it with `set` and a title, put smaller works under it with `parent`, make one wait for another with `after`, set `status=active` when you begin, keep `now` and `open` current while you go, and close it with `status=done` and an outcome. A closed work moves to the archive at once and leaves one line in its parent. `reopen` brings it back.

The participants are you, who say what has to be done, and your agent, which keeps the record. It creates works and closes finished ones by itself and asks you before it cancels one. The starting state: the instance `robotics.arm` with a registered note `бюджет-задержки` and no works. A [work](../concepts/work.md) is the record of something started that has to be finished.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
mkdir -p robotics/arm/решения
printf '# Бюджет задержки\n\nНа обмен 4 мс.\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.arm решения
-->

## Create the works

<!-- run -->
```sh
flowkit set robotics.arm works.контур title="Контур управления за 10 мс"
flowkit set robotics.arm works.часы title="Проверить часы" parent=контур
flowkit set robotics.arm works.расчёт title="Расчёт задержки" parent=контур after=[часы] materials+=бюджет-задержки
```

<!-- output -->
```
...
target: works.расчёт
status: created
fields:
  title: Расчёт задержки
  parent: контур
  after:
  - часы
  status: open
  materials:
  - бюджет-задержки
  updated: '<date>'
```

A new work needs only `title`, one line. Its name, here `расчёт`, may contain letters, digits, `_` and `-` and is how every later command names it. `parent` puts it under a bigger work, `after` names works that must be closed first, `materials` names the notes it rests on. `status` starts as `open`, and FlowKit fills `updated`.

## Order

The order of works in the list is the queue. `move` changes it among works with the same parent. `urgent=true` marks a work that should be taken first: entries show the mark, the project entry lists urgent active works first, and news about a change of the work tells its [followers](follow-instance.md) to handle it now. It does not reorder the list of the instance.

<!-- run -->
```sh
flowkit move robotics.arm works.расчёт before часы
flowkit set robotics.arm works.расчёт urgent=true
flowkit open robotics.arm
```

<!-- output -->
```
...
## Works

In the order of the queue; `state robotics.arm works.<name>` shows one completely.

- `контур` [open] — Контур управления за 10 мс
  - `расчёт` [open, urgent] — Расчёт задержки — after часы
  - `часы` [open] — Проверить часы
...
```

`after` is stronger than the queue. A work that waits cannot be made active:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.расчёт status=active
```

<!-- output -->
```
error:
  code: blocked
  message: расчёт has to wait for часы.
  details:
    work: расчёт
    by:
    - work: часы
      status: open
```

## Close the first, take up the second

To mark a work done you say what came out of it; without that the command is refused with `outcome_required`. A work with living works below it is refused with `open_children`. Then the waiting work can start.

<!-- run -->
```sh
flowkit set robotics.arm works.часы status=done outcome="Часы монотонны"
flowkit set robotics.arm works.расчёт status=active now="Сравниваю две оценки" open+="Учитывать ли джиттер?"
flowkit state robotics.arm
```

<!-- output -->
```
...
state:
  works:
    контур:
      title: Контур управления за 10 мс
      status: open
      done:
        часы: Часы монотонны
      updated: '<date>'
    расчёт:
      title: Расчёт задержки
      parent: контур
      after:
      - часы
      status: active
      urgent: true
      open:
      - Учитывать ли джиттер?
      now: Сравниваю две оценки
      materials:
      - бюджет-задержки
      updated: '<date>'
```

The closed `часы` is no longer in the live list; `контур` keeps its outcome under `done`. The session that made `расчёт` active now [carries](../concepts/binding.md) it and hears when others change it.

With a skill the same happens in one step: `flowkit open <instance>.<skill> --work <name>` shows the record, makes an `open` work active and records which skill it is done with. A paused work is continued with `status=active`.

While you work, `now` says what is going on, `open` holds small questions that are still unanswered, added with `open+=` and removed with `open-=` and the same text. A big question deserves a work of its own. A work may be set aside with `status=paused`.

## Finish

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт open-="Учитывать ли джиттер?"
flowkit set robotics.arm works.расчёт status=done outcome="Укладываемся: 4 мс"
```

<!-- output -->
```
...
status: closed
fields:
  title: Расчёт задержки
  parent: контур
  after:
  - часы
  status: done
  urgent: true
  now: Сравниваю две оценки
  materials:
  - бюджет-задержки@1
  outcome: 'Укладываемся: 4 мс'
  updated: '<date>'
  closed: '<date>'
file: /home/you/wiki/robotics/arm/archive/works.yaml
```

The goal is reached: the record is in `archive/works.yaml` of the instance with its outcome and date, and its materials are pinned to the editions they had at closing, here `бюджет-задержки@1`. FlowKit keeps those texts even when the note changes later. The parent `контур` now has both lines under `done` and can be closed itself. A closed work is still found by name with `flowkit state robotics.arm works.расчёт`, and by `search` with `--archive`.

## If it has to be taken up again

The same start, one step later: the clock check turns out to be wrong. `reopen` moves the work back as `open`, removes its line from the parent and lets its materials follow the current editions again.

<!-- run -->
```sh
flowkit reopen robotics.arm works.часы
```

<!-- output -->
```
instance: robotics.arm
target: works.часы
status: reopened
fields:
  title: Проверить часы
  parent: контур
  status: open
  outcome: Часы монотонны
  updated: '<date>'
```

The old outcome stays in the record until you replace it. The closed works that waited for this one stay closed.

Writing to a closed work without reopening it is refused, so that a finished work is not revived by accident, and its name is not reused:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.расчёт now="Пересчитываю"
```

<!-- output -->
```
error:
  code: work_closed
  message: 'The work расчёт is closed: done on <date>. Reopen it, or use another name for new work.'
...
```

A work that will not be done is closed with `status=cancelled`, which the agent does only with your agreement. It blocks nobody: a work that had it in `after` can start, and the answer says so, with the reason.

<!-- run -->
```sh
flowkit set robotics.arm works.часы status=cancelled outcome="Часы уже проверены поставщиком"
flowkit set robotics.arm works.замер title="Замер на стенде" after=[часы]
flowkit set robotics.arm works.замер status=active
```

<!-- output -->
```
...
status: changed
fields:
  status: active
cancelled_prerequisites:
- work: часы
  outcome: Часы уже проверены поставщиком
```

Works that would wait for each other are refused with `work_cycle`; a work also waits for its children before it can close. All rules of names, order, waiting, closing and the archive are [in the contract of works](../contracts/works.md), and what `set` does with values [in the contract of set](../contracts/set-state.md). When several sessions write the same work, see [working in parallel](work-in-parallel.md). Works are one kind of [state](../concepts/state.md); an extension may keep other kinds next to them, such as the reading queue of `reading-list`, which is changed with the same `set`.
