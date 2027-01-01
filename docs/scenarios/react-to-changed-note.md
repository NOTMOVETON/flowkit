# Как расширению отозваться на изменение заметки?

Дайте типу заметок правило `on_change`. `notify` показывает разницу, `{hint: <text>}` добавляет вашу подсказку, а `{operation: <name>}` запускает операцию расширения. Сообщение получают сессии, привязанные к заметке: например, та, что её написала, или та, что следит за экземпляром ([что слышит сессия](../contracts/bindings.md)). Начинайте с `hint`: он не запускает код и не требует разрешения. Что агент видит в каждый момент, описано [в контракте о правилах](../contracts/change-rules.md).

Здесь метод `decisions` хочет, чтобы при изменении решения агент проверил всё, что на него опирается. Обновление списка решений кодом разобрано в [«запустить операцию при изменении»](run-operation-on-change.md).

## Начальное состояние

У расширения есть навык `decide`. В манифест добавляется тип `decision` с правилом:

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
-->

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

assemblies:
  method: {file: instructions/decide.md}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: [method, core.write_note]

types:
  decision:
    description: One decision with its reasons and the options that were rejected
    when: A question was decided
    on_change: {hint: "Check the notes and works that rely on this decision."}
```

<!-- run -->
```sh
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
mkdir choices/decided
```

## Подсказка

Сессия пишет решение и регистрирует его. Уже регистрация отвечает подсказкой, а `flowkit follow` без имени показывает, что сессия привязана к заметке: она написала заметку с правилом.

<!-- run -->
```sh
printf '# DDS: Fast DDS\n' > choices/decided/dds.md
flowkit register choices decided/dds.md --type decision
flowkit follow
```

<!-- output -->
```
...
effects:
- instance: choices
  path: decided/dds.md
  id: dds
  event: new
  edition: 1
  action: hint
  hint: Check the notes and works that rely on this decision.
bound:
- instance: choices
  why: wrote
  note: dds
  path: decided/dds.md
```

Позже владелец правит заметку в редакторе. Среда агента сообщает FlowKit, что файл сохранён. Здесь это вручную делает `changed`:

<!-- run -->
```sh
printf '# DDS: Cyclone DDS\n' > choices/decided/dds.md
flowkit changed choices/decided/dds.md
```

<!-- output -->
```
`choices:dds` (decided/dds.md) changed. It is registered as edition 2.
...
-# DDS: Fast DDS
+# DDS: Cyclone DDS
...
Check the notes and works that rely on this decision.

If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.
```

Сессия получает разницу и вашу подсказку одним текстом. Правку зарегистрировали, не спрашивая владельца: файл с правилом на изменение — это файл, где правки ждут ([как замечают изменённый файл](../contracts/change-detection.md)). Узнаёт ли сессия об изменении без вопроса, зависит от среды ([среды](../contracts/environments.md)). `flowkit wait` ждёт следующего события.

## Где действует правило

`on_change` у типа действует по умолчанию для заметок этого типа. Владелец экземпляра может задать другое правило на папку или на одну заметку, и побеждает то, что ближе к файлу ([какое правило действует](../contracts/change-rules.md), [что такое правило на изменение](../concepts/change-rule.md)).

Правило срабатывает, когда изменение замечает какая-нибудь команда, кто бы её ни запустил. Процесса, который следил бы за файлами, у FlowKit нет. Сессия, не привязанная к заметке, о нём не услышит, но операция всё равно выполнится. Если метод держится на этих событиях, пусть навык или `entry` говорит, когда выполнить `flowkit follow <instance>`.
