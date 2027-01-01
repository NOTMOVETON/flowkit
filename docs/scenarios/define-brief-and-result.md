# Как описать, что навык принимает и что возвращает?

У навыка один вход, постановка, и один результат. Опишите каждый в файле контракта — коротком YAML со списком полей — и назовите эти два файла в `inputs` и `outputs` навыка. Обязательным в постановке делайте только главное поле. Навык без контрактов берёт постановку Core (`task`, `context`, `scope`, `criteria`) и возвращает `result`. Что такое постановка и кто заполняет какое поле, сказано в [заметке о постановке](../concepts/brief.md), а все формы контракта — в [описании файлов контрактов](../contracts/contract-files.md).

Пример: метод `decisions` сравнивает варианты и советует один. Пока заказчик видит только общую постановку Core и не может узнать, что навыку нужен вопрос и что он вернёт.

## С чего начинаем

Расширение из [самого маленького примера](write-smallest-extension.md) подключено папкой: один навык `decide` с текстом в `instructions/decide.md` и экземпляр `choices`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 0.1.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
Y
cat > extensions/decisions/instructions/decide.md <<'Y'
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
Y
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
-->

## Два контракта

Постановка:

<!-- file: extensions/decisions/contracts/question.yaml -->
```yaml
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
```

Результат:

<!-- file: extensions/decisions/contracts/recommendation.yaml -->
```yaml
# What the caller goes on working with.
required: [recommendation, reasons]
properties:
  recommendation: The option to take
  reasons: Why, with the evidence
  note: Address of the note, if one was written
```

Агент видит контракт так, как вы его написали, вместе с комментариями. Поэтому пишите их для агента. Что вы в нём решаете:

- **Какое поле обязательно.** Просите только то, что никто не может узнать сам: здесь `question`. Что навык может найти или предположить, оставьте необязательным.
- **Описание или схема.** `question: What has to be decided` принимает любое непустое значение. JSON Schema пишите там, где неверное значение сломает работу: выбор из списка (`enum`), число, список.
- **`system`.** Эти поля FlowKit заполняет из проекта и вызова, заказчик передать их не может. `mode` равен `human` в разговоре и `agent` в поручении, где спросить некого. `code` не появляется, если экземпляр не называет папку с кодом.
- **`settings`.** Дают полю значение по умолчанию, которое может изменить владелец экземпляра. Берётся значение из постановки, иначе из экземпляра, иначе это значение по умолчанию.
- **`format: reference`.** Помечает имя заметки. Имя, которого FlowKit не находит, он отвергает.
- **Результат** — это то, с чем заказчик будет работать дальше, а не отчёт о работе. В любом результате могут быть `brief`, `assumptions` и `open_questions`, объявлять их не надо.

## Назвать контракты в манифесте

В списке `instructions` стоят имена. Поэтому дайте тексту метода имя в `assemblies` и добавьте `core.framing` — текст Core о том, что агенту делать с постановкой. Второй навык, `frame`, превращает короткую просьбу в полную постановку: его `outputs` — тот же файл, что `inputs` навыка `decide`.

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 0.1.0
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
```

```mermaid
flowchart LR
    short["Короткая просьба<br/>постановка Core"] --> frame["Навык frame"]
    frame --> question["question.yaml"]
    question --> decide["Навык decide"]
    decide --> rec["recommendation.yaml"]
```

Один файл контракта служит результатом первого навыка и входом второго, поэтому они не разойдутся.

## Что видит заказчик

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit brief choices.decide
```

<!-- output -->
```
valid: true
extension: decisions@0.1.0
...
## Inputs

```yaml
# A question that needs a decision.
required: [question]
...
settings:
  depth: normal
```

Открытый без `--inputs` навык даёт предварительный вид: отказа нет, а в ответе названо, чего пока не хватает.

<!-- run -->
```sh
flowkit open choices.decide
```

<!-- output -->
```
...
## Brief

Filled by FlowKit:

```yaml
mode: human
```

Цель достигнута: из `flowkit brief` заказчик узнаёт, что передать и что вернётся. Что получит агент по настоящему вызову и какие вызовы FlowKit отклонит, смотрите в [проверке постановки и результата](check-brief-and-result.md).

## Как менять контракт потом

На контракты опирается заказчик. Экземпляр изменить их не может ([местные правила](../contracts/local-rules.md)). Новое обязательное поле или удалённое поле ломает вызовы, поэтому это изменение интерфейса: [опубликуйте его новой версией](release-new-version.md).
