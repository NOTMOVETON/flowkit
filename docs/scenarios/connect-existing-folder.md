# Как подключить папку, в которой уже есть файлы?

Выполните `flowkit connect` на этой папке: FlowKit положит свои файлы рядом с вашими и ничего не перенесёт. Сами по себе ваши файлы заметками не станут. Попросите агента познакомиться с экземпляром: он опишет папки и зарегистрирует заметки.

Вы владелец проекта `~/wiki`. Заметки в нём появились раньше экземпляра, и вы хотите положить поверх них FlowKit.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
-->

## Подключите папку

<!-- run -->
```sh
mkdir old-notes && printf '# DDS\n\nDDS передаёт сообщения без брокера.\n' > old-notes/dds.md
flowkit connect core old-notes --description "Старые заметки"
```

<!-- output -->
```
address: old-notes
path: old-notes
extension: core@1.0.0
reconnected: false
initialize: old-notes.initialize
notices:
- code: existing_content
  message: The folder already had files. Nothing was moved; describe its folders and notes in the map.
```

Файлы остаются на месте, байт в байт. Заметок среди них пока нет, потому что заметка — это файл, который знает карта:

<!-- run -->
```sh
flowkit problems old-notes
```

<!-- output -->
```
instances:
- instance: old-notes
  unregistered:
  - dds.md
```

## Превратите файлы в заметки

Скажите агенту «познакомься с old-notes». Он откроет навык, названный в `initialize`, опишет папки и зарегистрирует заметки: [как завести в экземпляр готовые заметки](import-notes.md). До этого файлы читаются и редактируются как раньше, но поиск их не находит.

Цель достигнута, когда `flowkit problems old-notes` больше не называет ваши файлы в `unregistered`.

## Другие уведомления connect

- `existing_place` — папки с именами `state` или `archive` уже были, и теперь в них лежат и файлы FlowKit. Другие `places` задаются в [instance.yaml](../contracts/instance-paths.md).
- `code_not_approved` — код расширения ещё [ждёт вашего разрешения](../contracts/code-approval.md).
