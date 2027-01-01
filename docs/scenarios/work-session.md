# Как сессия проходит путь от начала до законченной работы?

Сессия входит в три шага: получает проект, потом экземпляр, в котором будет работать, потом навык с заполненной постановкой. Дальше агент работает с обычными файлами, записывает заметки командами `register` и `link`, ведёт работу командой `set` и закрывает её с итогом. Ничего из этого не живёт только в разговоре, поэтому оборванную сессию подхватывает следующая.

Участвуют вы и ваш агент. В примере вы просите агента прочитать спецификацию DDS ради одного вопроса и оставить конспект. Начальное состояние: проект `~/wiki`, в нём экземпляр `robotics` расширения Core, а внутри него `robotics.reading` расширения `reading-list` из примеров. Команды ниже выполняет агент. Вы тоже можете их выполнить и увидите те же тексты.

## Весь путь

```mermaid
sequenceDiagram
    participant u as Вы
    participant a as Агент
    participant f as FlowKit
    a->>f: open
    f-->>a: проект, экземпляры, активные работы
    u->>a: просьба
    a->>f: open экземпляр
    f-->>a: правила, папки, навыки, работы
    a->>f: set новая работа
    a->>f: open навык с постановкой
    f-->>a: инструкция и форма результата
    Note over a: читает и правит заметки
    a->>f: register, link, set
    a->>f: set status=done outcome
    a-->>u: ответ
```

Здесь разобраны первые два шага. Остальное — в [«как агент берёт работу и доводит её до конца»](do-work-with-skill.md). Если разговор прервался на середине, смотрите [«как продолжить оборванную работу»](resume-work.md).

## 1. Сессия начинается

С плагином этот шаг происходит сам: в начале сессии перед агентом уже лежит вводный текст проекта. Без плагина агенту велит выполнить команду строка в `AGENTS.md` ([как это настроить](work-without-plugin.md)).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
-->

<!-- run -->
```sh
flowkit open
```

<!-- output -->
```
# Working with FlowKit

FlowKit gives you the methods, notes and state of this project through commands. An extension is a method made of skills; an instance is an extension applied in one folder, with its own notes, map, state and rules.
...
## What you decide
...
# Project

Root: `/home/you/wiki`

Личная вики

## Instances

- `robotics` — core@1.0.0 — Робототехника
- `robotics.reading` — reading-list@1.0.0 — Что прочитать по робототехнике
```

Во вводном тексте лежат:

- правила работы с FlowKit;
- что агент решает сам, а о чём спрашивает ([кто решает](../concepts/who-decides.md));
- описание и инструкции проекта;
- его экземпляры;
- активные работы и то, что требует внимания, если они есть.

Точный состав и пределы описаны [в контракте о вводных текстах](../contracts/entries.md).

## 2. Агент входит в экземпляр

Вы говорите: «прочитай спецификацию DDS и сделай конспект: от чего зависит задержка». Агент выбирает экземпляр, чьё описание подходит.

<!-- run -->
```sh
flowkit open robotics.reading
```

<!-- output -->
```
# robotics.reading

Extension: reading-list@1.0.0
Folder: `/home/you/wiki/robotics/reading`
Lies inside: `robotics`. Their rules do not apply here.
...
## Folders

- `sources` — Texts that were read, one note for each
- `summaries` — Summaries, one for each source and question

## Skills

- `robotics.reading.frame` — Turn a request such as "read this for me" into a full reading brief
- `robotics.reading.read` — Read one source for a question and keep a summary of it
- `robotics.reading.initialize` — Set up a new reading list from the files and links that already exist
...
```

Вводный текст проекта здесь не повторился: сессия его уже получила. Правило такое. То, что вы спросили, выдаётся целиком. Уровни выше, которые сессия уже получала, пропускаются. Уровень, чей текст с тех пор изменился, выдаётся снова. Подробности — [в контракте о доставке](../contracts/delivery.md).

## Как увидеть то, что читает агент

Выполните ту же команду сами. У вашего терминала своя [сессия](../concepts/session.md), поэтому уже показанные ему тексты уровней выше пропускаются. Ключ `--full` вернёт и их.

```sh
flowkit open robotics.reading --full
```

Тексты для всех сессий проекта, например на каком языке отвечать, пишут в `instructions` файла `flowkit.yaml` ([все его поля](../contracts/flowkit-yaml.md)). Если экземпляр работает над кодом, который лежит в другом месте, назовите эту папку и файл правил репозитория в блоке `project` его [`instance.yaml`](../contracts/instance-paths.md).

Текст никогда не обрезают ради предела размера: раздел выдаётся целиком или называется пропущенным ([когда ответ слишком большой](../contracts/answer-size.md)).
