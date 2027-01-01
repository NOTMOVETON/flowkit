# Как записать заметки своих типов и связать их?

Напишите файл, зарегистрируйте его с нужным `--type` и соедините заметки командой `flowkit link`. Связь, концы которой не подходят по типам, и необъявленный тип FlowKit отклоняет и ничего не записывает.

## С чего начинаем

Расширение объявило [тип `decision`, связь `replaces` и папку `decided`](define-note-types.md). Экземпляр `choices` был подключён ещё до этого, поэтому папки в его карте нет.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/templates
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
Y
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
printf '# What was decided\n\n## Why\n\n## What was rejected, and why\n' > extensions/decisions/templates/decision.md
cat > extensions/decisions/extension.yaml <<'Y'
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
    template: templates/decision.md

relations:
  replaces: {description: "The source is in force instead of the target. From the new decision to the old one.", from: [decision], to: [decision]}

layout:
  decided: Decisions, one note for each
Y
-->

## Записать и связать

Владелец заводит папку и описывает её через `flowkit describe`. Затем появляются два решения и одна простая заметка с замерами:

<!-- run -->
```sh
mkdir -p choices/decided
flowkit describe choices decided --about "Decisions, one note for each"
printf '# DDS: Fast DDS\n' > choices/decided/fast-dds.md
printf '# DDS: Cyclone DDS\n' > choices/decided/cyclone-dds.md
printf '# Замеры задержки\n' > choices/decided/latency.md
flowkit register choices decided/fast-dds.md decided/cyclone-dds.md --type decision
flowkit register choices decided/latency.md
flowkit link choices cyclone-dds replaces fast-dds
flowkit link choices cyclone-dds based_on latency
flowkit links choices cyclone-dds
```

<!-- output -->
```
...
outgoing:
- relation: replaces
  note: fast-dds
  type: decision
  path: choices/decided/fast-dds.md
- relation: based_on
  note: latency
  type: note
  path: choices/decided/latency.md
incoming: []
```

Цель достигнута: решения находятся по типу, а ссылка говорит, что новое действует вместо старого. Поиск можно сузить до типа ([как найти заметку](find-note.md)). Что происходит при регистрации, описано в [её контракте](../contracts/registration.md).

## Связь не подходит по типам

`replaces` соединяет два решения, поэтому простую заметку не примет:

<!-- run: fails -->
```sh
flowkit link choices cyclone-dds replaces latency
```

<!-- output -->
```
error:
  code: relation_mismatch
  message: The relation replaces does not join decisions.decision to core.note.
  details:
    relation: replaces
    types:
      from: decisions.decision
      to: core.note
    allowed:
    - from:
      - decisions.decision
      to:
      - decisions.decision
```

Ссылка не записана. Если `latency` на самом деле решение, зарегистрируйте её с этим типом, иначе возьмите `based_on`.

## Такого типа нет

<!-- run: fails -->
```sh
flowkit register choices decided/latency.md --type measurement
```

<!-- output -->
```
error:
  code: unknown_type
  message: choices has no note type 'measurement'.
  details:
    type: measurement
    known:
    - note
    - decision
```

Такие же промахи в самом манифесте ловит `flowkit validate`: несуществующий тип в `from` или `to`, а также тип или связь с именем из Core дают `invalid_manifest`.
