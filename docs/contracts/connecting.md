# Что меняет connect и чего он не трогает никогда?

`connect` превращает папку проекта в экземпляр: добавляет несколько файлов FlowKit там, где их нет, и запись в `flowkit.yaml`. Он не меняет, не переносит и не удаляет ни одну заметку и ни один другой файл, который был в папке раньше. Отклонённое подключение не оставляет следов. Обратная команда описана в [отключении](disconnecting.md), ответ и отказы — в [отдельной заметке](connect-answer.md).

`connect` и `disconnect` может вызывать агент; тексты Core велят сначала спросить владельца. Обеим нужен разрешённый проект. Обе берут блокировку проекта, поэтому две такие команды одновременно не идут.

## Что нужно connect

`flowkit connect <extension> <folder> [--name <name>] [--description <text>]`

| Аргумент | Что принимается |
|---|---|
| `extension` | `core`; идентификатор; `<id>@<version>`; или путь к папке в [рабочем режиме](../concepts/working-mode.md) от корня проекта, например `./my-extension` |
| `folder` | путь от корня проекта; недостающая папка создаётся. `.` — сам проект |
| `name` | последняя часть адреса; без него берётся имя папки, а для `.` идентификатор расширения |
| `description` | одна строка, которую показывают списки |

Идентификатор без версии значит версию, уже объявленную в проекте, а если её нет — самую новую из установленных. У папки в рабочем режиме нет закреплённой версии, и она не копируется: каждая команда читает её такой, какая она сейчас. Все экземпляры расширения в проекте делят одну версию. Расширение должно быть установлено. Разрешать его код не нужно, потому что подключение ничего не запускает.

## Что connect записывает

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect core robotics >/dev/null
mkdir -p robotics/reading/sources
echo "# DDS" > robotics/reading/sources/dds.md
-->
<!-- run -->
```sh
flowkit connect reading-list robotics/reading --description "Что прочитать о роботах"
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
extension: reading-list@1.0.0
reconnected: false
initialize: robotics.reading.initialize
notices:
- code: existing_content
  message: The folder already had files. Nothing was moved; describe its folders and notes in the map.
```

<!-- run -->
```sh
cat flowkit.yaml robotics/reading/instance.yaml robotics/reading/map.yaml
ls robotics/reading
```

<!-- output -->
```
format: 2
description: Личная вики
instances:
  - robotics
  - robotics/reading
extensions:
  reading-list:
    version: 1.0.0
    source: /home/you/flowkit/examples/extensions/reading-list
    digest: <digest>
format: 1
extension: reading-list
description: Что прочитать о роботах
format: 1
folders:
  sources:
    about: Texts that were read, one note for each
  summaries:
    about: Summaries, one for each source and question
files: {}
instance.yaml
map.yaml
sources
state
```

| Что пишется | Только если |
|---|---|
| `instance.yaml` в папке | его ещё нет |
| `map.yaml` в папке: папки, которые предлагает расширение, без заметок | его ещё нет |
| папка для состояния | у расширения есть состояние |
| экземпляр в `flowkit.yaml` | всегда; это пишется последним |
| расширение в `flowkit.yaml`: рабочая папка или версия с источником и [контрольной суммой](flowkit-yaml-extensions.md#source-и-digest) | проект его ещё не объявляет |
| список файлов FlowKit в `.gitattributes` | проект пользуется драйвером слияния FlowKit |

Всё остальное в `flowkit.yaml` остаётся, комментарии тоже. Предложенные папки только описаны в карте: `summaries` появится, когда туда положат первую заметку. Файлы, которые уже были в папке, не регистрируются. С ними помогает разобраться навык из поля `initialize`.

## Подключение перенесённой папки

По пути папки экземпляра машина хранит [привязки сессий](binding-lifetime.md), ещё не доставленные события, [отметки о правках извне](outside-edits.md), [уведомления](notice-lifetime.md), результаты [правил на изменение](change-rules.md) и [поля состояния, которые уже видела сессия](field-changed.md). Когда FlowKit узнаёт перенесённую папку, эти записи и сведения о том, у кого открыта работа, следуют за экземпляром.

Прежнюю папку ищут среди запомненных экземпляров того же расширения, у которых по старому пути больше нет `instance.yaml`. FlowKit сначала сверяет признаки папки и её `instance.yaml` в файловой системе. На том же томе так можно узнать даже экземпляр без заметок или с изменённой картой. Признаки файла меняются при его перезаписи, в том числе при подключении с новой версией описания через `--description`.

Если по признакам файловой системы совпадений нет, FlowKit сверяет имена и контрольные суммы зарегистрированных текстов заметок. Для этого нужна хотя бы одна заметка. После записи передачи машина сразу сверяет с картами запомненные списки и у отправившего, и у принявшего экземпляра. Это действует и при подключении или отключении вложенного экземпляра, когда команда передаёт заметки.

Для переноса памяти должен подойти ровно один прежний путь. Копия рядом с оригиналом ведёт себя как самостоятельный экземпляр. Если по новому пути уже была известна та же папка или тот же набор заметок, одно изменение адреса переноса памяти не вызывает. Если перенос не узнан, заведите нужные привязки заново; следующий `set` может ответить [`field_changed`](field-changed.md).

FlowKit проверяет папку при подключении, при проверке экземпляра через `open` или `check` и при работе с ним через `register`, `accept`, `revert` и `follow`.

Те же команды узнают папку, путь к которой поправили в `flowkit.yaml` руками или получили исправленным через `git pull`. Пока первая из них не выполнится, уведомления там не показываются, а привязанные сессии ничего не слышат.

Если `connect` узнал папку, у которой сменился адрес, и старый адрес свободен, `addresses_changed` называет оба адреса, а `stale_references` считает ссылки для [`relink`](relink.md). Выполняйте его и при счёте 0, если у заметки есть незарегистрированная правка: `relink` переносит копии, нужные для `revert`.

Запущенные программы и [разрешения на секреты](secret-grants.md) остаются связаны с прежним запуском или прежним путём. Для нового пути действуют обычные [проверки подключений и разрешений](paths.md). Почему переносятся именно отметки сессий, описано в [решении о переносе папки](../decisions/moved-instance-memory.md).

## Повторное подключение папки

Если в папке есть `instance.yaml`, он берётся как есть, со всеми местными правилами, картой и состоянием. Заменяется только то, что задано в `--description`. Поля `notices` в таком ответе нет, даже про неразрешённый код: текущее положение покажут `flowkit status` и `flowkit extensions`. Так отключённый экземпляр возвращается целиком:

<!-- setup
flowkit register robotics.reading . >/dev/null
flowkit disconnect robotics.reading >/dev/null
-->
<!-- run -->
```sh
flowkit connect reading-list robotics/reading
flowkit map robotics.reading
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
extension: reading-list@1.0.0
reconnected: true
initialize: robotics.reading.initialize
instance: robotics.reading
...
files:
- path: sources/dds.md
  id: dds
  type: note
  edition: 1
```

Какому расширению принадлежит папка, решает этот файл. Другое расширение отклоняется, потому что карта, состояние и правила делались для первого:

<!-- run: fails -->
```sh
flowkit disconnect robotics >/dev/null
flowkit connect reading-list robotics
```

<!-- output -->
```
error:
  code: extension_mismatch
  message: robotics is an instance of core, not reading-list.
  details:
    path: robotics
    expected: reading-list
    actual: core
```

## Что не гарантируется

`connect` не заглядывает в файлы, которые находит. Какие из них заметки и какого типа, решается при регистрации.
