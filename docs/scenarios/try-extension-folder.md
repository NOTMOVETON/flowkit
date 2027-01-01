# Как попробовать расширение из папки, не устанавливая его?

Дайте `connect` папку там, где обычно пишут id: `flowkit connect ./naming names`. Это рабочий режим: FlowKit читает папку такой, какая она есть сейчас, поэтому каждая правка действует сразу, без новой версии и `install`. Папке вне проекта и коду папки, где бы она ни лежала, сначала нужно ваше разрешение: `flowkit approve --path <folder>`.

```mermaid
flowchart TB
    start["connect папки"] --> out{"Папка вне проекта?"}
    out -->|"да"| need["Без разрешения<br/>не читается"]
    out -->|"нет"| code{"Есть код?"}
    code -->|"нет"| works["Работает сразу"]
    code -->|"да"| part["Тексты читаются,<br/>операции не запускаются"]
    need -->|"approve --path"| full["Читается и запускается"]
    part -->|"approve --path"| full
```

Пример: вы владелец проекта и пишете расширение или получили чужое. Хочется увидеть его в деле до установки. Цель достигнута, когда экземпляр работает и агент получает вашу последнюю правку. Берём два расширения из репозитория в `~/flowkit`: `minimal` с одним навыком без кода и `signature` с операцией.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
-->

## Папка без кода внутри проекта

<!-- run -->
```sh
cd ~/wiki
cp -r ~/flowkit/examples/extensions/minimal naming
flowkit validate ./naming
flowkit connect ./naming names
cat flowkit.yaml
```

<!-- output -->
```
valid: true
extension: minimal@1.0.0
description: Name things so that a newcomer understands them
skills:
- name
operations: []
programs: []
...
address: names
path: names
extension: minimal@1.0.0
reconnected: false
working: true
initialize: ext:core.initialize
initialize_from: names
format: 2
description: Личная вики
extensions:
  minimal:
    path: naming
instances:
  - names
```

`validate` проверяет папку и перечисляет, что в ней есть, ничего не подключая. В `flowkit.yaml` у такого расширения вместо `version` и `source` стоит `path`. Аргумент `connect` считается папкой, а не id, когда в нём есть `./` или `/`.

## Правьте и смотрите

<!-- run -->
```sh
sed -i 's/^description: .*/description: Подбор имён/' naming/extension.yaml
flowkit open names
```

<!-- output -->
```
...
# names

Extension: minimal@1.0.0, working folder
Folder: `/home/you/wiki/names`

Подбор имён

## Skills

- `names.name` — Suggest a name for a thing, with the reason and the names that were rejected
...
```

Ничего переустанавливать не пришлось. Правка `extension.yaml`, текста, контракта или обработчика действует со следующей команды. Тексты навыка выдаются целиком при каждом открытии, так что следующий `open` навыка получит вашу правку.

Правка, которая ломает расширение, выключает только его экземпляры и называет ошибку:

<!-- run -->
```sh
echo 'colour: red' >> naming/extension.yaml
flowkit status
sed -i '/^colour:/d' naming/extension.yaml
```

<!-- output -->
```
...
broken:
- address: names
  path: names
  extension: minimal
  reason:
    code: invalid_fields
    message: 'Invalid fields in extension.yaml: unknown colour.'
...
```

Исправьте файл, и экземпляр снова работает, без других действий.

## Папка с кодом

С кодом иначе: операция — это программа, которая работает с вашими правами. Папка внутри проекта подключается, а её операции не запускаются:

<!-- run -->
```sh
cp -r ~/flowkit/examples/extensions/signature sigs
flowkit connect ./sigs signed
```

<!-- output -->
```
...
notices:
- code: code_not_approved
  message: 'The code of signature will not run until a person runs: flowkit approve --path /home/you/wiki/sigs'
```

<!-- run: fails -->
```sh
flowkit call signed sign '{text: "Оплачено"}' --request-id first
```

<!-- output -->
```
error:
  code: code_not_approved
  message: 'The code of signature@1.0.0 is not approved on this machine. A person must review it and run: flowkit approve --path /home/you/wiki/sigs'
...
```

Прочитайте код и разрешите папку в своём терминале:

<!-- run -->
```sh
flowkit approve --path sigs
flowkit disconnect signed
```

<!-- output -->
```
Let agents run the operations of this folder as programs on this computer, now and after any change in it:
  extension: signature@1.0.0
  description: Sign a text with a key, so that a service which has the same key can check where it came from
  folder: /home/you/wiki/sigs
  operations:
    sign (operations/sign.py): Return the HMAC-SHA256 signature of a text Asks for secrets: signing-key.

Type yes to go on: yes
...
```

Вопрос значит ровно то, что сказано. Разрешение для установленного расширения даётся на конкретные файлы, а для рабочей папки — на саму папку. Поэтому **после него тот, кто может писать в эту папку, выбирает, что запустится на вашем компьютере**, и агент тоже. Разрешайте только папку, чьи будущие правки вы готовы запускать не читая. Операции, которой нужен секрет (как этой), нужно ещё [разрешение на секрет](give-secret.md).

## Папка вне проекта

Папку вне проекта FlowKit вообще не читает до разрешения, есть в ней код или нет:

<!-- run: fails -->
```sh
cp -r ~/flowkit/examples/extensions/signature ~/signature
flowkit connect ~/signature signed
```

<!-- output -->
```
error:
  code: path_not_approved
  message: 'The working folder /home/you/signature lies outside the project. A person can approve it with: flowkit approve --path /home/you/signature'
...
```

После `flowkit approve --path ~/signature` тот же `connect` проходит. Одно разрешение покрывает и чтение текстов, и запуск кода. Отозвать его можно так:

<!-- run -->
```sh
flowkit approve --path ~/signature
flowkit connect ~/signature signed
flowkit unapprove --path ~/signature
flowkit status
```

<!-- output -->
```
...
broken:
- address: signed
  path: signed
  extension: signature
  reason:
    code: path_not_approved
    message: 'The working folder /home/you/signature lies outside the project. A person can approve it with: flowkit approve --path /home/you/signature'
...
```

Экземпляр и его файлы остаются: разрешите папку снова или отключите экземпляр.

Потом можно [перейти с папки на установленную версию](switch-folder-and-version.md) и [раздать расширение](publish-extension.md). Что такое рабочий режим и где он кончается: [рабочий режим](../concepts/working-mode.md). Аргументы: [`validate`](../reference/commands/extensions.md#validate), [`approve`](../reference/commands/extensions.md#approve), [`unapprove`](../reference/commands/extensions.md#unapprove).
