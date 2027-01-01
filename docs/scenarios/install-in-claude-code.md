# Как подключить FlowKit к Claude Code?

Когда программа установлена, выполните в терминале `claude plugin marketplace add ~/flowkit` и `claude plugin install flowkit@flowkit`, потом начните новую сессию в папке разрешённого проекта. Сессия начнётся с вводного текста проекта, команды FlowKit появятся у агента как инструменты, а `/flowkit:flowkit` покажет экземпляры.

Вы владелец. [Программа установлена](install-program.md) из клона `~/flowkit`, а `~/wiki` — [ваш проект](start-project.md) с экземпляром `robotics`.

## Добавьте плагин

```sh
claude plugin marketplace add ~/flowkit
claude plugin install flowkit@flowkit
```

Первая команда сообщает Claude Code, что в клоне лежат плагины, вторая ставит плагин `flowkit`. После этого `claude plugin list` показывает `flowkit@flowkit` включённым. Claude Code и дальше читает плагин из клона, поэтому не удаляйте его. Без клона дайте первой команде адрес репозитория: `claude plugin marketplace add https://github.com/NOTMOVETON/flowkit.git`. Это делается один раз для всех ваших проектов.

Плагин тонкий: в нём хуки, MCP-сервер `flowkit` и один навык. Хуки и сервер запускают установленную программу, а навык объясняет агенту, что делать по вашей просьбе. Чтобы вместо `flowkit` из `PATH` запускалась другая программа, задайте `FLOWKIT_BIN` до запуска Claude Code.

```mermaid
flowchart LR
    session["Сессия Claude Code"]
    subgraph plugin["Плагин flowkit"]
        hooks["Хуки"]
        mcp["MCP-сервер:<br/>команды как инструменты"]
        skill["Навык /flowkit:flowkit"]
    end
    program["Программа flowkit"]
    session -->|"события сессии"| hooks
    session -->|"вызовы инструментов"| mcp
    session -->|"вы зовёте"| skill
    hooks --> program
    mcp --> program
```

На схеме видно, что всё, что делает FlowKit, выполняет одна программа: плагин только передаёт ей события и вызовы.

## Начните сессию и проверьте

Начните новую сессию в папке проекта. У сессии, которая шла до установки, хуков плагина нет. Всё работает, если:

- агент знает экземпляры проекта, не выполнив ни одной команды: спросите «какие тут экземпляры?»;
- у него есть инструменты FlowKit с именами вроде `mcp__plugin_flowkit_flowkit__flowkit_open`;
- по `/flowkit:flowkit` он открывает проект и перечисляет экземпляры. `/flowkit:flowkit robotics` открывает один экземпляр, а адрес навыка открывает этот навык.

Две команды установки, вводный текст в начале сессии, инструменты и автоматическая регистрация правок проверены в Claude Code 2.1.358.

## Что получает новая сессия

Это видно и без Claude Code: хук плагина передаёт сообщение Claude Code команде `flowkit hook claude`, а она отвечает текстом для агента. Здесь сессию изображаем вручную:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir ~/clone && printf 'format: 2\n' > ~/clone/flowkit.yaml
-->

<!-- run -->
```sh
cd ~/wiki
echo '{"hook_event_name": "SessionStart", "session_id": "trial", "source": "startup", "cwd": "'$PWD'"}' \
  | flowkit hook claude \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["hookSpecificOutput"]["additionalContext"])'
```

<!-- output -->
```
# Working with FlowKit
...
## Instances

- `robotics` — core@1.0.0 — Робототехника

Use FlowKit tools named `flowkit_<command>` when available. Use `flowkit run` in a shell only at the owner's explicit request. The tools carry the identity of this agent. `flowkit_assignments_create` with `delegate` hands work to a subagent.
```

Пропущенные строки объясняют агенту, как работать с FlowKit и когда спрашивать вас. Поэтому рассказывать агенту про команды не нужно: просите то, что хотите получить.

## Проект, который не разрешён

В клоне или копии, которую вы на этой машине не разрешали, агент получает одно предложение и ничего из проекта:

<!-- run -->
```sh
cd ~/clone
echo '{"hook_event_name": "SessionStart", "session_id": "trial-2", "source": "startup", "cwd": "'$PWD'"}' | flowkit hook claude
```

<!-- output -->
```
{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "This folder is a FlowKit project that has not been approved on this machine. Ask the person to review it and to run `flowkit allow` in /home/you/clone from their own terminal."}}
```

Выполните там `flowkit allow` сами и начните новую сессию. Агент этого сделать не может: [перенос проекта на другую машину](open-project-elsewhere.md).

В папке, которая не принадлежит ни одному проекту, плагин молчит. Есть только инструменты.

## Если FlowKit не видно

| Что вы видите | Причина и что делать |
|---|---|
| нет ни вводного текста, ни инструментов | плагин не установлен или сессия старше установки: поставьте его и начните новую сессию |
| `The FlowKit program was not found: flowkit.` | программы нет в `PATH` у Claude Code: [поставьте её](install-program.md) или задайте `FLOWKIT_BIN` |
| инструменты есть, вводного текста нет | папка не внутри проекта: `flowkit status` в ней отвечает `project_not_found` |
| инструмент отвечает `project_required` | сессия начата не внутри проекта: назовите агенту путь к проекту |

Что плагин делает по ходу сессии (регистрирует правки, будит ждущего агента) и чем Claude Code отличается от других сред — в заметке [что работает само](../contracts/environments.md). Как обновить или убрать плагин: [обновление](upgrade-flowkit.md), [удаление](remove-flowkit.md).
