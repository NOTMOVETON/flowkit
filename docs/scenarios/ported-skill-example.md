# Как выглядит перенесённый навык и почему скрипт надо переделать?

Из шапки получаются `id` и `description`, из «use this when» — описание навыка, из аргумента и вопроса — постановка с настройкой, из формы ответа — контракт результата, из журнала — часть состояния, из скрипта — операция. Пути в домашний каталог исчезают. Скрипт для командной строки нельзя просто скопировать: операция получает JSON на вход и отвечает JSON.

## С чего начинаем

[Исходный навык](port-skill.md) `review-decision` — это `SKILL.md` и `count.py`, который берёт имя файла из командной строки и печатает число отвергнутых вариантов. Проект для переноса уже есть.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p ~/old-skills/review-decision
cat > ~/old-skills/review-decision/count.py <<'Y'
import sys
text = open(sys.argv[1], encoding="utf-8").read()
print(sum(line.startswith("- ") for line in text.splitlines()))
Y
-->

```mermaid
flowchart LR
    subgraph old["Источник"]
        text["SKILL.md"]
        script["count.py"]
        log["~/reviews.md"]
    end
    subgraph new["Расширение review"]
        skill["Навык review<br/>и контракты"]
        op["Операция<br/>count-rejected"]
        state["Состояние<br/>reviews"]
    end
    text --> skill
    script --> op
    log --> state
```

## Расширение целиком

<!-- file: extensions/review/extension.yaml -->
```yaml
format: 2
id: review
version: 0.1.0
description: Review decisions before a team accepts them

assemblies:
  method: {file: instructions/main.md}

skills:
  review:
    description: Give a verdict on one decision, with its weak points
    inputs: contracts/decision.yaml
    outputs: contracts/verdict.yaml
    instructions: [core.framing, method]
    operations: [count-rejected]

operations:
  count-rejected:
    description: Count the options that a decision lists as rejected
    inputs: contracts/text.yaml
    outputs: contracts/count.yaml
    handler: operations/count.py

state:
  reviews: {kind: records, fields: contracts/review.yaml}
```

<!-- file: extensions/review/instructions/main.md -->
```markdown
# Review a decision

1. Name what the decision rests on, and check each point.
2. Call the operation `count-rejected` with the text of the decision. A decision that rejected nothing is a weak one.
3. Answer with the verdict first, then the weak points. Strictness: {{task.strictness}}.
4. Record the verdict: `flowkit set <instance> reviews.<name> verdict=<verdict> date=<date>`.
```

<!-- file: extensions/review/contracts/decision.yaml -->
```yaml
# A decision to look at again.
required: [decision]
properties:
  decision: The text of the decision
  strictness: {type: string, enum: [easy, normal, hard], description: How strict to be}
settings:
  strictness: normal
```

<!-- file: extensions/review/contracts/verdict.yaml -->
```yaml
required: [verdict, weak_points]
properties:
  verdict: {type: string, enum: [sound, unsound, unclear], description: Whether the decision holds}
  weak_points: The weak points, the worst first
```

<!-- file: extensions/review/contracts/review.yaml -->
```yaml
# One review that was made.
required: [verdict]
properties:
  verdict: {type: string, enum: [sound, unsound, unclear], description: The verdict}
  date: Day of the review
```

<!-- file: extensions/review/contracts/text.yaml -->
```yaml
required: [text]
properties: {text: The text of the decision}
```

<!-- file: extensions/review/contracts/count.yaml -->
```yaml
required: [count]
properties: {count: {type: integer, description: Lines of rejected options}}
```

## Скрипт должен говорить по протоколу операции

Попробуйте взять его как есть:

<!-- run -->
```sh
mkdir -p extensions/review/operations
cp ~/old-skills/review-decision/count.py extensions/review/operations/
flowkit validate extensions/review
flowkit connect ./extensions/review review --description "Разбор решений"
flowkit approve --path extensions/review
```

<!-- output -->
```
valid: true
extension: review@0.1.0
...
    count-rejected (operations/count.py): Count the options that a decision lists as rejected

Type yes to go on: yes
...
```

<!-- run: fails -->
```sh
flowkit call review count-rejected '{text: "- Fast DDS\n- Zenoh"}' --request-id one
```

<!-- output -->
```
error:
  code: handler_failed
  message: The operation ended with the exit code 1.
...
```

`validate` прошёл, потому что кода он не запускает. Скрипт читает `sys.argv`, а операция получает один объект JSON на стандартный вход и отвечает одним объектом на стандартный выход:

<!-- file: extensions/review/operations/count.py -->
```python
"""Count the options that a decision lists as rejected."""

import json
import sys

text = json.load(sys.stdin)["inputs"]["text"]
json.dump({"result": {"count": sum(line.startswith("- ") for line in text.splitlines())}}, sys.stdout)
```

<!-- run -->
```sh
flowkit call review count-rejected '{text: "- Fast DDS\n- Zenoh"}' --request-id one
```

<!-- output -->
```
count: 2
```

Если бы скрипт печатал только число, вызов тоже не прошёл бы, с `invalid_proposal`: в ответе должен быть `result`.

## Посмотреть глазами агента

<!-- run -->
```sh
flowkit open review.review --inputs '{decision: "Берём Cyclone DDS", strictness: hard}' --full
```

<!-- output -->
```
...
## Brief

From the caller:

```yaml
decision: Берём Cyclone DDS
strictness: hard
```

Цель достигнута: метод тот же, но теперь постановку и результат можно прочитать заранее, операцию разрешил человек, а разборы любая следующая сессия найдёт в состоянии, а не в файле домашнего каталога. Сравните результат с источником ещё раз и скажите, что не перенесено. Затем [проверьте расширение](test-extension.md), как любое другое.
