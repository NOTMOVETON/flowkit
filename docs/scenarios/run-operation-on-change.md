# Как при изменении заметки запустить код расширения?

Поставьте правило `{operation: <name>}`. FlowKit вызовет операцию с `path`, `id`, `event` и `edition`, и её входной контракт должен объявить все четыре. Записанные кодом заметки операция называет в `files`, чтобы FlowKit их зарегистрировал. Коду нужно разрешение человека. Берите операцию, когда шаг должен выполняться каждый раз: подсказка (`hint`) оставляет работу агенту ([как добавить подсказку](react-to-changed-note.md)).

Здесь метод `decisions` хочет, чтобы список всех решений всегда был свежим.

```mermaid
flowchart TD
    change["Заметка decision изменена"] --> approved{"Код разрешён?"}
    approved -->|"нет"| refused["code_not_approved, заметка записана"]
    approved -->|"да"| inputs{"Входы подходят контракту?"}
    inputs -->|"нет"| schema["schema_validation, заметка записана"]
    inputs -->|"да"| run["Операция пишет index.md"]
    run --> reg["FlowKit регистрирует названное в files"]
```

Что бы ни случилось с операцией, изменённая заметка остаётся зарегистрированной.

## Начальное состояние

Расширение `decisions` с типом `decision` и правилом-подсказкой подключено как `choices`. Заметка `decided/dds.md` уже зарегистрирована и один раз изменена.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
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
    on_change: {hint: "Check the notes and works that rely on this decision."}
Y
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
mkdir choices/decided
printf '# DDS: Fast DDS\n' > choices/decided/dds.md
flowkit register choices decided/dds.md --type decision
printf '# DDS: Cyclone DDS\n' > choices/decided/dds.md
flowkit changed choices/decided/dds.md
-->

## Операция и её контракты

<!-- file: extensions/decisions/contracts/changed.yaml -->
```yaml
# What FlowKit passes to the operation of a change rule.
required: [path, id, event, edition]
properties:
  path: Path of the note in the instance
  id: Id of the note
  event: What happened to it
  edition: {type: integer, description: Edition after the change}
```

<!-- file: extensions/decisions/contracts/indexed.yaml -->
```yaml
required: [listed]
properties: {listed: {type: integer, description: Decisions in the list}}
```

<!-- file: extensions/decisions/operations/index.py -->
```python
"""Keep the list of decisions in decided/index.md up to date."""

import json
from pathlib import Path
import sys

request = json.load(sys.stdin)
folder = Path(request["system"]["folder"]) / "decided"
titles = [f"- [{path.read_text(encoding='utf-8').splitlines()[0].lstrip('# ')}]({path.name})"
          for path in sorted(folder.glob("*.md")) if path.name != "index.md"]
(folder / "index.md").write_text("# Решения\n\n" + "\n".join(titles) + "\n", encoding="utf-8")
json.dump({"result": {"listed": len(titles)}, "files": ["decided/index.md"]}, sys.stdout)
```

Объявите операцию и поставьте её вместо подсказки. `urgent: true` рядом с подсказкой или операцией велит агенту заняться изменением сейчас, а не упомянуть о нём. Берите его только для того, что не ждёт.

<!-- run -->
```sh
cat >> extensions/decisions/extension.yaml <<'Y'

operations:
  index:
    description: Rewrite the list of decisions
    inputs: contracts/changed.yaml
    outputs: contracts/indexed.yaml
    handler: operations/index.py
Y
sed -i 's/on_change: .*/on_change: {operation: index, urgent: true}/' extensions/decisions/extension.yaml
printf '# Решения\n' > choices/decided/index.md
flowkit register choices decided/index.md
printf '# DDS: Zenoh\n' > choices/decided/dds.md
flowkit register choices decided/dds.md
```

<!-- output -->
```
...
  action: operation
  operation: index
  problem:
    code: code_not_approved
...
```

Правилу, которое запускает код, нужно разрешение человека. Заметку всё равно зарегистрировали, а операция не выполнилась. Регистрация не повторяется: разрешение, данное позже, не запустит операцию за неё. Пусть это сделает следующее изменение, или вызовите операцию командой `flowkit call` и зарегистрируйте записанные файлы сами, потому что вызов ничего не регистрирует. Заново пробуется только ещё не зарегистрированная правка, при каждой проверке ([когда срабатывает правило](../contracts/rule-triggers.md)). Человек разрешает, и следующее изменение запускает операцию:

<!-- run -->
```sh
flowkit approve --path extensions/decisions
printf '# DDS: Zenoh, проверено\n' > choices/decided/dds.md
flowkit register choices decided/dds.md
cat choices/decided/index.md
```

<!-- output -->
```
...
effects:
- instance: choices
  path: decided/dds.md
  id: dds
  event: changed
  edition: 4
  action: operation
  operation: index
  result:
    listed: 1
  registered:
  - decided/index.md
# Решения

- [DDS: Zenoh, проверено](dds.md)
```

Цель достигнута: список следует за решениями, и никто об этом не просит.

## Что операции можно писать

Получилось, потому что `index.md` был заметкой ещё до запуска. Файл, который операция создаёт, остаётся `unregistered` в ответе, и агент регистрирует его с типом. Файл, изменившийся во время запуска и не названный в `files`, считается чужой правкой (`changed_meanwhile`). Поэтому называйте ровно то, что записал код; все случаи — [в контракте о правилах](../contracts/rule-operations.md).

## Контракт без одного из входов

При проверке расширения FlowKit проверяет и контракт входа операции, указанной в правиле типа. Уберите из контракта `edition` и снова вызовите `validate`:

<!-- run: fails -->
```sh
sed -i 's/required: \[path, id, event, edition\]/required: [path, id, event]/; /edition:/d' extensions/decisions/contracts/changed.yaml
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: invalid_manifest
  message: 'type decision on_change: FlowKit calls index with the inputs path, id, event, edition, but its contract does not have edition.'
...
```

В [рабочем режиме](../concepts/working-mode.md) экземпляры этого расширения будут отключены с той же ошибкой. Верните `edition` в контракт. Если владелец назначил операцию в `instance.yaml`, несовместимость обнаружит `rules --check`. Для правила заметки или папки её покажет `describe` при записи, а если карта уже изменена вручную, запустите `problems`. Ошибку значений при срабатывании правила покажет `problem` в `effects`. Регистрация в таком случае сохраняется. [Входы операции правила](../contracts/rule-operations.md)
