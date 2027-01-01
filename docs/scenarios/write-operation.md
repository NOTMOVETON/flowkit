# Как написать операцию?

Объявите её в `extension.yaml` под `operations`: описание, контракт входа, контракт результата и файл на Python, то есть обработчик. Обработчик читает один объект JSON из стандартного ввода и печатает один объект в стандартный вывод. Агент запускает операцию командой `flowkit call <instance> <operation>`, когда человек разрешил код. Операцию пишут, когда шаг должен каждый раз выходить одинаково и код сделает его лучше агента. Ради одного состояния код не нужен: агент и так меняет его командой `flowkit set`.

Метод `decisions` держит открытые вопросы в списке. Шаг «возьми следующий: сначала срочные, потом в порядке добавления, и отметь, что по нему решают» как раз такой: два агента не должны выбрать по-разному.

```mermaid
sequenceDiagram
    participant a as Агент
    participant f as FlowKit
    participant o as Обработчик
    a->>f: flowkit call с --request-id
    Note over f: разрешён ли код,<br/>не было ли такого вызова,<br/>подходит ли вход
    f->>o: inputs, state, system
    o-->>f: result и изменённые части state
    Note over f: проверка по контрактам
    f->>f: сохраняет состояние и квитанцию
    f-->>a: result и saved
```

Обработчик сам ничего в проекте не пишет через FlowKit: он получает состояние на вход и возвращает то, что надо изменить.

## С чего начинаем

У расширения есть навык `decide` и часть состояния `questions`: записи с полями `question`, `status` (`waiting`, `deciding`, `decided`) и `urgent` ([память между сессиями](remember-state.md)).

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
cat > extensions/decisions/instructions/decide.md <<'Y'
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
Y
cat > extensions/decisions/contracts/question-record.yaml <<'Y'
required: [question, status]
properties:
  question: What has to be decided
  status: {type: string, enum: [waiting, deciding, decided], description: Where it stands}
  urgent: {type: boolean, description: Before all others}
Y
-->

## Контракты, обработчик, объявление

Контракт есть у обоих направлений, даже если вход пуст:

<!-- file: extensions/decisions/contracts/nothing.yaml -->
```yaml
# This operation needs no input.
properties: {}
```

<!-- file: extensions/decisions/contracts/next.yaml -->
```yaml
# The question to decide now.
required: [found]
properties:
  found: {type: boolean, description: Whether a question is left}
  name: Name of the record
  question: What has to be decided
```

Поле с одним описанием принимает любое непустое значение, число тоже. Там, где неверный тип сломает вызывающего, дайте полю схему, как у `found`.

<!-- file: extensions/decisions/operations/next.py -->
```python
"""Take the next waiting question, urgent ones first, and mark it as being decided."""

import json
import sys

request = json.load(sys.stdin)
questions = request["state"].get("questions", {})
waiting = [name for name, item in questions.items() if item["status"] == "waiting"]
# sorted() keeps the order of the list among questions of the same urgency.
waiting.sort(key=lambda name: not questions[name].get("urgent", False))
if waiting:
    name = waiting[0]
    questions[name]["status"] = "deciding"
    answer = {"result": {"found": True, "name": name, "question": questions[name]["question"]},
              "state": {"questions": questions}}
else:
    answer = {"result": {"found": False}}
json.dump(answer, sys.stdout)
```

В запросе лежат:

- `inputs` — входные данные, проверенные по контракту входа, с подставленными системными полями и настройками;
- `state` — все части состояния, которые экземпляр не отключил (поэтому обработчик берёт их через `get`);
- `system` — `instance`, `folder`, `root`.

В ответе есть `result`, он проверяется по контракту результата. Если что-то меняется, есть и `state`, где каждая изменённая часть дана целиком: запись, которой в ней нет, удаляется. Работы операция менять может, а закрывать нет: это делает `flowkit set`. Операция из правила на изменение может перечислить в `files` записанные файлы ([что делать по изменению заметки](react-to-changed-note.md)). Точная форма описана в [вызове операций](../contracts/operation-call.md).

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
    operations: [next]

operations:
  next:
    description: Return the next waiting question, urgent ones first, and mark it as being decided
    inputs: contracts/nothing.yaml
    outputs: contracts/next.yaml
    handler: operations/next.py

state:
  questions: {kind: records, fields: contracts/question-record.yaml}
```

Строка `operations: [next]` у навыка показывает контракты `next` агенту, который выполняет `decide`. Вызвать операцию можно и без неё. Операцию выбирают по описанию, поэтому напишите, что она делает и что меняет. Имя операции не должно совпадать с именем навыка.

## Разрешите код

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit set choices questions.dds question="Какой DDS взять?" status=waiting
flowkit set choices questions.rtos question="Нужна ли RTOS?" status=waiting urgent=true
```

<!-- output -->
```
valid: true
...
operations:
- next
...
notices:
- code: code_not_approved
  message: 'The code of decisions will not run until a person runs: flowkit approve --path /home/you/wiki/extensions/decisions'
...
```

`validate` проверяет, что файл обработчика есть, и код не запускает. `connect` сразу говорит, чего не хватает. `flowkit brief choices.next` показывает оба контракта такими, какими их видит вызывающий. До разрешения вызов не проходит:

<!-- run: fails -->
```sh
flowkit call choices next '{}' --request-id first
```

<!-- output -->
```
error:
  code: code_not_approved
  message: 'The code of decisions@1.0.0 is not approved on this machine. A person must review it and run: flowkit approve --path /home/you/wiki/extensions/decisions'
...
```

Человек разрешает папку один раз, в терминале. Разрешение действует и после правок кода, так что во время разработки вас не спросят снова. Установленную версию разрешает `flowkit install` ([что должен разрешить человек](../contracts/code-approval.md)).

<!-- run -->
```sh
flowkit approve --path extensions/decisions
```

<!-- output -->
```
Let agents run the operations of this folder as programs on this computer, now and after any change in it:
...
  operations:
    next (operations/next.py): Return the next waiting question, urgent ones first, and mark it as being decided

Type yes to go on: yes
...
approved: true
...
```

## Вызовите

<!-- run -->
```sh
flowkit call choices next '{}' --request-id first
```

<!-- output -->
```
found: true
name: rtos
question: Нужна ли RTOS?
saved:
- questions
```

Срочный вопрос пришёл первым, хотя добавлен вторым. `saved` называет записанные части состояния. Каждому вызову нужен `--request-id`, ключ на ваш выбор. Повторный вызов с тем же ключом отдаёт квитанцию, то есть сохранённый ответ, и код не запускает. Поэтому потерянный ответ можно смело повторить:

<!-- run -->
```sh
flowkit call choices next '{}' --request-id first
```

<!-- output -->
```
found: true
name: rtos
question: Нужна ли RTOS?
saved:
- questions
replayed: true
```

Новый ключ — новый вызов. Приходит второй вопрос, а потом вопросов не остаётся:

<!-- run -->
```sh
flowkit call choices next '{}' --request-id second
flowkit call choices next '{}' --request-id third
```

<!-- output -->
```
found: true
name: dds
question: Какой DDS взять?
saved:
- questions
found: false
```

«Ничего не осталось» — ожидаемый ответ, поэтому обработчик возвращает его в `result`. Туда же кладите любой ожидаемый отказ, например полем `problem`, с текстом о том, что делать вызывающему. Цель достигнута: любой агент, который вызовет `next`, получит вопрос по одному и тому же правилу и оставит список в порядке.

Пока правите обработчик расширения в рабочем режиме, берите на каждую пробу новый ключ. Пока версия в `extension.yaml` та же, старый ключ отдаёт сохранённый ответ, хотя код уже другой.

## Дальше

Что происходит при ошибке в обработчике и в каких условиях он работает, сказано в заметке [«Что может обработчик и что бывает, когда он ошибается?»](operation-handler-limits.md).
