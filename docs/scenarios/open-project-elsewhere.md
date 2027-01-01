# Как пользоваться проектом, который пришёл с другой машины?

В папке клона выполните `flowkit setup --check`. Посмотрите, чего не хватает, и запустите `flowkit setup`. После вашего `yes` FlowKit разрешит чтение проекта агентам, восстановит объявленные версии расширений и настроит git, если это нужно. В ответе будут отдельные команды для разрешений, которые ещё предстоит выдать.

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

## Проверьте и настройте клон

<!-- run -->
```sh
flowkit setup --check
```

<!-- output -->
```
root: /home/you/wiki-copy
check: true
allow: needed
extensions:
- id: reading-list
  status: needed
  version: 1.0.0
  source: extensions/reading-list
  command: flowkit sync
git:
  status: needed
  command: flowkit setup-git
...
```

FlowKit показывает три недостающих шага. Агент по-прежнему не имеет доступа к проекту. После просмотра файлов выполните команду без `--check` и ответьте `yes` на вопрос:

<!-- run -->
```sh
flowkit setup
```

<!-- output -->
```
Set up this FlowKit project:
  project: /home/you/wiki-copy
  description: Личная вики
  allow: let agents read the texts of this project
  sync: restore the listed versions without approving their code
  git: check and set up FlowKit's merge driver and ignore its local folder
  instances:
    robotics (robotics), core@1.0.0
    robotics.reading (robotics/reading), reading-list
  extensions:
    reading-list@1.0.0 from extensions/reading-list (restore)

Type yes to go on: yes
root: /home/you/wiki-copy
check: false
allow: approved
extensions:
- id: reading-list
  status: installed
  version: 1.0.0
  code_approved: false
  command: flowkit approve reading-list@1.0.0
git:
  status: configured
broken: []
...
```

Оба экземпляра открываются. Если вам нужны операции `reading-list`, прочтите код этой версии и выполните команду из `extensions`. Если расширение требует секреты, команда для каждого появится в `secrets`.

<!-- run -->
```sh
flowkit approve reading-list@1.0.0
flowkit setup --check
```

<!-- output -->
```
...
check: true
allow: allowed
extensions:
- id: reading-list
  status: present
  version: 1.0.0
  code_approved: true
git:
  status: ready
broken: []
...
```

Клон готов. Если источник недоступен, `setup` ответит `setup_failed`, а в `details` покажет удачные шаги и причину отказа. Исправьте указанный источник и снова запустите `flowkit setup`. Уже выданное разрешение проекта и восстановленные версии сохраняются. Как исправить источник, описано в [сценарии восстановления расширений](restore-project-extensions.md#когда-sync-не-находит-источник).

## Рабочая копия git (worktree)

У рабочей копии общие с репозиторием настройки git. Поэтому, если вы уже выполнили `flowkit setup-git` в репозитории, драйвер слияния там известен. Разрешение же дано папке, поэтому его спрашивают снова:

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

[Гарантии подготовки проекта](../contracts/project-setup.md) и [аргументы `setup`](../reference/commands/project.md#setup).
