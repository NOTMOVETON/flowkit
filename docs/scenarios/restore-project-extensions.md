# Как вернуть расширения проекта на новой машине?

Выполните `flowkit sync`: он установит расширения, которые называет `flowkit.yaml`, из записанных там источников. Установка не разрешает код, поэтому для каждого расширения с кодом выполните `flowkit approve <id>`, а в свежем клоне ещё `flowkit setup-git`. Если источник — папка, которая есть только на другой машине, `sync` откажет и назовёт, что исправить.

Вы владелец. Вы клонировали вики на новую машину и уже [разрешили проект](open-project-elsewhere.md). Экземпляр `robotics` на Core работает, а `robotics.reading` отключён: расширения `reading-list` здесь нет. Проект хранит его в своей папке `extensions/reading-list`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir extensions && cp -r ~/flowkit/examples/extensions/reading-list extensions/
flowkit install extensions/reading-list
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
printf '# DDS\n' > robotics/dds.md
flowkit register robotics dds.md
flowkit setup-git
git add -A && git commit -qm wiki
flowkit uninstall reading-list
git clone -q ~/wiki ~/wiki-copy && cd ~/wiki-copy
flowkit allow
-->

## Установите расширения

<!-- run -->
```sh
flowkit sync
```

<!-- output -->
```
Install the extensions of this project where they are missing; their code stays unapproved:
  project: /home/you/wiki-copy
  extensions:
    reading-list@1.0.0 from extensions/reading-list

Type yes to go on: yes
extensions:
- id: reading-list
  status: installed
  version: 1.0.0
  code_approved: false
```

Установить — не значит разрешить. Экземпляр теперь открывается, но операции расширения не выполняются и его программы не запускаются:

<!-- run: fails -->
```sh
flowkit call robotics.reading next --request-id first
```

<!-- output -->
```
error:
  code: code_not_approved
  message: 'The code of reading-list@1.0.0 is not approved on this machine. A person must review it and run: flowkit approve reading-list@1.0.0'
...
```

## Разрешите код и настройте git

`approve` показывает каждую операцию и программу с секретами, которые она просит. Потом настройте git:

<!-- run -->
```sh
flowkit approve reading-list
flowkit setup-git
flowkit status
git status --short
```

<!-- output -->
```
Let agents run these operations as programs on this computer:
  extension: reading-list@1.0.0
...
  operations:
    next (operations/next.py): Return the item that is being read, or start the next waiting one, by priority and then in order
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the works and the queue

Type yes to go on: yes
...
instances:
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Робототехника
- address: robotics.reading
  path: robotics/reading
  extension: reading-list@1.0.0
  description: Что прочитать по робототехнике
broken: []
extensions:
- id: reading-list
  version: 1.0.0
  source: extensions/reading-list
  code_approved: true
...
```

Цель достигнута: `broken` пуст, у каждого расширения `code_approved: true`, `git_hint` пропал, а `git status` ничего не печатает, потому что файлы проекта всё это не меняло. Если расширению нужны секреты, `status` перечисляет их в `secrets` с командой для каждого: [как дать расширению ключ](give-secret.md). Для смыслового поиска на этой машине надо ещё скачать модель: [как его включить](search-by-meaning.md).

## Когда sync не находит источник

Если расширение ставили из папки, названной не относительно проекта, в `flowkit.yaml` записан абсолютный путь, а он есть только там, где ставили:

```yaml
extensions:
  reading-list:
    version: 1.0.0
    source: /home/anna/reading-list
```

На другой машине `sync` тогда отказывает:

```
error:
  code: sync_failed
  message: 'Could not restore: reading-list. The project names a folder that exists only on one machine for reading-list (/home/anna/reading-list), so sync cannot install it elsewhere. In flowkit.yaml write the folder relative to the project, or a git+<url>.'
  details:
    extensions:
    - id: reading-list
      status: failed
      problem:
        code: source_failed
        message: No extension folder at /home/anna/reading-list.
        details:
          source: /home/anna/reading-list
```

```mermaid
flowchart TB
    sync["flowkit sync"] --> q{"Источник доступен<br/>с этой машины?"}
    q -->|"да"| ok["Расширение установлено"]
    q -->|"нет"| fail["sync_failed<br/>экземпляры расширения отключены"]
    fail --> fix["Исправить source<br/>в flowkit.yaml"]
    fix --> sync
```

Остальное не страдает: другие расширения из списка всё равно восстанавливаются, а экземпляры этого остаются отключёнными, и их файлы не тронуты. Замените `source` в `flowkit.yaml` на адрес, доступный с этой машины, например `git+https://…#folder` или путь относительно проекта, и снова выполните `flowkit sync`. Версия остаётся прежней; источник с другой версией или с другими файлами, чем записал проект, получает отказ `source_mismatch`. На машине, где проект создавали, `flowkit status` предупреждает о таком пути в `source_hint`: исправьте его там до того, как делиться проектом.

Если у расширения в `status` есть `source_warning`, исправьте запись `source` в `flowkit.yaml`. Удалите часть с именем или токеном перед хостом HTTPS, настройте помощник учётных данных git и повторите `sync`. [Правила адреса источника](../contracts/extension-sources.md#виды-источников).

Аргументы: [`sync`](../reference/commands/project.md#sync), [`approve`](../reference/commands/extensions.md#approve), [`setup-git`](../reference/commands/state.md#setup-git).
