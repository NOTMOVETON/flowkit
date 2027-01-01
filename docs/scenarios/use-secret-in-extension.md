# Как расширению получить ключ?

Объявите под `secrets`, что нужно коду, перечислите эту потребность у операции или программы и читайте из окружения: в `FLOWKIT_SECRET_<NEED>` лежит текст, в `FLOWKIT_SECRET_<NEED>_FILE` — путь к файлу. Расширение называет потребность, но не значение и не место, где пользователь его хранит. Секрет сохраняет и разрешает владелец экземпляра; без этого код его не получит ([что такое секрет](../concepts/secret.md)).

Метод `decisions` получает операцию, которая подписывает решение для доски команды. Ей нужен ключ с правом записи, и она может воспользоваться файлом входа.

```mermaid
flowchart LR
    ext["Расширение объявляет<br/>потребность board-key"]
    owner["Владелец: set-secret<br/>и allow-secret"]
    kit["FlowKit при каждом запуске"]
    code["Обработчик читает<br/>FLOWKIT_SECRET_BOARD_KEY"]
    ext --> kit
    owner --> kit
    kit --> code
```

Расширение и владелец встречаются только в FlowKit: значение не попадает ни в расширение, ни к агенту.

## С чего начинаем

У расширения есть навык `decide` и больше ничего. У автора ключа нет; у владельца вики он лежит в `~/board-key.txt`, а файл входа — в `~/board-login.json`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
printf 'b0ard-key-7Qx9' > ~/board-key.txt
printf '{"user": "wiki-bot", "token": "l0gin-42"}' > ~/board-login.json
-->

## Скажите, что нужно коду

<!-- file: extensions/decisions/contracts/decision.yaml -->
```yaml
required: [text]
properties: {text: The decision to send}
```

<!-- file: extensions/decisions/contracts/published.yaml -->
```yaml
required: [signature, login]
properties:
  signature: Signature of the text, for the board to check
  login: {type: boolean, description: Whether a login file was at hand}
```

<!-- file: extensions/decisions/operations/publish.py -->
```python
"""Sign a decision for the board of the team."""

import hashlib
import hmac
import json
import os
import sys

text = json.load(sys.stdin)["inputs"]["text"]
key = os.environ["FLOWKIT_SECRET_BOARD_KEY"]               # as: value, the text
login = os.environ.get("FLOWKIT_SECRET_BOARD_LOGIN_FILE")  # as: file, the absolute path
signature = hmac.new(key.encode(), text.encode(), hashlib.sha256).hexdigest()
json.dump({"result": {"signature": signature, "login": login is not None}}, sys.stdout)
```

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
    operations: [publish]

operations:
  publish:
    description: Sign a decision for the board of the team
    inputs: contracts/decision.yaml
    outputs: contracts/published.yaml
    handler: operations/publish.py
    secrets: [board-key]

secrets:
  board-key: {description: Key of the board with the right to write}
  board-login: {description: Login file of the board, as: file, required: false}
```

Что выбирается у каждой потребности:

- `description` обязателен. Владелец читает его, когда его просят разрешить секрет, так что напишите, какой это ключ и зачем.
- `as` по умолчанию `value`: в переменной сам текст. `file` кладёт в неё путь к сохранённому файлу. Берите `file` для того, что другие программы читают файлом: ключи SSH, JSON, конфигурации.
- `required` по умолчанию `true`: без секрета код не запускается. При `false` переменной просто нет.

Имя переменной — имя потребности заглавными буквами, `-` заменяется на `_`. Называйте потребность по назначению (`board-key`), а не по своей учётной записи в каком-то сервисе.

Каждая объявленная потребность должна где-то использоваться, и `validate` это проверяет:

<!-- run: fails -->
```sh
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: invalid_manifest
  message: No operation or program lists the secret board-login under secrets.
...
```

Внесите её в `secrets` операции. Вносите потребность только там, где код ей пользуется: владелец разрешает её именно этим операциям и программам.

<!-- run -->
```sh
sed -i 's/secrets: \[board-key\]/secrets: [board-key, board-login]/' extensions/decisions/extension.yaml
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit approve --path extensions/decisions
```

<!-- output -->
```
...
Let agents run the operations of this folder as programs on this computer, now and after any change in it:
...
    publish (operations/publish.py): Sign a decision for the board of the team Asks for secrets: board-key, board-login.

Type yes to go on: yes
...
```

Разрешить код и разрешить секрет — два разных согласия человека.

## Без секрета

<!-- run: fails -->
```sh
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id one
```

<!-- output -->
```
error:
  code: secret_missing
  message: 'choices needs the secret board-key for board-key, and no store has it. A person can store and allow it in a terminal with: flowkit set-secret board-key && flowkit allow-secret choices board-key If it is stored under another name, write that name under secrets in instance.yaml.'
...
```

Обработчик не запускался. Агент, получивший эту ошибку, передаёт команду человеку и сам ключ не ищет. `flowkit secrets choices` перечисляет потребности экземпляра, сохранены ли и разрешены ли они и какой командой получить недостающее; значений он не показывает.

## Владелец даёт ключ

Владелец сохраняет секрет и разрешает этому экземпляру им пользоваться. Обе команды — для человека ([как дать расширению ключ](give-secret.md)); здесь значение берётся из файла, а не набирается:

<!-- run -->
```sh
flowkit set-secret board-key --from-file ~/board-key.txt
flowkit allow-secret choices board-key
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id one
```

<!-- output -->
```
...
Give a secret to the code of an extension:
...
  need: board-key: Key of the board with the right to write
  secret: board-key
...
  given as: its text, in FLOWKIT_SECRET_BOARD_KEY
  operations that receive it:
    publish: Sign a decision for the board of the team

Type yes to go on: yes
...
signature: 118b402d256a9fa56de04ecbe4f569c347b9aeb9c47520758a25f83419ff24e5
login: false
```

Вызов прошёл, а файла входа не было без всякой ошибки, потому что он необязательный. Неудачный запрос не записывается, поэтому тот же ключ вызова теперь сработал. Необязательный секрет отсутствует и когда он не сохранён, и когда владелец его не разрешил; обработчик эти случаи не различает:

<!-- run -->
```sh
flowkit set-secret board-login --from-file ~/board-login.json
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id two
flowkit allow-secret choices board-login
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id three
```

<!-- output -->
```
...
replaced: false
signature: 118b402d256a9fa56de04ecbe4f569c347b9aeb9c47520758a25f83419ff24e5
login: false
Give a secret to the code of an extension:
...
  given as: the path of its file, in FLOWKIT_SECRET_BOARD_LOGIN_FILE
...
signature: 118b402d256a9fa56de04ecbe4f569c347b9aeb9c47520758a25f83419ff24e5
login: true
```

Цель достигнута: операция работает с ключом, которого не видели ни расширение, ни агент. Если владелец хранит ключ под другим именем, он пишет это имя под `secrets` в `instance.yaml`, и ваше расширение менять не нужно.

Что FlowKit скрывает, когда разрешение спрашивают заново и где секрета не бывает, сказано в заметке [«Где кончается защита секрета?»](secret-limits-in-extension.md).
