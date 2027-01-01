# Как перевести проект на новую версию расширения?

Установите новую версию на машину (проекты от этого не меняются), а потом выполните `flowkit upgrade <id>` в проекте, в своём терминале. Все экземпляры расширения переходят вместе или не переходит ни один. Если новой версии нужно преобразовать состояние экземпляров, это делает та же команда, и при неудаче хотя бы в одном ничего не записывается.

```mermaid
flowchart TB
    install["install: новая версия на машине"] --> upgrade["upgrade: показ кода и ваш yes"]
    upgrade --> try["Проба для каждого экземпляра:<br/>перенос состояния и проверки"]
    try -->|"всё прошло"| switch["Записаны состояние<br/>и версия в flowkit.yaml"]
    try -->|"хоть один не прошёл"| stop["Ничего не записано,<br/>названы все причины"]
```

Пример: вы владелец проекта. В нём есть экземпляр `reading` расширения `reading-list` 1.0.0, в очереди два текста, а один текст метода заменён местным правилом. В папке `~/reading-list-1.1` лежит версия 1.1.0. Она добавляет в очередь поле `kind`, преобразует старые записи и отказывается от записи без ссылки.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list reading --description "Что прочитать"
cat >> reading/instance.yaml <<'YAML'
skills:
  read:
    replace:
      summary_form: {text: "Пиши краткое изложение на русском."}
YAML
flowkit set reading queue.dds title="DDS" link=https://example.org/dds.pdf status=waiting
flowkit set reading queue.qos title="QoS" status=waiting
cp -r ~/flowkit/examples/extensions/reading-list ~/reading-list-1.1
cd ~/reading-list-1.1
sed -i 's/^version: .*/version: 1.1.0\nmigrate: migrate/' extension.yaml
sed -i 's/^operations:/operations:\n  migrate:\n    description: Give every queue item its kind\n    inputs: contracts\/versions.yaml\n    outputs: contracts\/moved.yaml\n    handler: operations\/migrate.py/' extension.yaml
printf '  kind: {type: string, enum: [paper, page], description: Where it is published}\n' >> contracts/queue-item.yaml
printf -- '- End with what to read next.\n' >> instructions/summary-form.md
printf 'required: [from, to]\nproperties: {from: The version the state has, to: The version it gets}\n' > contracts/versions.yaml
printf 'required: [items]\nproperties: {items: {type: integer, description: How many items got a kind}}\n' > contracts/moved.yaml
cat > operations/migrate.py <<'PY'
import json, sys

queue = json.load(sys.stdin)["state"].get("queue", {})
for name, item in queue.items():
    if "link" not in item:
        sys.exit(f"{name} has no link")
    item["kind"] = "paper" if item["link"].endswith(".pdf") else "page"
json.dump({"result": {"items": len(queue)}, "state": {"queue": queue}}, sys.stdout)
PY
cd ~/wiki && git add -A && git commit -qm before
-->

## Сначала почините сломанные экземпляры

Выполните `flowkit status` и посмотрите на `broken`. Переход останавливается без записи, если экземпляр этого расширения не загружается с новой версией или FlowKit не может определить, к какому расширению относится сломанный экземпляр. Так бывает, когда пропала папка или не читается `instance.yaml`. [Почините](repair-project.md) или отключите такие экземпляры и повторите обновление. Точные условия описаны в [заметке об отказах](../contracts/upgrade-refusals.md#сломанные-экземпляры).

## Установите новую версию

<!-- run -->
```sh
cd ~/wiki
flowkit install ~/reading-list-1.1
flowkit status
```

Вопрос и ответ `install` такие же, как при [первой установке](connect-extension.md). На машине теперь обе версии, а проект по-прежнему работает на той, что названа в `flowkit.yaml`:

<!-- output -->
```
...
extensions:
- id: reading-list
  version: 1.0.0
...
```

## Обновите

<!-- run: fails -->
```sh
flowkit upgrade reading-list
```

`upgrade` показывает старую версию, новую и весь код новой и ждёт вашего `yes`. Потом пробует преобразование. Код вы разрешили при `install`. Версии, которая попала на машину через `sync`, перед преобразованием нужен `flowkit approve <id>@<version>`. Здесь у одной записи нет ссылки:

<!-- output -->
```
error:
  code: upgrade_failed
  message: 'Nothing was changed. reading cannot move to reading-list@1.1.0: The operation ended with the exit code 1.'
  details:
    extension: reading-list
    to: 1.1.0
    instances:
    - instance: reading
      problem:
        code: handler_failed
        message: The operation ended with the exit code 1.
        details:
          exit_code: 1
          stderr: qos has no link
...
```

«Nothing was changed» относится и к `flowkit.yaml`, и ко всем файлам состояния. В `instances` перечислены все экземпляры, которые не могут перейти, каждый со своей причиной, так что вы видите их разом. То, что напечатало расширение, стоит в `stderr`.

Дайте ему то, чего он просит, и запустите команду снова:

<!-- run -->
```sh
flowkit set reading queue.qos link=https://example.org/qos
flowkit upgrade reading-list
```

<!-- output -->
```
...
Switch the instances of an extension in this project to another version; its operation migrate may change their state:
  project: /home/you/wiki
  from: reading-list@1.0.0
  extension: reading-list@1.1.0
  description: Keep a queue of things to read and turn each into a short summary
  digest: <digest>
  operations:
    migrate (operations/migrate.py): Give every queue item its kind
    next (operations/next.py): Return the item that is being read, or start the next waiting one, by priority and then in order
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the works and the queue

Type yes to go on: yes
extension: reading-list
from: 1.0.0
to: 1.1.0
status: upgraded
instances:
- instance: reading
  migrated: true
  result:
    items: 2
replacements_to_review:
- instance: reading
  skill: read
  assembly: summary_form
code_approved: true
```

## Проверьте результат

<!-- run -->
```sh
grep -A4 '^extensions' flowkit.yaml
cat reading/state/queue.yaml
git status --short
```

<!-- output -->
```
extensions:
  reading-list:
    version: 1.1.0
    source: /home/you/reading-list-1.1
    digest: <digest>
dds:
  title: DDS
  link: https://example.org/dds.pdf
  status: waiting
  kind: paper
qos:
  title: QoS
  link: https://example.org/qos
  status: waiting
  kind: page
 M flowkit.yaml
 M reading/state/queue.yaml
```

Цель достигнута: проект называет 1.1.0, в очереди есть новое поле, а git показывает ровно то, что тронуло обновление. Закоммитьте эти файлы вместе, чтобы проект никогда не называл одну версию при состоянии в форме другой. На другой машине `flowkit sync` установит 1.1.0 из записанного источника. Папка вне проекта, как здесь, — это [источник, который есть только на этой машине](open-project-elsewhere.md).

`migrated: true` значит, что в новой версии есть операция, преобразующая состояние. Версии без неё достаточно уметь прочитать состояние как есть. Старая версия для этого на машине не нужна.

## Сверьте то, что вы заменяли

Ваша замена `summary_form` остаётся в `instance.yaml`, как вы её написали, и новый текст расширения в этом экземпляре не появляется. `replacements_to_review` называет каждый заменённый текст, который в новой версии стал другим. Замену покажет `flowkit rules reading`, а новый оригинал — навык, открытый без экземпляра:

<!-- run -->
```sh
flowkit open ext:reading-list.read
```

<!-- output -->
```
...
- short: up to 5 sentences. normal: up to one page. long: one section for each part of the source.
- End with what to read next.
...
```

Перенесите нужное в свой текст или уберите замену. Если у расширения изменились начальные папки, в ответе есть ещё `layout_changes`. Вашу карту никто не меняет: решите сами, создавать ли и описывать эти папки.

Если новая версия не может принять ваш `instance.yaml` (например, он заменяет текст, которого в навыке больше нет), обновление останавливается с `upgrade_failed` и проблемой `invalid_replacement`. Уберите или перенесите замену и обновите снова.

`upgrade` преобразует только состояние, а заметки, карты и местные правила не меняет. Что он записывает, в каком порядке и с какими проверками: [гарантии обновления](../contracts/upgrading-extensions.md). Как расширение объявляет преобразование: [перенос состояния](migrate-state.md). Если новая версия не подошла — [возврат на старую](downgrade-extension.md). Аргументы: [`upgrade`](../reference/commands/extensions.md#upgrade).
