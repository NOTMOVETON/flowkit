# Что агент получает, открыв проект или экземпляр?

`flowkit open` отдаёт вводный текст проекта: как работать с FlowKit, что это за проект, какие в нём экземпляры, какие работы идут и что требует внимания. `flowkit open <instance>` отдаёт [вводный текст экземпляра](instance-entry.md). Оба текста собраны из разделов, а разделы идут в постоянном порядке. Вводный текст называет вещи и команды, которые их покажут. Текстов заметок, инструкций навыков и закрытых работ в нём нет.

Нужны [разрешённый проект](project-approval.md) и правильный [ключ сессии](session-keys.md). Раздел, о котором попросили, выдаётся всегда, даже если сессия его уже получала. То, что только идёт перед ним, выдаётся сессии один раз: это, например, часть о проекте перед вводным текстом экземпляра. Правило описано в [контракте о повторной выдаче](delivery.md).

```mermaid
flowchart TB
  subgraph instance["open robotics: вводный текст экземпляра"]
    direction TB
    front["Core и проект, если сессия их не получала"] --> own["Описание и правила экземпляра, папки, навыки, работы"]
    own --> attention["Что требует внимания в этом экземпляре"]
  end
  subgraph project["open: вводный текст проекта"]
    direction TB
    core["Как работать с FlowKit"] --> about["Описание и инструкции проекта"]
    about --> lists["Экземпляры, активные работы, что требует внимания"]
  end
```

На схеме два разных ответа. Вводный текст экземпляра не включает общие списки проекта: их даёт только `flowkit open`.

## Пример

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core . --name wiki --description "Общие заметки"
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
printf 'instructions: Пиши заметки по-русски.\n' >> flowkit.yaml
printf 'rules: У каждого числа указывай единицу измерения.\n' >> robotics/instance.yaml
printf '# Датчик тока\n\nПоказания запаздывают на 5 мс.\n' > robotics/sensor.md
printf '# Расчёт тока\n\nСм. заметку о датчике.\n' > robotics/calc.md
flowkit register robotics sensor.md calc.md
flowkit link robotics calc based_on sensor
flowkit set robotics works.arm title="Собрать руку" status=active now="Выбираю редуктор"
flowkit set robotics works.arm-sensor title="Проверить датчик" parent=arm urgent=true
printf '# Датчик тока\n\nПоказания запаздывают на 7 мс.\n' > robotics/sensor.md
flowkit register robotics sensor.md
printf '# Датчик тока\n\nПоказания запаздывают на 9 мс.\n' > robotics/sensor.md
printf '# Редуктор\n' > robotics/gear.md
-->

В этом проекте три экземпляра, одна активная работа, одна заметка, изменённая руками, и один незарегистрированный файл.

<!-- run -->
```sh
flowkit open --session first
```

<!-- output -->
```
# Working with FlowKit
...
## What you decide
...
# Project

Root: `/home/you/wiki`

Личная вики

## Project instructions

Пиши заметки по-русски.

## Instances

- `wiki` — core@1.0.0 — Общие заметки
- `robotics` — core@1.0.0 — Робототехника
- `robotics.reading` — reading-list@1.0.0 — Keep a queue of things to read and turn each into a short summary

## Active works

- `robotics` · `arm` — Собрать руку — now: Выбираю редуктор — also open in another session

## Files that need attention

`check <instance>` names them. Register your own edits and new files; ask the owner about changes from outside and missing files.

- `robotics` — 1 changed outside this session, 1 new

## Notices

Notes changed that notes of these instances rely on; `notices <instance>` lists them.

- `robotics` — 1
```

Разделы стоят в таком порядке. Второй столбец — имя раздела в поле `delivered` результата. Раздел, которому нечего сказать, пропускается вместе с заголовком.

| Раздел | Имя в `delivered` | Что в нём |
|---|---|---|
| Working with FlowKit, What you decide, What you answer | `context:core:0`, `context:core:1` | `entry` встроенного Core. What you answer велит агенту [добавлять в обсуждении своё мнение рядом с заметками](../decisions/own-view-beside-notes.md). Команды там названы как в командной строке. Что они есть ещё и инструментами, говорит [обёртка](../architecture/wrappers.md), которая их даёт |
| Project | `context:description` | Абсолютный путь к корню и `description` из [`flowkit.yaml`](flowkit-yaml.md) |
| Project instructions | `context:instructions` | `instructions` из `flowkit.yaml` целиком |
| Instances | `context:instances` | По строке на экземпляр в порядке `flowkit.yaml`: адрес, расширение с версией, описание. `(working folder)` отмечает расширение, взятое [из своей папки](../concepts/working-mode.md). Дальше сломанные экземпляры: `disabled:` и причина. Если экземпляров нет, в разделе стоит `None yet.` |
| Active works | `state:active` | Работы со статусом `active` во всех экземплярах: адрес, имя, `urgent`, если стоит, название, `now`. Срочные идут первыми |
| Git needs a setup | `git:driver` | `.gitattributes` просит драйвер слияния FlowKit, а git на этой машине его не знает, как бывает после клонирования. Раздел называет [`setup-git`](git-merge-setup.md) |
| Files that need attention | `storage:files` | По каждому экземпляру число файлов, изменённых не в этой сессии, изменённых, пропавших и новых; только ненулевые |
| Changes with a rule | `storage:hooks` | По строке на каждый изменённый файл, чьё [правило на изменение](change-rules.md) что-то дало |
| Notices | `notices:counts` | По каждому экземпляру число [уведомлений](notice-lifetime.md), которые ждут: о заметках, на которые опираются его заметки |

`also open in another session` после работы значит, что за последние 12 часов её трогала другая сессия. Это подсказка, а не блокировка: подробнее в [очереди работ](work-queue.md). Открытой, но не активной работы во вводном тексте проекта нет: здесь в списке нет работы `arm-sensor`. Она видна во вводном тексте своего экземпляра.

## Что сокращается

Вводный текст остаётся небольшим, потому что обрезаются списки и разницы файлов, но не тексты правил и инструкций.

| Что | Предел | Что стоит вместо остального |
|---|---|---|
| Описание, название или `now` в списке | 200 символов, одной строкой | `…` в конце |
| Причина, по которой экземпляр отключён | 800 символов | `…` |
| Работы, в обоих вводных текстах | 20 | `N more`; все покажет `flowkit state <instance>` |
| Уведомления во вводном тексте экземпляра | 10 | `N more`; все покажет `flowkit notices <instance>` |
| Изменения с правилом | 10, а сверх них все результаты операций | `N more`; все покажет `flowkit check <instance>` |
| Разница одного файла | 80 строк | `N more lines are not shown.` |

Число экземпляров, папок, навыков и других расширений не ограничено, длина `instructions` и `rules` тоже. Обычный вводный текст проекта должен укладываться в 6 000 символов. Тесты проверяют это на маленьком проекте, но длинный текст никто не обрежет. Тот, у кого есть свой предел, берёт [`--budget` или `--limit-bytes`](answer-size.md).

## Результат

`open` возвращает текст и имена разделов.

| Поле | Значение |
|---|---|
| `text` | Вводный текст. Без `--json` командная строка печатает только его, инструмент MCP тоже отдаёт только его |
| `delivered` | Имена разделов текста по порядку |
| `omitted` | Имена разделов, не поместившихся в бюджет; без бюджета пусто |
| `token` | Метка ответа, по которой [подтверждают доставку](delivery-confirmation.md). Командная строка и MCP-сервер используют её сами и не показывают |

<!-- run -->
```sh
flowkit open robotics.reading --session first --json | grep -o '"delivered".*'
```

<!-- output -->
```
"delivered": ["robotics.reading:context:description", "robotics.reading:context:entry:0", "robotics.reading:context:folders", "robotics.reading:context:skills", "robotics.reading:programs:list", "robotics.reading:following:how"], "omitted": []}
```

Когда `open` отказывает и что он делает с проектом помимо выдачи текста, описано в [отдельной заметке](open-effects.md).

## Как заметить нарушение

Гарантия нарушена, если раздел, которому есть что сказать, пропал и не назван в `omitted`. Сравните с `--full`: он даёт всё, что есть сейчас, и чего там нет, того не существует.
