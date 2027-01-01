# Как проверить перенос состояния до того, как им воспользуются?

Установите новую версию и выполните `flowkit upgrade` на копии проекта с настоящим состоянием. Тот, кто обновляется, ваш обработчик починить не сможет. Установка ни один проект не меняет: каждый остаётся на своей версии до `upgrade`. Если перенос меняет зависимости работ, включите в пробу `parent` и `after`. Отказ `upgrade_failed` с проблемой `work_cycle` называет круг по звеньям. Исправьте перенос и повторите на той же копии.

Пример: расширение `decisions` 2.0.0 вместо статусов `waiting`, `deciding` и `decided` оставляет `open` и `decided`. Оно несёт [операцию переноса](migrate-state.md), которая пока переименовывает только `waiting`. В вики на версии 1.0.0 два экземпляра.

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
sed -i 's/enum: \[waiting, deciding, decided\]/enum: [open, decided]/' extensions/decisions/contracts/question-record.yaml
flowkit extension-version extensions/decisions --bump major
printf '\nmigrate: migrate\n' >> extensions/decisions/extension.yaml
sed -i 's/^state:/operations:\n  migrate:\n    description: Bring the list of questions into the form of this version\n    inputs: contracts\/versions.yaml\n    outputs: contracts\/nothing.yaml\n    handler: operations\/migrate.py\n\nstate:/' extensions/decisions/extension.yaml
printf 'required: [from, to]\nproperties:\n  from: The version the state was written by\n  to: This version\n' > extensions/decisions/contracts/versions.yaml
printf 'properties: {}\n' > extensions/decisions/contracts/nothing.yaml
cat > extensions/decisions/operations/migrate.py <<'PY'
"""The status waiting is now called open."""

import json
import sys

questions = json.load(sys.stdin)["state"].get("questions", {})
for item in questions.values():
    if item["status"] == "waiting":
        item["status"] = "open"
json.dump({"result": {}, "state": {"questions": questions}}, sys.stdout)
PY
-->

## Попробуйте на копии

Копия — это другая папка, поэтому ей нужно своё разрешение `flowkit allow`.

<!-- run -->
```sh
flowkit validate extensions/decisions
cp -r ~/wiki ~/wiki-copy && cd ~/wiki-copy
flowkit allow
flowkit install ~/wiki/extensions/decisions
```

<!-- output -->
```
valid: true
extension: decisions@2.0.0
...
extension: decisions@2.0.0
...
status: installed
...
approved_operations:
- name: migrate
  description: Bring the list of questions into the form of this version
  handler: operations/migrate.py
```

<!-- run: fails -->
```sh
flowkit upgrade decisions
```

<!-- output -->
```
...
error:
  code: upgrade_failed
  message: 'The project was not changed. software cannot move to decisions@2.0.0: questions.ci/status: ''deciding'' is not one of [''open'', ''decided'']'
...
```

Перенос забыл про `deciding`. `details.instances` называет все экземпляры, которые не могут перейти, с причиной. Не переключилось ничего, и `choices` тоже, хотя его состояние перенеслось бы:

<!-- run -->
```sh
flowkit state choices questions
grep -A2 '^  decisions' flowkit.yaml
```

<!-- output -->
```
instance: choices
state:
  questions:
    dds:
      question: Какой DDS взять?
      status: waiting
  decisions:
    version: 1.0.0
    source: extensions/decisions
```

Исправьте обработчик. Неверная 2.0.0 уже установлена, и тот же номер с другим содержимым снова отклонят. Ни один проект ею ещё не пользуется, поэтому удалите её, установите заново и обновите копию:

<!-- run -->
```sh
sed -i 's/if item\["status"\] == "waiting":/if item["status"] in ("waiting", "deciding"):/' ~/wiki/extensions/decisions/operations/migrate.py
flowkit uninstall decisions@2.0.0
flowkit install ~/wiki/extensions/decisions
flowkit upgrade decisions
flowkit state software questions
```

<!-- output -->
```
...
extension: decisions
from: 1.0.0
to: 2.0.0
status: upgraded
instances:
- instance: choices
  migrated: true
- instance: software
  migrated: true
replacements_to_review: []
code_approved: true
instance: software
state:
  questions:
    ci:
      question: Где собирать?
      status: open
```

Если версия уже покинула вашу машину, не используйте её номер повторно: выпускайте 2.0.1.

## Обновите настоящий проект

<!-- run -->
```sh
cd ~/wiki && flowkit upgrade decisions
flowkit state choices questions
```

<!-- output -->
```
Switch the instances of an extension in this project to another version; its operation migrate may change their state:
...
Type yes to go on: yes
extension: decisions
from: 1.0.0
to: 2.0.0
status: upgraded
instances:
- instance: choices
  migrated: true
- instance: software
  migrated: true
...
      status: open
```

Цель достигнута: все экземпляры проекта на 2.0.0, и их состояние в новой форме. Изменённые файлы `state/` и `flowkit.yaml` — обычные изменения, их смотрят и коммитят.

## Обратной дороги по умолчанию нет

Владелец может назвать старую версию в `--to`. Тогда выполняется перенос той версии, *на которую* переходят, а у 1.0.0 его нет, так что её контракты должны принять нынешнее состояние:

<!-- run: fails -->
```sh
flowkit upgrade decisions --to 1.0.0
```

<!-- output -->
```
...
error:
  code: upgrade_failed
  message: 'The project was not changed. choices cannot move to decisions@1.0.0: questions.dds/status: ''open'' is not one of [''waiting'', ''deciding'', ''decided'']'
...
```

Поэтому советуйте владельцам сделать коммит до обновления. Как они обновляются, сверяют заменённые тексты и возвращаются назад: [новая версия в проекте](upgrade-extension.md) и [возврат на старую](downgrade-extension.md).
