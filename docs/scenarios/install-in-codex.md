# Как подключить FlowKit к Codex?

Когда программа установлена, выполните в терминале `codex plugin marketplace add ~/flowkit` и `codex plugin add flowkit-v2@flowkit-local`, запустите Codex заново и просмотрите хуки плагина командой `/hooks`. Без этого просмотра Codex хуки не запускает. Потом `$flowkit` покажет экземпляры проекта.

**В работающем Codex это не проверялось.** Две команды выше выполнены в codex-cli 0.180.0 и ставят плагин. Остальное построено и проверено тестами по сообщениям из документации Codex: шаги внутри Codex и то, что вы там увидите, — это то, на что плагин рассчитан, а не наблюдение.

Вы владелец. [Программа установлена](install-program.md) из клона `~/flowkit`, а `~/wiki` — [ваш проект](start-project.md) с экземпляром `robotics`.

## Добавьте плагин

```sh
codex plugin marketplace add ~/flowkit
codex plugin add flowkit-v2@flowkit-local
```

Первая команда добавляет клон как источник плагинов под именем `flowkit-local`, вторая ставит из него плагин `flowkit-v2`. Берите именно это имя: в источнике есть ещё плагин `flowkit`, который с этой программой не работает. После этого `codex plugin list` показывает `flowkit-v2@flowkit-local` как `installed, enabled`. Codex хранит свою копию плагина, поэтому новая версия из клона дойдёт до него, только когда вы [добавите плагин снова](upgrade-flowkit.md). Без клона скрипт установки печатает те же команды с адресом `https://github.com/NOTMOVETON/flowkit.git`; в Codex этот путь не подтверждён.

В плагине хуки, MCP-сервер `flowkit` и один навык. Хуки и сервер запускают установленный `flowkit` или программу из `FLOWKIT_BIN`.

## Просмотрите хуки

Запустите Codex заново в папке проекта и выполните `/hooks`. Посмотрите хуки плагина и примите их. Без этого шага инструменты могут быть, но вводного текста в начале сессии и регистрации правок не будет. Если обновление плагина меняет хук, Codex попросит просмотреть его снова.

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
- по `$flowkit` агент открывает проект и перечисляет их; `$flowkit robotics` открывает один экземпляр, а адрес навыка открывает этот навык;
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

Use FlowKit tools named `flowkit_<command>` when available. Use `flowkit run` in a shell only at the owner's explicit request. The FlowKit session key of this agent is `codex:trial`; every call takes it as `_session`, the command line as `--session`. Every subagent has its own key, `codex:<agent id>`; `flowkit_assignments_create` with `delegate` hands it work.
```

По ключу из последних строк FlowKit отличает здесь одного агента от другого, и агент передаёт его в каждом вызове. Без ключа тексты, полученные одним агентом, могли бы не достаться другому.

## Если FlowKit не видно

| Что вы видите | Причина и что делать |
|---|---|
| инструменты есть, нет ни вводного текста, ни регистрации | хуки не приняты: выполните `/hooks` |
| от FlowKit нет ничего | плагин не установлен или Codex не запускали заново |
| `The FlowKit program was not found: flowkit.` | программы нет в `PATH` у Codex: [поставьте её](install-program.md) или задайте `FLOWKIT_BIN` |
| агенту сказано, что папка не разрешена | выполните в ней сами [`flowkit allow`](open-project-elsewhere.md) и начните новую сессию |

Плагин Codex умеет меньше, чем плагин Claude Code: простаивающего агента никто не будит, один вызов `wait` короткий, и видны только правки через `apply_patch`. Всё сравнение — в заметке [что работает само](../contracts/environments.md). Как обновить или убрать плагин: [обновление](upgrade-flowkit.md), [удаление](remove-flowkit.md).
