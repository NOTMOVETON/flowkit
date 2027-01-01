# Как создать проект?

Выполните `flowkit init` в папке проекта, в своём терминале, а потом подключите по экземпляру на каждое дело, о котором хотите хранить заметки и работы. `init` создаёт `flowkit.yaml` и разрешает проект на этой машине; `connect` создаёт папку или берёт существующую и ничего в ней не переносит и не перезаписывает. Core есть всегда, поэтому с ним две команды дают вам работающую вики.

Вы владелец проекта. Вам нужна вики с разделом о робототехнике, чтобы агенты читали и писали в неё. Программа [установлена](install-program.md), папки `~/wiki` ещё нет.

```mermaid
flowchart TB
    init["init"] --> file["flowkit.yaml<br/>описание, экземпляры,<br/>расширения"]
    init --> allow["Разрешение проекта<br/>только на этой машине"]
    connect["connect"] --> inst["Папка экземпляра<br/>instance.yaml, map.yaml, state/"]
    connect --> file
```

`init` делает из папки проект и разрешает его, `connect` заводит в нём экземпляры.

## Создайте проект

В терминале:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики" --agents-file
```

Команда показывает, что собирается сделать, и продолжает, только когда вы напечатаете `yes`:

<!-- output -->
```
Create a FlowKit project and let agents read its texts:
  project: /home/you/wiki
  description: Личная вики
  git: FlowKit will merge its own files: .gitattributes and the local git configuration name its driver
  rules files: a line about FlowKit is added to AGENTS.md

Type yes to go on: yes
root: /home/you/wiki
approved: true
gitignore_updated: true
git:
  merge_driver: flowkit merge-file -- %O %A %B %P
  attributes: /home/you/wiki/.gitattributes
agents_files_updated:
- AGENTS.md
```

Что произошло:

- `flowkit.yaml` — файл, который делает папку проектом. Сейчас в нём описание, позже появятся экземпляры и расширения: [что можно писать в flowkit.yaml](../contracts/flowkit-yaml.md).
- Проект разрешён для вас на этой машине. В сам проект разрешение не записывается: [что разрешает человек](../contracts/project-approval.md).
- В git-репозитории `.flowkit/` (локальные данные этой машины) попала в `.gitignore`, а git теперь сливает файлы FlowKit по записям и полям: [слияние](../contracts/merging.md).
- `--agents-file` добавил в `AGENTS.md` строку, которая приводит к FlowKit агента без плагина. Если плагин есть у всех ваших агентов, параметр не нужен: [работа без плагина](work-without-plugin.md).

`--description` необязателен. Это одна строка, которую агенты видят, открывая проект.

## Подключите первые экземпляры

Экземпляр — это папка проекта, к которой применено одно расширение, со своими заметками, картой, состоянием и местными правилами. Core тоже расширение, и для заметок и работ его хватает.

<!-- run -->
```sh
flowkit connect core . --name wiki --description "Общие заметки"
flowkit connect core robotics --description "Робототехника"
```

<!-- output -->
```
address: wiki
path: .
extension: core@1.0.0
reconnected: false
initialize: wiki.initialize
address: robotics
path: robotics
extension: core@1.0.0
reconnected: false
initialize: robotics.initialize
```

Первая команда сделала экземпляром корневую папку. Своего имени папки у неё нет, поэтому имя даёт `--name`; без него экземпляр назывался бы по расширению, `core`. Вторая создала `robotics/` с `instance.yaml`, `map.yaml` и папкой `state/`. `initialize` называет навык, которым агент знакомится с новым экземпляром.

Корень подключать не обязательно. Экземпляры могут быть только в папках, а папке нужно быть экземпляром, лишь когда ей нужны свои правила, состояние или метод: [когда папка становится экземпляром](../concepts/nested-instance.md). `connect` меняет те файлы, которые после вашего согласия может менять и агент, поэтому выполнить его можно попросить агента. Если в папке уже лежат ваши файлы, прочтите, [как подключить такую папку](connect-existing-folder.md).

## Проверьте результат

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
root: /home/you/wiki
approved: true
description: Личная вики
core: core@1.0.0
instances:
- address: wiki
  path: .
  extension: core@1.0.0
  description: Общие заметки
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Робототехника
broken: []
extensions: []
counts:
  instances: 2
  broken: 0
  notices: 0
```

Цель достигнута, когда `approved` равно `true`, каждая подключённая папка стоит в `instances`, а `broken` пуст. `extensions` перечисляет то, что вы установили и используете; Core там не указывается.

Теперь запустите агента в `~/wiki`. С плагином сессия начнётся с вводного текста проекта, где названы `wiki` и `robotics`; без плагина агент сам выполнит `flowkit open`. Дальше просите своими словами: [как проходит сессия](work-session.md).

## Что может не получиться

Агент не может создать проект за вас. `init`, который запустил агент или у которого ввод или вывод перенаправлены, отказывает и ничего не пишет:

```
error:
  code: human_required
  message: 'Only a person can run init, in an interactive terminal: flowkit init --description ''Личная вики'''
  details:
    command: init
```

На любой ответ, кроме `yes`, команда отвечает `not_confirmed`, и тоже ничего не меняется.

В папке, которая уже проект, `init` задаёт свой вопрос и после ответа отказывает:

<!-- run: fails -->
```sh
flowkit init
```

<!-- output -->
```
error:
  code: already_initialized
  message: 'flowkit.yaml already exists here. To approve it, run: flowkit allow'
...
```

`init` работает с текущей папкой и не смотрит выше, поэтому в подпапке проекта он создаст второй проект внутри первого. Заметок друг друга они не видят: [что решает граница проекта](../concepts/project.md). Запускайте его в корне.

Папка подключается один раз:

<!-- run: fails -->
```sh
flowkit connect core robotics
```

<!-- output -->
```
error:
  code: already_connected
  message: robotics is already connected.
  details:
    path: robotics
```

Остальные отказы `connect` тоже ничего не меняют; они перечислены в заметке [о том, что меняет connect](../contracts/connect-answer.md). Чтобы применить к папке свой или чужой метод, [сначала установите его расширение](connect-extension.md).

Вне git-репозитория `init` пропускает два шага про git. Если позже вы сделаете `git init`, один раз выполните `flowkit setup-git` и сами добавьте в `.gitignore` строку `.flowkit/`: `setup-git` этого не делает. Аргументы команд: [`init`](../reference/commands/project.md#init), [`connect`](../reference/commands/extensions.md#connect).
