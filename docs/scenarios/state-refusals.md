# Что `set` не даст записать в состояние?

`flowkit set` отклоняет значение не по контракту, новую запись без обязательных полей, неизвестную часть и часть, которую выключил владелец. При отказе ничего не записывается. Ещё он не даёт затереть поле, которое после вас изменила другая сессия.

## С чего начинаем

У расширения `decisions` три [части состояния](remember-state.md): `works`, `questions` и `habits`. В экземпляре `choices` записан вопрос `dds`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
cat > extensions/decisions/contracts/question-record.yaml <<'Y'
required: [question, status]
properties:
  question: What has to be decided
  status: {type: string, enum: [waiting, deciding, decided], description: Where it stands}
  urgent: {type: boolean, description: Before all others}
Y
cat > extensions/decisions/contracts/habits.yaml <<'Y'
properties:
  tools: {type: array, items: {type: string}, description: Tools the owner trusts}
  note: What to keep in mind when comparing
Y
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

assemblies:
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
Y
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit set choices questions.dds question="Какой DDS взять?" status=waiting
-->

## Значение не по контракту

<!-- run: fails -->
```sh
flowkit set choices questions.dds status=done
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'questions.dds/status: ''done'' is not one of [''waiting'', ''deciding'', ''decided'']'
...
```

В новой записи должны быть обязательные поля, и только объявленные:

<!-- run: fails -->
```sh
flowkit set choices questions.mqtt status=waiting
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'questions.mqtt: ''question'' is a required property'
...
```

## Такой части нет

<!-- run: fails -->
```sh
flowkit set choices decisions.dds question="Какой DDS взять?"
```

<!-- output -->
```
error:
  code: unknown_part
  message: decisions has no state part 'decisions'.
  details:
    part: decisions
    known:
    - habits
    - questions
    - works
```

## Другая сессия уже изменила поле

Если вторая сессия поменяла поле после того, как первая его видела, `set` отвечает `field_changed`. Первая читает значение заново и только потом пишет ([что гарантирует `set`](../contracts/field-changed.md)).

## Удалить и закрыть

Запись убирает `flowkit set choices questions.dds --remove`. Работу не удаляют: её закрывают через `status=done` или `status=cancelled`, и она уходит в архив.

## Владелец выключил часть

Экземпляр может выключить часть. Здесь владелец не хочет, чтобы FlowKit хранил привычки:

<!-- run -->
```sh
printf 'state: {habits: false}\n' >> choices/instance.yaml
```

<!-- run: fails -->
```sh
flowkit set choices habits note="Только открытые решения"
```

<!-- output -->
```
error:
  code: part_disabled
  message: choices has switched the state part habits off.
...
```

Раздел с `state_fields` этой части тогда молча пропадает из текстов. Поэтому навык не должен зависеть от части, которая лишь улучшает его работу. Пишите инструкции так, чтобы они имели смысл и без неё.
