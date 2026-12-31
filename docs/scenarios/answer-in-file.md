# How do I answer an agent inside a file?

The agent writes its questions into a note and gives the note a [change rule](../concepts/change-rule.md). You write your answer under them in any editor and save. A file with a rule is one you are expected to edit: the agent gets your difference, registered as a new edition, without asking whether to accept it. An open session in Claude Code is woken by the save; anywhere else the agent waits with `flowkit wait`.

The participants are the owner and the agent. The goal: you answer at your own pace, in the file, and the agent goes on from your answer. The starting state: the instance `robotics.arm` with a described folder `решения` and no questions yet.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
mkdir -p robotics/arm/решения
flowkit describe robotics.arm решения --about "Принятые решения и их причины"
-->

## The agent asks

The agent writes the note, registers it and sets the rule. The `hint` tells whoever gets your answer what to do with it.

<!-- run -->
```sh
printf '# Бюджет задержки\n\n## Какой запас оставить на обмен?\n\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.arm "решения/Бюджет задержки.md"
flowkit describe robotics.arm бюджет-задержки --on-change '{hint: "Ответ владельца: впиши решение и проверь расчёты, которые на него опираются."}'
flowkit follow
```

<!-- output -->
```
...
on_change:
  hint: 'Ответ владельца: впиши решение и проверь расчёты, которые на него опираются.'
bound:
- instance: robotics.arm
  why: wrote
  note: бюджет-задержки
  path: решения/Бюджет задержки.md
```

`follow` without an instance lists what the session is [bound](../concepts/binding.md) to. It hears of this note because it wrote it and the note has a rule; no `follow robotics.arm` is needed.

A rule can also be set on a folder, so that every question note in it has it. `notify` only reports the change, `{hint: <text>}` adds advice to it, `{operation: <name>}` runs an operation of the extension; `urgent: true` tells the agent to handle the change at once. With a hint, the difference itself comes only with `wait`, with the wake-up and with `flowkit changed <file>`; `check`, `register`, `accept` and `open` give the text of the hint alone. Which rule wins when several apply is [in the contract](../contracts/change-rules.md).

## You answer

In Claude Code with the plugin, and while the session is open, you only save the file: the agent is woken and gets the difference with the hint. Where nothing wakes it, in Codex and on the command line, the agent waits for the file. Here the saving is imitated by a command that writes two seconds later.

<!-- run -->
```sh
(sleep 2; echo "Запас 3 мс." >> "robotics/arm/решения/Бюджет задержки.md") > /dev/null 2>&1 &
flowkit wait robotics.arm бюджет-задержки --timeout 60
```

<!-- output -->
```
`robotics.arm:бюджет-задержки` (решения/Бюджет задержки.md) changed. It is registered as edition 2.

```diff
--- registered/решения/Бюджет задержки.md
+++ current/решения/Бюджет задержки.md
@@ -2,3 +2,4 @@

 ## Какой запас оставить на обмен?

+Запас 3 мс.
```

After the difference comes the hint of the rule:

<!-- output -->
```
Ответ владельца: впиши решение и проверь расчёты, которые на него опираются.
```

The goal is reached: the agent has your words, the map holds them as edition 2, and nobody was asked to accept anything.

## The next question

The agent writes on, registers and waits again. Its own registration is not news to it:

<!-- run -->
```sh
printf '\n## Проверить на стенде до релиза?\n\n' >> "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.arm "решения/Бюджет задержки.md"
flowkit wait robotics.arm бюджет-задержки --timeout 2
```

<!-- output -->
```
...
None of these files changed within 2 seconds.
```

The registration itself answers with the rule under `effects`, so the agent that edits a note sees the hint too. `wait` lasts 600 seconds unless `--timeout` says otherwise, at most 3600, and through a plugin [less for one call](../contracts/environments.md). An answer that says the time ran out is not a failure, the agent calls it again. It also returns at once when a change was registered by somebody else between two calls, so nothing is lost between them ([what `wait` returns](../contracts/waiting.md)).

## If no session is open when you answer

The same start, but you answer in the evening, after the conversation was closed. FlowKit has no process in the background, so nothing happens then. Your text is in the file. The next session that enters the instance sees it:

<!-- run -->
```sh
echo "Да, на стенде." >> "robotics/arm/решения/Бюджет задержки.md"
flowkit open robotics.arm --session tomorrow
```

<!-- output -->
```
...
- `robotics.arm` — 1 changed

## Changes with a rule

`robotics.arm:бюджет-задержки` (решения/Бюджет задержки.md) changed, not registered.

Ответ владельца: впиши решение и проверь расчёты, которые на него опираются.
...
```

It is not marked as changed outside the session, because the note has a rule. Opening does not register the text. `flowkit check robotics.arm` lists the file with its hint and `flowkit register` takes the text in; `wait` on the note registers it and shows the difference at once:

<!-- run -->
```sh
flowkit wait robotics.arm бюджет-задержки --session tomorrow --timeout 60
```

<!-- output -->
```
`robotics.arm:бюджет-задержки` (решения/Бюджет задержки.md) changed. It is registered as edition 4.

```diff
...
+Да, на стенде.
```

## A note without a rule

The line between a file you answer in and an ordinary note is the rule alone. Without one, `wait` still returns when you save, but the edit is not registered:

<!-- run -->
```sh
printf '# Черновик\n\nПункт.\n' > robotics/arm/решения/Черновик.md
flowkit register robotics.arm решения/Черновик.md
echo "Мой пункт." >> robotics/arm/решения/Черновик.md
flowkit wait robotics.arm черновик --session other --timeout 5
```

<!-- output -->
```
...
`robotics.arm:черновик` (решения/Черновик.md) changed. The edit is not registered. If it is yours, `register robotics.arm решения/Черновик.md`; otherwise ask the owner whether to `accept` or `revert` it.
...
```

Such an edit is yours to [decide about](decide-on-outside-edit.md). The agent removes a rule it no longer needs with `flowkit describe robotics.arm <note> --on-change null`; from then on an edit of the file is an ordinary outside edit again, and the note no longer wakes the session that wrote it.
