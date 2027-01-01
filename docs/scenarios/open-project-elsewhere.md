# Как пользоваться проектом, который пришёл с другой машины?

Клон, новая рабочая копия git (worktree) или скопированная папка приносят заметки, карты, состояние и правила — и ничего из того, что вы разрешали. Посмотрите проект и выполните в его папке `flowkit allow`: до этого агенты не получают из проекта ничего. Потом [верните расширения](restore-project-extensions.md): `flowkit sync`, `flowkit approve <id>` для каждого расширения с кодом и `flowkit setup-git` в свежем клоне.

Вы владелец. Ваша вики лежит в git-репозитории. В ней экземпляр `robotics` на Core и экземпляр `robotics.reading` на расширении `reading-list`. Проект хранит это расширение в своей папке `extensions/reading-list` и установил его по этому относительному пути, так что источник путешествует вместе с репозиторием. Вы клонируете его на машину, где FlowKit [установлен](install-program.md), а из этого проекта ничего не разрешалось. Пример берёт локальный клон на машине без расширения — ведёт он себя так же.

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
cd ~
-->

```mermaid
stateDiagram-v2
    state "Не разрешён" as closed
    state "Разрешён, расширений нет" as allowed
    state "Расширения установлены, код не разрешён" as installed
    state "Всё работает" as ready
    [*] --> closed: клон
    closed --> allowed: flowkit allow
    allowed --> installed: flowkit sync
    installed --> ready: flowkit approve
    ready --> [*]
```

Это путь проекта на новой машине, каждый переход — ваша команда. Уже после `allow` экземпляры без расширений работают.

## Что переехало, а что нет

| В git, поэтому приезжает | Принадлежит старой машине, поэтому не приезжает |
|---|---|
| `flowkit.yaml` с версией, источником и контрольной суммой файлов каждого расширения | разрешение проекта |
| заметки, `map.yaml`, `instance.yaml`, `state/`, `archive/` | установленные расширения и разрешения на их код |
| местные правила и `.gitattributes` | [секреты](../concepts/secret.md) (`.secrets/` git игнорирует) и разрешения ими пользоваться |
| | ваши личные настройки, модель поиска, настройки git для драйвера слияния |
| | `.flowkit/`: что получили сессии, копии для `revert`, поисковый индекс |

Полный перечень: [какие папки и файлы использует FlowKit](../contracts/folders-and-files.md).

## Сначала посмотрите

<!-- run -->
```sh
git clone -q ~/wiki ~/wiki-copy && cd ~/wiki-copy
flowkit status
```

<!-- output -->
```
root: /home/you/wiki-copy
approved: false
hint: 'A person must review this project and run: flowkit allow'
```

`status` неразрешённого проекта говорит только это. Агенту, который просит больше, отказано:

<!-- run: fails -->
```sh
flowkit open
```

<!-- output -->
```
error:
  code: project_not_approved
  message: 'A person must review this project and run: flowkit allow'
  details:
    root: /home/you/wiki-copy
```

Разрешить проект значит позволить агентам читать тексты этой папки и следовать им: правила, заметки, инструкции расширений, на которые она указывает. Прежде чем разрешать, прочтите то, что пришло, — прежде всего `flowkit.yaml`, файлы `instance.yaml` и правила, которые они называют.

## Разрешите проект

<!-- run -->
```sh
flowkit allow
flowkit status
```

Вопрос перечисляет экземпляры и источник каждого расширения:

<!-- output -->
```
Let agents read the texts of this project:
  project: /home/you/wiki-copy
  description: Личная вики
  instances:
    robotics (robotics), core@1.0.0
    robotics.reading (robotics/reading), reading-list
  extensions:
    reading-list@1.0.0 from extensions/reading-list

Type yes to go on: yes
...
broken:
- address: robotics.reading
  path: robotics/reading
  extension: reading-list
  reason:
    code: extension_not_installed
    message: 'reading-list@1.0.0 is not installed on this machine. A person can run: flowkit sync'
...
git_hint: '.gitattributes asks for the merge driver of FlowKit, but git does not know it on this machine, so maps and state would be merged line by line. Run: flowkit setup-git'
...
```

`robotics` уже работает. `robotics.reading` отключён — только он, — пока нет расширения. Как вернуть расширение и настроить git, на который указывает `git_hint`: [расширения на новой машине](restore-project-extensions.md).

## Рабочая копия git (worktree)

У рабочей копии общие с репозиторием настройки git. Поэтому, если вы уже выполнили `flowkit setup-git` в репозитории, драйвер слияния там известен. Разрешение же дано папке, поэтому его спрашивают снова:

<!-- setup
cd ~/wiki-copy && flowkit setup-git
-->

<!-- run -->
```sh
git worktree add -q ~/wiki-tree -b try && cd ~/wiki-tree
flowkit status
git config --get merge.flowkit.driver | cut -d';' -f2 | cut -c2-
```

<!-- output -->
```
root: /home/you/wiki-tree
approved: false
hint: 'A person must review this project and run: flowkit allow'
o=$(flowkit merge-file -- "$@" 2>&1)
```

То же самое, если вы переместили или пересоздали папку проекта: разрешение принадлежит именно этой папке. Изменениям, которые потом приносит `git pull`, новый `allow` не нужен. Если они приносят другую версию расширения, это видно как `extension_not_installed`, и `flowkit sync` её установит. Расширение, которое проект читает [прямо из папки](try-extension-folder.md), после `pull` выполняет новый код без нового вопроса, если эту папку вы уже разрешили.

Аргументы: [`allow`](../reference/commands/project.md#allow).
