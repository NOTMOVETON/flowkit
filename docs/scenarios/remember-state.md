# Как сделать, чтобы метод что-то помнил между сессиями?

Объявите части состояния в `state` манифеста `extension.yaml`. Видов три: работы — для всего, что начали, прервали и закончили; список записей — для именованных записей одной формы; документ — для одного документа YAML. Каждый экземпляр хранит свои значения в файлах папки `state/`, их читает любая следующая сессия, а агенты меняют все три вида командой `flowkit set`, поэтому кода для состояния не нужно. Заметкам, решениям и длинным текстам в состоянии не место ([состояние или заметка](../concepts/state.md)).

Пример: метод `decisions` не должен терять вопросы, которые ещё не решены. Одна сессия их собирает, а следующая решает по одному.

## С чего начинаем

В расширении один навык `decide` с текстом в `instructions/decide.md`. Он ничего не помнит.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts
cat > extensions/decisions/instructions/decide.md <<'Y'
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
Y
-->

## Выбрать виды

| Вид | Для чего | Как объявляют |
|---|---|---|
| работы | Всё, что начали, прервали и закончили | `core.works` или, со своими полями, `{include: core.works, fields: {<name>: <description>}}` |
| список записей | Именованные записи одной формы | `{kind: records, fields: <contract>}` |
| документ | Один документ YAML | `{kind: document, schema: <contract>}` |

Ход дела ведите через `core.works`, а не своим списком: там уже есть статусы, порядок, `now` и `outcome`, и открытые работы FlowKit показывает каждой сессии ([что такое работа](../concepts/work.md)). Часть с работами у расширения может быть только одна: двум понадобился бы один файл `works.yaml`, и вторую `validate` отклоняет с `invalid_manifest`. Что умеет каждый вид, описано в [видах состояния](../contracts/state-parts.md).

Вопросы — это именованные записи, то есть список записей. Его контракт описывает одну запись:

<!-- file: extensions/decisions/contracts/question-record.yaml -->
```yaml
# One question in the list.
required: [question, status]
properties:
  question: What has to be decided
  status: {type: string, enum: [waiting, deciding, decided], description: Where it stands}
  urgent: {type: boolean, description: Before all others}
```

Предпочтения владельца — один небольшой документ. Обязательных полей у него нет, потому что агенты заполняют его понемногу:

<!-- file: extensions/decisions/contracts/habits.yaml -->
```yaml
# What the owner likes, learnt while working.
properties:
  tools: {type: array, items: {type: string}, description: Tools the owner trusts}
  note: What to keep in mind when comparing
```

## Объявить и показать

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
entry: order

assemblies:
  order:
    text: >-
      Collect questions in the list `questions`, then decide them one by one with the skill `decide`.
      A question that takes more than one session is a work.
  waiting: {state_fields: [questions]}
  method: {file: instructions/decide.md}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: [method, waiting]

state:
  works: core.works
  questions: {kind: records, fields: contracts/question-record.yaml}
  habits: {kind: document, schema: contracts/habits.yaml}
```

Раздел `{state_fields: [questions]}` показывает текущее содержимое части там, где стоит; `[habits.note]` показывает одно поле. Состояние принадлежит расширению, поэтому такого раздела не может быть в текстах, которые уходят другому навыку. `entry` говорит агентам, когда пользоваться списком: без этой фразы никто не узнает, что его надо заполнять.

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
```

<!-- output -->
```
valid: true
...
state:
- works
- questions
- habits
...
```

## Сессия записывает

Агент, собирающий вопросы, пишет их командой `set`. Цель — `<part>.<name>` для записи и работы и просто `<part>` для документа.

<!-- run -->
```sh
flowkit set choices questions.dds question="Какой DDS взять?" status=waiting
flowkit set choices questions.rtos question="Нужна ли RTOS?" status=waiting urgent=true
flowkit set choices habits tools='[ros2 doctor]'
flowkit set choices works.dds title="Выбрать DDS" now="Собираю замеры задержки"
ls choices/state
```

<!-- output -->
```
instance: choices
target: questions.dds
status: created
fields:
  question: Какой DDS взять?
  status: waiting
...
target: habits
status: changed
fields:
  tools:
  - ros2 doctor
...
habits.yaml
questions.yaml
works.yaml
```

Каждая часть — один файл с именем части, если в объявлении нет `file:`. Это обычный YAML, и он попадает в git вместе с проектом ([папки и файлы](../contracts/folders-and-files.md)). Агенты не правят эти файлы руками: `set` проверяет каждое значение и замечает, что его изменила другая сессия.

## Следующая сессия читает

Новая сессия, здесь `tomorrow`, входит в экземпляр и без вопросов видит работы с тем, что сделано последним:

<!-- run -->
```sh
flowkit open choices --session tomorrow
```

<!-- output -->
```
...
## Works

In the order of the queue; `state choices works.<name>` shows one completely.

- `dds` [open] — Выбрать DDS — now: Собираю замеры задержки — also open in another session
```

А открыв навык, она видит список в разделе `waiting`:

<!-- run -->
```sh
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}' --session tomorrow
```

<!-- output -->
```
...
instance: choices
state:
  questions:
    dds:
      question: Какой DDS взять?
      status: waiting
    rtos:
      question: Нужна ли RTOS?
      status: waiting
      urgent: true
...
```

```mermaid
flowchart LR
    first["Первая сессия"] -- "set" --> files[("choices/state/<br/>файлы YAML")]
    files -- "работы при входе" --> next["Сессия tomorrow"]
    files -- "вопросы в навыке" --> next
    files -- "команда state" --> next
```

Сессии связаны только через файлы. Любую часть в любой момент показывает `flowkit state choices questions`. Цель достигнута: записанное одной сессией направляет следующую.

## Что не класть в состояние

- То, что человек должен читать или на что ссылаться. Решение с причинами — это заметка, а запись только говорит, где оно сейчас.
- Секреты: файлы состояния уходят в git.
- У разового вызова через `ext:` нет экземпляра, а значит, и состояния ([метод на один раз](use-method-once.md)).

Изменение формы части должно пережить старые значения: новой версии с таким изменением нужен [перенос состояния](migrate-state.md). Когда шаг над состоянием должен каждый раз давать одно и то же, например «взять следующий ждущий вопрос, срочные первыми», [напишите операцию](write-operation.md).

Какие записи FlowKit не примет и что делать, если владелец выключил часть, описано в [отказах при записи состояния](state-refusals.md).
