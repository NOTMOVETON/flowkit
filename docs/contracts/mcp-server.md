# Как команды ведут себя как инструменты MCP?

`flowkit mcp` отдаёт агентам каждую команду одним инструментом MCP с теми же аргументами, проверками и отказами, что в оболочке. `flowkit mcp claude` и `flowkit mcp codex` добавляют нужное этим средам; их запускают плагины. Команд, которые может запускать только человек, среди инструментов нет, и вызвать их нельзя ни под каким именем. Долгие и одновременные вызовы описаны [отдельно](mcp-long-calls.md).

В codex-cli 0.180.0 проверены подключение сервера, выбор проекта и вызовы из сессии и субагента. Как выбирать [ключ сессии](session-keys.md) и какие есть [ограничения проверки](environments.md#что-наблюдали-в-работающей-программе), описано отдельно.

## Имена и аргументы

Имя инструмента — `flowkit_` и команда, где `_` вместо точек и дефисов: `assignments.create` — это `flowkit_assignments_create`, `setup-git` — `flowkit_setup_git`. Тексты FlowKit называют команды как в оболочке, а имеется в виду инструмент. У [команд замечаний](feedback.md) пробел в командной строке тоже становится подчёркиванием, например `flowkit_feedback_add` для `flowkit feedback add`.

Схема входа — схема команды плюс два поля:

| Поле | Значение |
|---|---|
| `project_root` | Абсолютный путь проекта или папки внутри него. Нужен, когда сессия начата не в проекте |
| `_session` | [Ключ сессии](session-keys.md). Плагин вписывает его сам; агент передаёт его, только если FlowKit дал ему ключ |

Значения — JSON, поэтому ничего не читается как YAML. Неизвестный аргумент или не тот тип отвергаются с `schema_validation`.

## Вызов и ответ

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
-->

Сервер говорит по JSON-RPC 2.0 через стандартные ввод и вывод, по сообщению на строку:

<!-- run -->
```sh
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"flowkit_map","arguments":{"instance":"robotics"}}}' \
  | flowkit mcp
```

<!-- output -->
```
{"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": "instance: robotics\nfolder: robotics\nfolders: []\nfiles: []"}], "isError": false}}
```

Ответ — один текст: поле `text`, если команда его даёт, иначе её поля в YAML. Отказ ядра — обычный результат с `isError: true`, так что агент читает сообщение и может действовать:

<!-- run -->
```sh
echo '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"flowkit_map","arguments":{"instance":"nowhere"}}}' \
  | flowkit mcp
```

<!-- output -->
```
{"jsonrpc": "2.0", "id": 2, "result": {"content": [{"type": "text", "text": "unknown_instance: No instance has the address 'nowhere'.\naddress: nowhere\nknown:\n- robotics"}], "isError": true}}
```

Команда для человека так не отвергается: для протокола такого инструмента нет.

<!-- run -->
```sh
echo '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"flowkit_allow","arguments":{}}}' | flowkit mcp
```

<!-- output -->
```
{"jsonrpc": "2.0", "id": 3, "error": {"code": -32602, "message": "Unknown tool: flowkit_allow"}}
```

| Ошибка протокола | Когда |
|---|---|
| -32700 | Строка не JSON, или в объекте ключ дважды |
| -32600 | Сообщение не является запросом |
| -32601 | Неизвестный метод. Известны `initialize`, `ping`, `tools/list` и `tools/call` |
| -32602 | Неверные параметры или неизвестный инструмент |
| -32603 | Неожиданный сбой внутри команды. Соединение продолжается |

Сервер поддерживает версии протокола 2025-11-25, 2025-06-18, 2025-03-26 и 2024-11-05. Клиенту с другой версией предлагает первую. Список инструментов не меняется, пока сервер работает. Всё, что печатает посторонний код, уходит в поток ошибок и протокол не портит.

## Какой проект

| Сервер | Без `project_root` |
|---|---|
| `flowkit mcp` | Проект, закреплённый за сессией, иначе проект папки, где запущен процесс |
| `flowkit mcp claude` | Проект, закреплённый за сессией, иначе проект папки проекта Claude Code |
| `flowkit mcp codex` | Проект, закреплённый за сессией. Папка самого процесса не определяет, в каком проекте начата беседа |

Если проекта не нашлось, ответ — `project_required`. Сессия закрепляется за первым разрешённым проектом, которым пользуется. `project_root` в другом проекте отвергается с `project_mismatch`, чтобы субагент или неверный путь не смешали два проекта в одном разговоре. За неразрешённым проектом сессия не закрепляется, ответ — `project_not_approved`. Относительный путь отвергается с `invalid_path`, папка без проекта над ней — с `project_not_found`.

Если агент не передал `cwd`, `open` получает рабочую папку сессии. Поэтому [правила репозитория](instance-entry.md), которые среда уже прочитала сама, не повторяются.

## Подсказки клиенту

По пометкам инструмента клиент может решать, спрашивать ли человека:

| Пометка | Инструменты |
|---|---|
| `readOnlyHint: true` | `status`, `extensions`, `validate`, `brief`, `read`, `map`, `types`, `links`, `problems`, `state`, `rules`, `assignments.get`, `assignments.resume`, `assignments.attachment`, `search`, `secrets`, `programs`, `feedback.list`, `feedback.show`, `feedback.report` |
| `readOnlyHint: false`, `destructiveHint: false`, `openWorldHint: false` | `open`, `reset`, `ack`, `check`, `register`, `link`, `assignments.create`, `assignments.complete`, `assignments.problem`, `watchlist`, `follow`, `feedback.add` |
| нет | Все остальные, например `call`, `set`, `revert`, `forget`, `feedback.close`, `extension-rules`, `copy-extension` |

Пометки говорят о проекте. «Только чтение» не значит, что в `.flowkit` ничего не пишется: `search` обновляет свой индекс, завершённые команды могут попасть в [журнал сессии](command-history.md). В Claude Code `open` ещё помечен как загружаемый с самого начала, а `open` и `brief` могут отдать до 400 000 знаков, не унося ответ в файл.

## Как увидеть нарушение

`tools/list` должен давать по одному инструменту на каждую [команду для агентов](command-arguments.md) и ни одного для команды, которую `flowkit help <command>` помечает как команду для человека, а также для `note-status` и `merge-file`, которые вызывают программы. Текст инструмента должен совпадать с тем, что оболочка печатает при тех же аргументах и ключе.
