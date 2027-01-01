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
| расширение с версией и источником в `flowkit.yaml` | проект его ещё не объявляет |
| список файлов FlowKit в `.gitattributes` | проект пользуется драйвером слияния FlowKit |

Всё остальное в `flowkit.yaml` остаётся, комментарии тоже. Предложенные папки только описаны в карте: `summaries` появится, когда туда положат первую заметку. Файлы, которые уже были в папке, не регистрируются. С ними помогает разобраться навык из поля `initialize`.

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
