# Как установить расширение и подключить его к папке?

В разрешённом проекте выполните в своём терминале `flowkit install <source> --connect <folder>`. Вы один раз увидите, чей код разрешаете и куда подключаете расширение. Если версию уже установили, можно поручить агенту только подключение командой `flowkit connect <id> <folder>`.

```mermaid
flowchart LR
    src["Источник:<br/>папка, git или bundled"] -->|"install: человек"| store["Хранилище расширений<br/>на вашей машине"]
    store -->|"connect: человек или агент"| inst["Экземпляр<br/>в папке проекта"]
```

Пример: вы владелец проекта. В нём есть экземпляр `robotics`, и внутри него нужна очередь того, что прочитать. Такую очередь ведёт пример расширения `reading-list` из репозитория FlowKit, склонированного в `~/flowkit`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
-->

## Посмотрите, что есть

<!-- run -->
```sh
cd ~/wiki
flowkit extensions
```

<!-- output -->
```
core: core@1.0.0
installed: []
available:
- extension: authoring@1.1.0
...
  install: flowkit install bundled:authoring
  kind: bundled
project: []
core_source:
  extension: core@1.0.0
  kind: bundled
```

`core` есть всегда. `installed` — то, что установлено на машине, `available` — то, что идёт вместе с FlowKit и ещё не установлено, `project` — то, чем пользуется этот проект. Подключение неустановленного расширения ничего не меняет:

<!-- run: fails -->
```sh
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
```

<!-- output -->
```
error:
  code: extension_not_installed
  message: 'reading-list is not installed. A person can run: flowkit install <source>, where the source is its folder or git+<url>.'
  details:
    extension: reading-list
    command: flowkit install <source>
    installed: []
```

Агент, получивший такую ошибку, называет вам команду и ждёт.

## Установите и подключите

Источник бывает трёх видов:

| Источник | Что это значит |
|---|---|
| папка, например `~/flowkit/examples/extensions/reading-list` | файлы этой папки, какими они есть сейчас |
| `git+<url>[@ref][#folder]` | репозиторий на ветке или теге либо папка в нём |
| `bundled:<id>` | расширение из поставки FlowKit |

<!-- run -->
```sh
flowkit install ~/flowkit/examples/extensions/reading-list --connect robotics/reading --description "Что прочитать по робототехнике"
```

<!-- output -->
```
Install for all projects, approve the code for agents and connect this project folder:
  extension: reading-list@1.0.0
  description: Keep a queue of things to read and turn each into a short summary
  source: /home/you/flowkit/examples/extensions/reading-list
  digest: <digest>
  project: /home/you/wiki
  folder: robotics/reading
  instance_description: Что прочитать по робототехнике
  operations:
    next (operations/next.py): Return the item that is being read, or start the next waiting one, by priority and then in order
  programs:
    board (python3 programs/board.py): A page in the browser with the works and the queue

Type yes to go on: yes
extension: reading-list@1.0.0
description: Keep a queue of things to read and turn each into a short summary
status: installed
...
connection:
  address: robotics.reading
  path: robotics/reading
  extension: reading-list@1.0.0
  reconnected: false
  initialize: robotics.reading.initialize
```

Прочитайте вопрос, прежде чем отвечать. Операции и программы — это код, который будет работать на вашем компьютере с вашими правами. У расширения без кода на их месте стоит `none`, но его тексты всё равно инструкции, которым будут следовать агенты. Контрольная сумма посчитана ровно по тем файлам, которые будут установлены. FlowKit хранит свою копию, поэтому поздние правки в папке-источнике ничего не меняют, пока вы не установите расширение заново.

Если подключение не удалось, посмотрите `error.details.installation`. При `status: installed` копия уже на машине. Исправьте причину ошибки и повторите ту же команду. Если папка уже подключена с теми же параметрами, вы увидите `connection.status: unchanged`.

## Проверьте папку

Теперь в папке лежит то, чем владеет экземпляр. Начальные папки расширения записаны в новую карту вместе с описаниями:

<!-- run -->
```sh
ls robotics/reading
cat robotics/reading/map.yaml
cat flowkit.yaml
```

<!-- output -->
```
instance.yaml
map.yaml
state
format: 1
folders:
  sources:
    about: Texts that were read, one note for each
  summaries:
    about: Summaries, one for each source and question
files: {}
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
```

Адрес `robotics.reading` получился потому, что папка лежит внутри экземпляра `robotics`: это [вложенный экземпляр](../concepts/nested-instance.md). `--name` задаёт другую последнюю часть адреса.

`initialize` называет навык, который знакомится с новым экземпляром. Скажите агенту «познакомься с robotics.reading» или откройте адрес сами и посмотрите его текст. Расширения без такого навыка отвечают `ext:core.initialize` и `initialize_from`.

## Проверьте результат

<!-- run -->
```sh
flowkit extensions
```

<!-- output -->
```
core: core@1.0.0
installed:
- extension: reading-list@1.0.0
  source: /home/you/flowkit/examples/extensions/reading-list
  description: Keep a queue of things to read and turn each into a short summary
  skills:
  - frame
  - read
  - initialize
  code_approved: true
  kind: folder
...
project:
- id: reading-list
  version: 1.0.0
  source: /home/you/flowkit/examples/extensions/reading-list
  code_approved: true
  extension: reading-list@1.0.0
  kind: folder
  portable: false
```

Цель достигнута, если в `project` стоит расширение с `code_approved: true`, а `flowkit status` показывает `robotics.reading` и пустой `broken`.

`portable: false` значит, что `flowkit.yaml` называет папку, которая есть только на вашей машине. Тогда `status` добавляет `source_hint`. Относительно проекта записывается папка, которая лежит внутри проекта или которую вы дали `install` относительным путём. Иначе записывается абсолютный путь. Прежде чем отдавать проект другим, установите расширение из git или положите его внутрь проекта: [перенос на другую машину](open-project-elsewhere.md).

В `flowkit.yaml` у каждого расширения одна версия на весь проект. Про это и про удаление расширения — [в заметке о версиях](installed-versions.md). Расширение, которое вы ещё пишете, можно [подключить прямо из папки](try-extension-folder.md), без установки. Что именно проверяют, записывают и отклоняют команды: [установка](../contracts/installing-extensions.md) и [подключение](../contracts/connecting.md). Аргументы: [`install`](../reference/commands/extensions.md#install), [`connect`](../reference/commands/extensions.md#connect), [`extensions`](../reference/commands/extensions.md#extensions).
