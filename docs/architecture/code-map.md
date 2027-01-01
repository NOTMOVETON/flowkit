# Где лежит код каждой части?

Ядро — в `flowkit/kernel/`, по папке на блок. Всё, что знает о средах агентов, — в `flowkit/adapters/` и `plugins/`. Всё, что агент читает как указания, — не в коде, а в расширении `flowkit/extensions/core/`. Тесты повторяют эти папки.

Какой файл в папке за что отвечает, сказано в его первой строке. Что делает сам блок, рассказывает его заметка.

## Блоки ядра

Папки — внутри `flowkit/kernel/`, тесты — внутри `tests/kernel/`.

| Блок | Код | Тесты |
|---|---|---|
| [Вход и таблица команд](command-path.md) | `api.py`, `commands/` | `commands/`, `adapters/` |
| [Основание](safe-writing.md): файлы, блокировки, база, YAML, git | `io/` | `io/` |
| Форматы, настройки, коды ошибок | `fields.py`, `schema.py`, `config.py`, `errors.py` | `schema/`, остальное — через команды |
| [Расширения](extensions.md) и [разрешения](approvals.md) | `extensions/` | `extensions/` |
| [Проект и экземпляры](project-tree.md) | `project/` | `project/` |
| [Заметки](notes-storage.md) | `storage/`, в том числе `unread.py` для недоступных источников ссылок (`not_checked` или отказ при обязательной проверке) | `storage/` |
| [Состояние](works-state.md) | `state/`, в том числе `files.py` для чтения состояния и архива, `disorder.py` для [диагностики](../contracts/problems.md) повреждений, пропавших работ и кругов ожидания | `state/` |
| [Поиск](search.md) | `search/` | `search/` |
| [Вводные тексты и навыки](opening.md) | `context/` | `context/` |
| [Сессии](sessions.md), [поручения](assignments.md), квитанции, уведомления | `sessions/`, в том числе `homes.py` для [распознавания перенесённой папки](../contracts/connecting.md#подключение-перенесённой-папки) | `sessions/`, `work/` |
| [Замечания и журнал команд](feedback.md) | `feedback/`, `commands/feedback.py` | `commands/`, `context/` |
| [События](events.md), [правила на изменение](change-rules.md), ожидание | `hooks/` | `hooks/` |
| [Операции](operation-run.md) и [обновление расширений](extension-upgrade.md) | `operations/` | `operations/` |
| [Программы и службы](programs.md) | `programs/` | `programs/` |
| [Секреты](secrets.md) | `secrets/` | `secrets/` |

Имя папки `hooks/` может сбить: там живут правила на изменение и события. Хуки сред агентов — в `flowkit/adapters/`.

Два теста стоят над блоками. `test_kernel_architecture.py` следит за [границами между ними](layers.md), `test_kernel_replacement.py` подменяет [заменяемые части](extension-points.md).

## Вокруг ядра

| Часть | Код | Тесты |
|---|---|---|
| [Командная строка](cli.md) | `flowkit/adapters/cli/` | `tests/adapters/`, `tests/kernel/adapters/` |
| [MCP-сервер](mcp.md) | `flowkit/adapters/mcp/` | `tests/adapters/` |
| [Хуки](hooks.md): общее для всех сред | `flowkit/adapters/common/` | `tests/adapters/` |
| Особенности Claude Code и Codex | `flowkit/adapters/claude/`, `flowkit/adapters/codex/`; список сред — `flowkit/adapters/hosts.py` | `tests/adapters/` |
| [Плагины](plugins.md) | `plugins/claude/`, `plugins/codex/` | `tests/adapters/` |
| Расширения, которые приходят с FlowKit | `flowkit/extensions/core/`, `flowkit/extensions/authoring/` | `tests/extensions/` |
| Примеры расширений | `examples/extensions/` | `tests/extensions/` |
| Документация | `docs/` | `tests/docs/`: примеры выполняются, ссылки и схемы проверяются |

В `tests/adapters/` есть и обёртка для выдуманной среды: по ней видно, что нужно новой.

## Как дойти до нужного места

```mermaid
flowchart LR
    command["Есть команда"] --> group["flowkit/kernel/commands: искать её имя в кавычках"]
    group --> area["Папка блока, который она зовёт"]
    code["Есть код ошибки"] --> kernel["flowkit/kernel: искать его в кавычках"]
    kernel --> area
    phrase["Есть фраза из ответа"] --> texts["commands, context, hooks"]
    texts -- "не нашлась" --> core["Инструкция: flowkit/extensions/core или расширение экземпляра"]
```

Команда — самый надёжный вход: рядом с её именем видно, какой блок она зовёт. Если на руках файл проекта, его хозяина называет [обзор хранимого](stored-state.md).

Допустим, ответ `register` должен говорить о новой заметке больше. По имени команды вы приходите к группе команд о заметках, оттуда — в `storage/`, где составляют отчёт о регистрации. А если фраза нужна, только когда правку регистрирует плагин, место другое — `flowkit/adapters/common/`: свои строки хук пишет сам.

Чтобы понять, как механизм ведёт себя в странном случае, читайте сначала тест, а потом код. Имена тестов — это предложения, например «блокировка проекта не пускает второго».

## Что похоже, но не то

Поиск по слову часто первым находит старое поколение программы: `flowkit/runtime`, `flowkit/engine`, `flowkit/codex`, `flowkit/cli.py`, `plugins/flowkit`, `process/`, `archive/`, `tests/engine`, `tests/fixtures` и тесты прямо в `tests/`. Оно ставится под именем `flowkit-legacy` и [будет удалено](../decisions/one-generation.md). Команда `flowkit` им не пользуется, правка там ничего в ней не изменит.

Как запускать тесты и не задеть свои данные, сказано в [сценарии проверки](../scenarios/test-a-change.md).
