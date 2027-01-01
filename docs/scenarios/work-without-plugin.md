# Как агенту работать с FlowKit без плагина?

Добавьте в `AGENTS.md` проекта одну строку, чтобы агент начинал с `flowkit open`, и пусть каждый агент передаёт свой ключ в `--session`. Любая команда, доступная агенту, есть в командной строке, поэтому оболочки достаточно. Среда, которая говорит по MCP и не имеет оболочки, может запустить `flowkit mcp` и получить те же команды как инструменты.

Вы владелец. В вашей среде агента нет плагина FlowKit. [Программа установлена](install-program.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
rm -f AGENTS.md
printf '# Правила\n\nОтвечай по-русски.\n' > AGENTS.md
-->

## Скажите агенту, с чего начать

Вот эта строка:

```
This project is managed with FlowKit: begin a session with `flowkit open` and work by what it prints. `flowkit help` lists the commands.
```

`flowkit init --agents-file` добавляет её в `AGENTS.md`, а ещё в `CLAUDE.md`, если он есть и не подключает `AGENTS.md`. В уже существующем проекте `status` напоминает о строке, пока ни один из двух файлов не называет FlowKit, и показывает её:

<!-- run -->
```sh
cd ~/wiki
flowkit status
```

<!-- output -->
```
...
agents_hint: 'Neither AGENTS.md nor CLAUDE.md names FlowKit, so agents without its plugin do not find it. Add this line to AGENTS.md: This project is managed with FlowKit: begin a session with `flowkit open` and work by what it prints. `flowkit help` lists the commands.'
...
```

Добавьте её сами или попросите агента:

<!-- run -->
```sh
printf '\nThis project is managed with FlowKit: begin a session with `flowkit open` and work by what it prints. `flowkit help` lists the commands.\n' >> AGENTS.md
flowkit status | grep -c agents_hint || true
```

<!-- output -->
```
0
```

Подсказка пропадает, как только в одном из двух файлов есть слово FlowKit. Без плагина ваше разрешение всё равно нужно: в проекте, который вы не разрешили, `open` отвечает `project_not_approved`.

## Что делает агент

Строка приводит агента к вводному тексту проекта, а там инструкции для всего остального. Дальше он работает командами оболочки:

<!-- run -->
```sh
flowkit open --session agent-a
printf '# DDS\n\nDDS передаёт сообщения без брокера.\n' > robotics/dds.md
flowkit register robotics dds.md --session agent-a
```

<!-- output -->
```
# Working with FlowKit
...
- `robotics` — core@1.0.0 — Робототехника
instance: robotics
notes:
- status: new
  path: dds.md
  id: dds
  type: note
  edition: 1
```

```mermaid
sequenceDiagram
    participant a as Агент
    participant f as flowkit
    a->>f: open --session agent-a
    f-->>a: вводный текст проекта
    Note over a: пишет файл заметки
    a->>f: register
    f-->>a: имя и редакция
    a->>f: wait
    f-->>a: событие, когда оно случится
```

Две вещи, которые плагин делает сам, здесь обязан делать агент: регистрировать то, что он отредактировал, и спрашивать об изменениях через `flowkit wait`, потому что его никто не будит. Все отличия — в заметке [что работает само](../contracts/environments.md).

Цель достигнута, когда новая сессия вашего агента на вопрос о проекте сама, без подсказки, выполняет `flowkit open` и называет экземпляры.

## Каждому агенту свой ключ

FlowKit помнит, что каждая сессия получила и видела. Он не повторяет тексты проекта, которые у сессии уже есть, и не даёт перезаписать поле, которого она не видела. Сессии различаются по ключу, поэтому у агентов, работающих одновременно, ключи должны быть разными:

<!-- run -->
```sh
flowkit open robotics --session agent-a | grep '^# '
echo ---
flowkit open robotics --session agent-b | grep '^# '
```

<!-- output -->
```
# robotics
---
# Working with FlowKit
# Project
# robotics
```

`agent-a` проект уже открывал, поэтому перед экземпляром ему не повторяют то же самое; `agent-b` новый и получает всё. То, что сессия просит по адресу, она получает каждый раз. Если агент потерял прежние сообщения, тексты вернёт `flowkit reset --session <key>` или `--full`: [что пропускается](../contracts/delivery.md).

Передавайте ключ через `--session` в каждом вызове или задайте этому агенту переменную `FLOWKIT_SESSION`. Без того и другого FlowKit выводит ключ из того, что запускает команду. Когда остаётся только ключ, общий для всех ваших процессов, `open` говорит об этом в стандартном потоке ошибок и называет `--session`: [как выбирается ключ](../contracts/session-keys.md).

## Через MCP

`flowkit mcp` — это сервер на стандартном вводе и выводе. Настройте среду так, чтобы она запускала эту команду как stdio-MCP-сервер в папке проекта. Его инструменты — это команды для агента с именами `flowkit_<command>`, где точки и дефисы заменены на `_`. Инструменты доступны для команд с аудиторией `agent`. Для [запуска программы расширения](run-program.md) агент пользуется оболочкой.

Чтобы увидеть ответ, пошлите сообщение руками:

<!-- run -->
```sh
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"flowkit_status","arguments":{}}}' | flowkit mcp \
  | python3 -c 'import json, sys; print(json.loads(sys.stdin.read())["result"]["content"][0]["text"])'
```

<!-- output -->
```
root: /home/you/wiki
approved: true
description: Личная вики
core: core@1.0.0
instances:
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Робототехника
...
```

Сервер, запущенный вне проекта, сам его не найдёт: инструмент отвечает `project_required`, и агент передаёт абсолютный путь в `project_root`. Сессия, которая уже поработала в проекте, в нём и остаётся, а другой `project_root` получает отказ `project_mismatch`. Подробности — в заметке [о MCP-сервере](../contracts/mcp-server.md).
