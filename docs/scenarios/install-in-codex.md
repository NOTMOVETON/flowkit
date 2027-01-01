# Как подключить FlowKit к Codex?

Когда программа установлена, выполните в терминале `codex plugin marketplace add ~/flowkit` и `codex plugin add flowkit-v2@flowkit-local`, запустите Codex заново и просмотрите хуки плагина командой `/hooks`. Без этого просмотра Codex хуки не запускает. Потом вызовите `$flowkit-v2:flowkit`, чтобы открыть проект.

В codex-cli 0.180.0 имя навыка из этого плагина — `$flowkit-v2:flowkit`. Оно появилось в списке навыков и при явном вызове загрузило инструкцию. Короткое `$flowkit` в той же проверке осталось текстом запроса. [Что ещё проверялось](../contracts/environments.md#что-наблюдали-в-работающей-программе).

Вы владелец. [Программа установлена](install-program.md) из клона `~/flowkit`, а `~/wiki` — [ваш проект](start-project.md) с экземпляром `robotics`.

## Добавьте плагин

```sh
codex plugin marketplace add ~/flowkit
codex plugin add flowkit-v2@flowkit-local
```

Первая команда добавляет клон как источник плагинов под именем `flowkit-local`, вторая ставит из него плагин `flowkit-v2`. Берите именно это имя: в источнике есть ещё плагин `flowkit`, который с этой программой не работает. После этого `codex plugin list` показывает `flowkit-v2@flowkit-local` как `installed, enabled`. Codex хранит свою копию плагина, поэтому новая версия из клона дойдёт до него, только когда вы [добавите плагин снова](upgrade-flowkit.md). Без клона скрипт установки печатает те же команды с адресом `https://github.com/NOTMOVETON/flowkit.git`; в Codex этот путь не подтверждён.

В плагине хуки, MCP-сервер `flowkit` и один навык. Хуки и сервер запускают установленный `flowkit` или программу из `FLOWKIT_BIN`.

## Просмотрите хуки

Запустите Codex в папке проекта и выполните [`/hooks`](https://developers.openai.com/codex/hooks/). В списке `flowkit-v2@flowkit-local` просмотрите `SessionStart`, `SubagentStart`, `PreToolUse` и `PostToolUse`. Примите те, которым доверяете. Для проверки вводного текста откройте новую сессию. Без этого шага инструменты могут быть, но вводного текста в начале сессии и регистрации правок не будет. Если обновление плагина меняет хук, Codex попросит просмотреть его снова.

```mermaid
flowchart LR
    add["Добавить плагин<br/>две команды"] --> restart["Запустить Codex<br/>заново"]
    restart --> tools["Есть инструменты"]
    restart --> review["Принять хуки<br/>через /hooks"]
    review --> hooks["Есть вводный текст<br/>и регистрация правок"]
```

На схеме две ветки: инструментам просмотр не нужен, всему остальному нужен.

## Проверьте результат

Всё работает, если:

- новая сессия в папке проекта знает экземпляры, не выполнив ни одной команды;
- по `$flowkit-v2:flowkit` агент открывает проект и перечисляет его экземпляры. Добавьте к вызову `robotics`, чтобы открыть один экземпляр, или адрес навыка, чтобы получить его инструкцию.
- правка заметки через `apply_patch` регистрируется сама.

## Что получает новая сессия

Хук плагина передаёт сообщение Codex команде `flowkit hook codex`. Выполните её руками, чтобы увидеть текст. Заодно это покажет, что со стороны программы всё работает:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
-->

<!-- run -->
```sh
cd ~/wiki
echo '{"hook_event_name": "SessionStart", "session_id": "trial", "source": "startup", "cwd": "'$PWD'"}' \
  | flowkit hook codex \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["hookSpecificOutput"]["additionalContext"])'
```

<!-- output -->
```
# Working with FlowKit
...
## Instances

- `robotics` — core@1.0.0 — Робототехника

FlowKit commands are available as tools named `flowkit_<command>`. The FlowKit session key of this agent is `codex:trial`; every call takes it as `_session`, the command line as `--session`. Every subagent has its own key, `codex:<agent id>`; `flowkit_assignments_create` with `delegate` hands it work.
```

Этот [ключ сессии](../contracts/session-keys.md) отличает одного агента от другого. В инструменте приоритет у номера беседы, который прикладывает Codex. Если среда его не передала, помогает `_session` из вводного текста.

## Если FlowKit не видно

| Что вы видите | Причина и что делать |
|---|---|
| инструменты есть, нет ни вводного текста, ни регистрации | хуки не приняты: выполните `/hooks` |
| от FlowKit нет ничего | проверьте `codex plugin list`, затем запустите Codex заново |
| `project_required` | попросите агента вызвать `flowkit_open` с абсолютным путём проекта в `project_root`. Для следующих сессий проверьте `SessionStart` |
| В терминале агента `invalid_approvals`, а инструмент открывает проект | используйте инструменты FlowKit. В изолированной оболочке Linux владелец системных папок иногда не виден. Проверка [разрешений](../architecture/approvals.md) остаётся в силе |
| `apply_patch` сработал, но заметки нет в карте | проверьте `PostToolUse` и зарегистрируйте файл через `flowkit_register`. У правки скриптом или в редакторе нет такого хука |
| `The FlowKit program was not found: flowkit.` | программы нет в `PATH` у Codex: [поставьте её](install-program.md) или задайте `FLOWKIT_BIN` |
| агенту сказано, что папка не разрешена | выполните в ней сами [`flowkit allow`](open-project-elsewhere.md) и начните новую сессию |

Плагин Codex умеет меньше, чем плагин Claude Code: простаивающего агента никто не будит, один вызов `wait` короткий, и видны только правки через `apply_patch`. Всё сравнение — в заметке [что работает само](../contracts/environments.md). Как обновить или убрать плагин: [обновление](upgrade-flowkit.md), [удаление](remove-flowkit.md).
