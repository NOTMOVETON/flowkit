# Что получит агент по вызову и что FlowKit отклонит?

Агент получает каждое поле постановки вместе с тем, откуда оно взялось: от заказчика, от FlowKit или из настроек. Вызов с `--inputs` проверяется по контракту до выдачи текстов: при отказе названо поле, ничего не записано, и заказчик повторяет вызов с исправленной постановкой. Результат FlowKit проверяет только тогда, когда он возвращается через поручение.

## С чего начинаем

В расширении `decisions` навыки `frame` и `decide` с [контрактами постановки и результата](define-brief-and-result.md): главное поле `question`, настройка `depth`. Экземпляр называется `choices`.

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
cat > extensions/decisions/contracts/question.yaml <<'Y'
# A question that needs a decision.
required: [question]
properties:
  question: What has to be decided
  context: The situation, what we see, what we expect, what was tried
  options: Options that are already known
  based_on: {type: array, items: {type: string, format: reference}, description: Notes to start from}
  depth: {type: string, enum: [quick, normal, deep], description: How far to compare}

system:
  code: instance.project.code
  mode: call.mode

settings:
  depth: normal
Y
cat > extensions/decisions/contracts/recommendation.yaml <<'Y'
# What the caller goes on working with.
required: [recommendation, reasons]
properties:
  recommendation: The option to take
  reasons: Why, with the evidence
  note: Address of the note, if one was written
Y
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

assemblies:
  method: {file: instructions/decide.md}

skills:
  frame:
    description: Turn a short request into a full decision brief without deciding
    outputs: contracts/question.yaml
    instructions: [core.brief_form, core.frame]
  decide:
    description: Compare the options for one question and recommend one
    inputs: contracts/question.yaml
    outputs: contracts/recommendation.yaml
    instructions: [core.framing, method]
Y
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
-->

## Заказчик передаёт вопрос

Дайте экземпляру папку с кодом и другую глубину, а затем вызовите навык с одним вопросом:

<!-- run -->
```sh
mkdir robot-code
printf 'project:\n  code: ../robot-code\n' >> choices/instance.yaml
flowkit settings choices depth quick
flowkit open choices.decide --inputs '{question: "Какой DDS взять?"}'
```

<!-- output -->
```
...
## Brief

From the caller:

```yaml
question: Какой DDS взять?
```

`code` появился, потому что теперь экземпляр называет эту папку, а `depth` взят из экземпляра вместо значения по умолчанию. Значение из постановки сильнее обоих:

<!-- run -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?", depth: deep}'
```

<!-- output -->
```
...
From the caller:

```yaml
question: Какой DDS взять?
depth: deep
```

## Что отклоняется

Нет главного поля:

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{context: "Два дня спорим о DDS"}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'choices.decide inputs: ''question'' is a required property'
  details:
    label: choices.decide inputs
    pointer: ''
    constraint: required
```

Значение не по схеме:

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?", depth: thorough}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'choices.decide inputs/depth: ''thorough'' is not one of [''quick'', ''normal'', ''deep'']'
...
```

Поле, которое заполняет FlowKit:

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?", mode: agent}'
```

<!-- output -->
```
error:
  code: system_input
  message: 'choices.decide inputs: FlowKit fills mode; do not pass them.'
...
```

Заметка, которой нет в карте экземпляра:

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?", based_on: [dds]}'
```

<!-- output -->
```
error:
  code: unknown_note
  message: 'based_on: choices has no note ''dds'' in its map.'
...
```

Поле, которого нет в контракте, тоже отклоняется, с кодом `schema_validation`. Если поле из `system` стоит в `required`, а значения у него нет (например, `code` без папки с кодом), будет `missing_system_value`. Поэтому требуйте такое поле, только когда без него навык бесполезен: у [разового вызова через `ext:`](use-method-once.md) нет экземпляра, а значит, и значений `instance.*`.

## Постановка верна, но бедна

FlowKit проверяет форму, а не то, достаточно ли сказано. `{question: "Что делать с роботом?"}` пройдёт. Дальше решает агент, а как ему быть, говорит `core.framing` в ваших инструкциях:

- с человеком — сказать, что неясно, и предложить сначала уточнить постановку;
- с другим агентом (`mode: agent`) — продолжать и назвать предположения в результате;
- если постановку выполнить нельзя — вернуть её и назвать поле.

Для большой работы это заранее делает навык `frame`. Он принимает короткую просьбу (постановку Core) и возвращает постановку для `decide` без полей из `system`:

<!-- run -->
```sh
flowkit brief choices.frame
```

<!-- output -->
```
...
## Outputs

```yaml
# A question that needs a decision.
required: [question]
...
```

## Когда проверяется результат

FlowKit сверяет результат с контрактом, только когда тот возвращается через [поручение](../concepts/assignment.md). Здесь навык выполняет другая сессия и забывает причины:

<!-- run: fails -->
```sh
id=$(flowkit assignments.create choices.decide --inputs '{question: "Какой DDS взять?"}' --request-id q1 --delegate --json | sed -E 's/.*"id": *"([0-9a-f]+)".*/\1/')
flowkit open --assignment $id --session executor
flowkit assignments.complete $id --outputs '{recommendation: "Cyclone DDS"}' --request-id r1 --session executor
```

<!-- output -->
```
...
Filled by FlowKit:

```yaml
code: /home/you/wiki/robot-code
mode: agent
```

```mermaid
sequenceDiagram
    participant o as Заказчик
    participant f as FlowKit
    participant e as Исполнитель
    o->>f: assignments.create с постановкой
    e->>f: open --assignment
    f-->>e: навык, mode agent
    e->>f: assignments.complete без reasons
    f-->>e: отказ schema_validation, поручение открыто
    e->>f: assignments.complete с обоими полями
```

Исполнитель получил `mode: agent`, а неполный результат не принят. В разговоре, где агент просто отвечает человеку, результат никто не проверяет: там контракт — это инструкция.
