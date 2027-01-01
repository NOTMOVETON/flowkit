# Как выпустить версию, у которой состояние другой формы?

Поднимите номер командой `flowkit extension-version`, объявите под `migrate` операцию, которая переводит старую форму в новую, и проверьте обновление на копии проекта с настоящим состоянием. `flowkit upgrade` запускает эту операцию для каждого экземпляра с входами `from` и `to` и состоянием, каким его оставила старая версия, проверяет ответ по новым контрактам и переключает все экземпляры этого расширения или ни одного ([гарантии обновления](../contracts/upgrading-extensions.md)).

```mermaid
flowchart TB
    old["Состояние экземпляра<br/>в старой форме"] -->|"from, to, state"| op["Операция migrate"]
    op -->|"изменённые части"| check["Проверка по<br/>новым контрактам"]
    check -->|"прошли все экземпляры"| write["Запись и переключение"]
```

Операция только предлагает новое состояние, а проверяет и записывает его FlowKit.

Пример: в версии 1.0.0 расширения `decisions` вопрос бывает `waiting`, `deciding` или `decided`. В 2.0.0 остаются только `open` и `decided`.

## С чего начинаем

Версия 1.0.0 установлена, ею пользуются два экземпляра, и в каждом по вопросу:

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
cat > extensions/decisions/contracts/question-record.yaml <<'Y'
required: [question, status]
properties:
  question: What has to be decided
  status: {type: string, enum: [waiting, deciding, decided], description: Where it stands}
Y
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md

state:
  questions: {kind: records, fields: contracts/question-record.yaml}
Y
flowkit install ./extensions/decisions
flowkit connect decisions choices --description "Решения по роботу"
flowkit connect decisions software --description "Решения по софту"
flowkit set choices questions.dds question="Какой DDS взять?" status=waiting
flowkit set software questions.ci question="Где собирать?" status=deciding
-->

<!-- run -->
```sh
flowkit state choices questions
flowkit state software questions
```

<!-- output -->
```
instance: choices
state:
  questions:
    dds:
      question: Какой DDS взять?
      status: waiting
instance: software
state:
  questions:
    ci:
      question: Где собирать?
      status: deciding
```

Проект, который берёт расширение прямо из его папки, не имеет постоянной версии, и `flowkit upgrade` отказывает ему с `invalid_request`. Чтобы попробовать обновление там, сначала [переведите проект на установленную старую версию](switch-folder-and-version.md), пока папка не изменена.

## Изменённой версии нужен новый номер

Измените контракт и попробуйте установить папку как есть:

<!-- run: fails -->
```sh
sed -i 's/enum: \[waiting, deciding, decided\]/enum: [open, decided]/' extensions/decisions/contracts/question-record.yaml
flowkit install ./extensions/decisions
```

<!-- output -->
```
...
error:
  code: version_conflict
  message: decisions@1.0.0 is already installed with other content. Publish a new version or uninstall it first.
...
```

Поднимите номер до 2.0.0:

<!-- run -->
```sh
flowkit extension-version extensions/decisions --bump major
```

<!-- output -->
```
from: decisions@1.0.0
extension: decisions@2.0.0
...
changed: true
...
```

Формат новых записей уже изменился, но обработчика для старых записей пока нет. Добавьте его до установки новой версии.

## Перенос состояния

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 2.0.0
description: Prepare decisions and record them with their reasons
migrate: migrate

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md

operations:
  migrate:
    description: Bring the list of questions into the form of this version
    inputs: contracts/versions.yaml
    outputs: contracts/nothing.yaml
    handler: operations/migrate.py

state:
  questions: {kind: records, fields: contracts/question-record.yaml}
```

<!-- file: extensions/decisions/contracts/versions.yaml -->
```yaml
# Filled by `flowkit upgrade`.
required: [from, to]
properties:
  from: The version the state was written by
  to: This version
```

<!-- file: extensions/decisions/contracts/nothing.yaml -->
```yaml
properties: {}
```

Первая попытка переименовывает только `waiting`:

<!-- file: extensions/decisions/operations/migrate.py -->
```python
"""The status waiting is now called open."""

import json
import sys

questions = json.load(sys.stdin)["state"].get("questions", {})
for item in questions.values():
    if item["status"] == "waiting":
        item["status"] = "open"
json.dump({"result": {}, "state": {"questions": questions}}, sys.stdout)
```

<!-- run -->
```sh
flowkit validate extensions/decisions
```

Перенос — обычная [операция](write-operation.md) с такими правилами:

- Она получает состояние одного экземпляра, все части, в том числе выключенные в нём. В `state` возвращает каждую часть, которую надо изменить, целиком.
- Ей нельзя пользоваться [секретами](use-secret-in-extension.md) и нельзя возвращать часть, которой новая версия не объявляет.
- `from` может быть любой старой версией и даже более новой, когда владелец возвращается на эту. Принимайте все старые, а состояние уже в новой форме отдавайте без изменений.
- Чтобы переименовать часть, верните её содержимое под новым именем. Файл старой части остаётся в папке, и FlowKit его больше не читает.
- Если перенос добавляет `after` или назначает `parent`, проверьте обе связи вместе. Круг живых работ останавливает обновление: в `upgrade_failed` для экземпляра будет `work_cycle` с именами. Исправьте обработчик и повторите на копии проекта.
- Неизменную часть можно не упоминать. Если контракты новой версии принимают старое состояние (например, добавилось необязательное поле), перенос не нужен вовсе.

Дальше — [проверка переноса на копии и само обновление](test-migration.md).
