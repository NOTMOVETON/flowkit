# How do I make a session hear of news in one instance?

Tell the agent to work with the instance; it runs `flowkit follow <instance>`. From then on that session hears when somebody else creates, changes or closes a work there, edits a file with a change rule, or puts a new file into a folder with one. `unfollow` ends it. Opening an instance, reading and searching never make a session hear anything.

The participants are you and two sessions of agents: yours, and another one that works in the same project at the same time. The starting state: `robotics.reading` has a folder `входящие` with a change rule, where new texts are dropped. Your session already carries the work `расчёт` of `robotics.arm` and has written the note `бюджет-задержки` there, which has a rule.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
mkdir -p robotics/arm/решения robotics/reading/входящие
flowkit describe robotics.reading входящие --about "Присланные тексты" --on-change '{hint: "Добавь в очередь чтения."}'
printf '# Бюджет задержки\n\n4 мс.\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.arm "решения/Бюджет задержки.md"
flowkit describe robotics.arm бюджет-задержки --on-change notify
echo "Запас?" >> "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.arm "решения/Бюджет задержки.md"
flowkit set robotics.arm works.расчёт title="Расчёт задержки" status=active
-->

## Follow

<!-- run -->
```sh
flowkit follow robotics.reading
```

<!-- output -->
```
bound:
- instance: robotics.arm
  why: work
  work: works.расчёт
- instance: robotics.arm
  why: wrote
  note: бюджет-задержки
  path: решения/Бюджет задержки.md
- instance: robotics.reading
  why: follow
```

The answer lists everything that binds the session, with the reason: a followed instance, a [work it carries](../concepts/binding.md), a note with a rule that it wrote. Only the first needed this command. What was already there when you followed is not news.

## The news arrives

Another session, here with the key `other`, adds a text to the reading queue and makes a work for it, and you drop a file into `входящие`. Where nothing wakes your session, it waits:

<!-- run -->
```sh
flowkit set robotics.reading queue.qos title="Статья про QoS" status=waiting --session other
flowkit set robotics.reading works.qos title="Разобрать QoS" --session other
printf '# Прислали\n\nЗаметка про Zenoh.\n' > robotics/reading/входящие/zenoh.md
flowkit wait robotics.reading --timeout 30
```

<!-- output -->
```
...
Work `works.qos` of `robotics.reading` (Разобрать QoS) is new.
- status: open

входящие/zenoh.md is new in `robotics.reading` and not registered. Read the file; `register robotics.reading входящие/zenoh.md` makes it a note.

Добавь в очередь чтения.

If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.
```

The session hears of the work and of the new file, with the hint of its folder. It does not hear of the queue record: followers hear of works and of files under a rule, not of other parts of the state. The last paragraph tells the agent not to drop what it is doing. With `urgent: true` in a rule, or `urgent=true` on a work, that paragraph says to handle the change now:

<!-- run -->
```sh
flowkit set robotics.reading works.qos urgent=true --session other
flowkit wait robotics.reading --timeout 30
```

<!-- output -->
```
...
Work `works.qos` of `robotics.reading` (Разобрать QoS) changed.
- urgent: true

This is urgent, handle it now: `works.qos` of `robotics.reading`.
```

The goal is reached: your session learns of what others do in the reading list without opening it again. In Claude Code with the plugin it need not wait: a change of a followed file or work wakes the idle session with the same text. Whether a new file in a folder wakes it at once has not been checked live; if not, it is told with the next event. Elsewhere it calls `flowkit wait <instance>` for the next event there, or `flowkit wait` for any it is bound to. How each environment delivers is [in its table](../contracts/environments.md).

## What is not news

A session never hears of its own changes. News is what somebody else did: another session, a program, or you in an editor. Here your session writes the work it follows, and the wait runs out:

<!-- run -->
```sh
flowkit set robotics.reading works.qos now="Начинаю"
flowkit wait robotics.reading --timeout 1
```

<!-- output -->
```
...
Nothing happened within 1 seconds that this session is bound to.
```

A third session that is bound to nothing hears of none of this. Nothing is lost for it: the entry of the instance shows changed and new files, notices and works to whoever opens it. Two sessions bound to the same thing both hear of it, each once. Reports waiting for a bound session are kept for a day ([events](../contracts/events.md)).

## When another session takes over your work

A session that sets `status=active` on a work takes it over from all other sessions, even if the work was active already:

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт status=active --session other
flowkit follow
```

<!-- output -->
```
...
bound:
- instance: robotics.arm
  why: wrote
  note: бюджет-задержки
  path: решения/Бюджет задержки.md
- instance: robotics.reading
  why: follow
```

The line about the work is gone, and your session no longer hears of it. Carrying also ends when the work closes or stops being active. To hear of the instance again, follow it, or make the work active again yourself.

## Stop hearing

`unfollow` ends everything that binds your session to one instance, the followed instance as well as works you carry and notes you wrote there:

<!-- run -->
```sh
flowkit unfollow robotics.reading
flowkit unfollow robotics.arm
```

<!-- output -->
```
changed: true
bound:
- instance: robotics.arm
  why: wrote
  note: бюджет-задержки
  path: решения/Бюджет задержки.md
changed: true
bound: []
```

With nothing left, waiting for news could never end, so it is refused:

<!-- run: fails -->
```sh
flowkit wait
```

<!-- output -->
```
error:
  code: nothing_followed
  message: This session is bound to nothing, so no event would end the wait. `follow <instance>` binds it, or name the notes to wait for.
...
```

To wait for one file without following anything, name it: `flowkit wait <instance> <note>` ([answering in a file](answer-in-file.md)). A session that was not used for 30 days is forgotten together with what bound it. The exact rules of binding are [in the contract](../contracts/bindings.md).
