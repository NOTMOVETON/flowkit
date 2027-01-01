# Как раздать расширение другим?

Положите папку в git-репозиторий, ставьте тег на каждый выпуск и давайте людям команду установки с тегом: `flowkit install git+<url>@<tag>#<folder>`. Для каждого следующего выпуска [поднимайте `version`](release-new-version.md). Тот, кто устанавливает, видит ваши операции, программы и секреты и разрешает ровно это содержимое. Его проекты остаются на этой версии, пока он не обновит.

```mermaid
sequenceDiagram
    participant author as Автор
    participant git as Репозиторий
    participant user as Другой человек
    participant colleague as Коллега
    author->>git: коммит и тег выпуска
    user->>git: install git+url с тегом
    user->>user: соглашается с install и подключает
    user->>colleague: проект с flowkit.yaml
    colleague->>git: sync берёт записанный источник
    colleague->>colleague: approve разрешает код
```

На схеме видно, что от автора к людям расширение идёт через репозиторий, а разрешение на код каждый даёт у себя.

Пример: у автора есть git-репозиторий `~/methods` с папкой `decisions`: один навык и одна операция `count`. Расширение уже [проверено](test-extension.md).

<!-- setup
mkdir ~/methods && cd ~/methods && git init -q
mkdir -p decisions/instructions decisions/operations decisions/contracts
printf '# Decide\n\nCompare the options and recommend one.\n' > decisions/instructions/decide.md
printf 'properties: {}\n' > decisions/contracts/nothing.yaml
printf 'required: [count]\nproperties: {count: {type: integer, description: Open questions}}\n' > decisions/contracts/count.yaml
printf 'import json, sys\njson.dump({"result": {"count": 0}}, sys.stdout)\n' > decisions/operations/count.py
cat > decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
requires: {core: ">=1.0"}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md

operations:
  count:
    description: Count the open questions
    inputs: contracts/nothing.yaml
    outputs: contracts/count.yaml
    handler: operations/count.py
Y
-->

## Выпуск

<!-- run -->
```sh
cd ~/methods
flowkit validate decisions
git add decisions && git commit -qm "decisions 1.0.0" && git tag v1.0.0
```

<!-- output -->
```
valid: true
extension: decisions@1.0.0
...
```

Отправьте коммит и тег на сервер, доступный остальным, и дайте им команду:

```sh
flowkit install git+https://example.org/methods.git@v1.0.0#decisions
```

После `git+` идёт адрес со схемой `https`, `http`, `ssh`, `git` или `file`, затем `@` с тегом, веткой или полным хешем коммита, затем `#<папка в репозитории>`, если расширение лежит не в корне. Для закрытого репозитория сначала настройте доступ в git на каждой машине. В команде установки для HTTPS оставьте только адрес хоста и репозитория. При `unsupported_source` проверьте, нет ли перед хостом имени или токена либо после пути запроса. Для SSH подходит адрес вида `git+ssh://git@example.org/methods.git@v1.0.0#decisions`. [Правила адреса источника](../contracts/extension-sources.md#виды-источников).

`requires: {core: ">=1.0"}` говорит, какой Core нужен расширению. FlowKit с другим откажется его устанавливать с `core_incompatible`.

Люди получают то, что лежит в папке. Скрытые файлы, `__pycache__` и `node_modules` не берутся, символическая ссылка отклоняется. Поэтому не держите там ключи и личные данные и добавьте README: для чего метод, какие секреты и внешние инструменты нужны и какая лицензия.

## Что делает другой человек

Папка тоже источник: она копируется такой, какая есть. Команда, которая держит расширение в репозитории проекта, ставит его оттуда, и дальше в примере так, с копией в `vendor/`:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir vendor && cp -r ~/methods/decisions vendor/
flowkit install ./vendor/decisions
flowkit connect decisions choices --description "Решения по роботу"
```

<!-- output -->
```
...
Install this extension for all your projects and let agents run its code on this computer:
  extension: decisions@1.0.0
  description: Prepare decisions and record them with their reasons
  source: /home/you/wiki/vendor/decisions
  digest: <digest>
  operations:
    count (operations/count.py): Count the open questions

Type yes to go on: yes
extension: decisions@1.0.0
...
address: choices
...
```

Это всё, что человеку показывают: имена, файлы обработчиков и описания, но не сам код. Операции будут работать как программы этого человека, так что скажите, где прочитать код. Для git-адреса в строке `source:` стоит адрес ([установка и подключение](connect-extension.md)).

## Коллега клонирует проект

Проект записывает в `flowkit.yaml` версию, источник и контрольную сумму файлов расширения.

<!-- run -->
```sh
cd ~/wiki
grep -A3 '^  decisions' flowkit.yaml
git add -A && git commit -qm "Project"
```

<!-- output -->
```
  decisions:
    version: 1.0.0
    source: vendor/decisions
    digest: <digest>
```

При установке из git записывается адрес, например `git+https://example.org/methods.git@v1.0.0#decisions`. Контрольная сумма позволяет `sync` получить те же файлы под этим номером версии. На другом компьютере человек восстанавливает записанное:

<!-- run -->
```sh
export FLOWKIT_HOME=$(mktemp -d)   # изображает компьютер коллеги
git clone -q ~/wiki ~/colleague && cd ~/colleague
flowkit allow
flowkit sync
flowkit approve decisions
```

<!-- output -->
```
...
Install the extensions of this project where they are missing; their code stays unapproved:
...
extensions:
- id: decisions
  status: installed
  version: 1.0.0
  code_approved: false
Let agents run the code of this extension on this computer:
  extension: decisions@1.0.0
...
approved: true
...
```

`sync` устанавливает, но ничего не разрешает, поэтому код коллега разрешает отдельно. Всё это работает, только если записанный источник доступен с того компьютера: git-адрес или папка, записанная относительно проекта, как здесь `vendor/decisions`. Папка вне проекта, которая есть только у вас, недоступна.

Дальше — [выпуск следующей версии](release-new-version.md). Что установка проверяет и гарантирует: [установка расширения](../contracts/installing-extensions.md).

## Примеры, которые стоит прочитать

| Расширение | Что показывает |
|---|---|
| [`minimal`](../../examples/extensions/minimal/extension.yaml) | Файл расширения и одна инструкция |
| [`reading-list`](../../examples/extensions/reading-list/extension.yaml) | Постановка с системными полями и настройкой, навык `frame`, типы заметок с шаблонами, связь, подсказка при изменении, начальные папки, работы и очередь, операция, программа, навык `initialize` |
| [`signature`](../../examples/extensions/signature/extension.yaml) | Операция с секретом |
| [`authoring`](../../flowkit/extensions/authoring/README.md) | Навыки создания и проверки расширений, справка о формате и [разбор замечаний](feedback-fix.md) |
