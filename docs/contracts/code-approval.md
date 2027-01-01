# Когда нужно разрешать код расширения и когда разрешение пропадает?

Код — это операции расширения (и те, что запускает правило на изменение) и его программы. Разрешение на установленное расширение привязано к версии и к контрольной сумме всех его файлов: любое изменение его отменяет. Разрешение на рабочую папку привязано к самой папке и правок не замечает. Расширению без операций и программ разрешать нечего: у него `code_approved` равно `true`, как и у расширений, что идут вместе с FlowKit.

Все виды разрешений перечислены в [контракте о разрешениях](approvals.md).

```mermaid
stateDiagram-v2
    state "Не разрешён" as none
    state "Разрешён" as ok
    [*] --> none: flowkit sync
    [*] --> ok: flowkit install
    none --> ok: flowkit approve
    ok --> none: файл изменён или unapprove
```

Схема про установленное расширение. Рабочая папка после `approve --path` остаётся разрешённой при любых правках.

## Установленное расширение

Как считается контрольная сумма, сказано в заметке [про установку расширений](installing-extensions.md). Две версии требуют двух разрешений. Изменение любого файла установленной копии, даже инструкции, отменяет разрешение:

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect reading-list reading >/dev/null
-->
<!-- run -->
```sh
echo "# edited" >> "$FLOWKIT_HOME/data/extensions/reading-list/1.0.0/operations/next.py"
flowkit extensions
```

<!-- output -->
```
core: core@1.0.0
installed:
- extension: reading-list@1.0.0
...
  code_approved: false
  modified: true
...
```

<!-- run: fails -->
```sh
flowkit call reading next --request-id monday-1
```

<!-- output -->
```
error:
  code: code_not_approved
  message: 'The code of reading-list@1.0.0 is not approved on this machine. A person must review it and run: flowkit approve reading-list@1.0.0'
  details:
    extension: reading-list@1.0.0
    command: flowkit approve reading-list@1.0.0
```

Отказ приходит до запуска операции: ничего не выполнялось, состояние прежнее, и тот же вызов можно повторить, когда код разрешат. Повторный вызов с уже сохранённым результатом тоже отклоняется, пока код не разрешён.

Пути назад два. `flowkit install` с исходным источником восстанавливает файлы и разрешает их. `flowkit approve` принимает файлы как есть; перед вопросом показывает контрольную сумму и каждую операцию с её файлом.

<!-- run -->
```sh
flowkit approve reading-list
```

<!-- output -->
```
Let agents run these operations as programs on this computer:
  extension: reading-list@1.0.0
  description: Keep a queue of things to read and turn each into a short summary
  digest: <digest>
  operations:
    next (operations/next.py): Return the item that is being read, or start the next waiting one, by priority and then in order
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the works and the queue

Type yes to go on: yes
extension: reading-list@1.0.0
digest: <digest>
approved: true
approved_operations:
- name: next
...
```

`flowkit sync` ставит то, что объявил проект, но код не разрешает. Его ответ называет расширения с `code_approved: false`, и человек разрешает каждое. Программам нужно то же разрешение, но агенту запускать их оно не даёт: программу запускает человек или включённая им служба.

`approve` и `unapprove` отказывают и ничего не меняют:

| Код | Когда |
|---|---|
| `invalid_request` | не указаны ни расширение, ни `--path`, или указаны оба |
| `extension_not_installed` | названное расширение или версия не установлены |
| `version_required` | установлено несколько версий, а версия не названа; пишите `<extension>@<version>` |

## Рабочая папка

Расширение, которым пользуются [прямо из папки](../concepts/working-mode.md), меняется, пока его пишут, и контрольная сумма отменяла бы разрешение на каждой правке. Поэтому `flowkit approve --path <folder>` разрешает саму папку: путь, устройство и inode. Вопрос так и говорит, что разрешение действует сейчас и после любых изменений в ней.

<!-- setup
flowkit disconnect reading >/dev/null
cp -r ~/flowkit/examples/extensions/reading-list tools
flowkit connect ./tools reading >/dev/null
flowkit approve --path tools >/dev/null
-->
<!-- run -->
```sh
echo "# edited" >> tools/operations/next.py
flowkit status
```

<!-- output -->
```
...
extensions:
- id: reading-list
  working: true
  path: tools
  version: 1.0.0
  code_approved: true
...
```

Это широкое разрешение: кто может писать в папку, в том числе агент, тот решает, что будет выполняться. Когда расширение готово, отзовите его командой `flowkit unapprove --path <folder>` и установите расширение.

Разрешение принадлежит папке, а не проекту. Если папка лежит вне проекта, оно же позволяет любому проекту пользователя читать расширение оттуда, `allow-path` для этого не нужен.
