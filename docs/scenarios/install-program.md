# Как поставить программу flowkit?

Склонируйте репозиторий и запустите его скрипт: `git clone https://github.com/NOTMOVETON/flowkit.git ~/flowkit`, потом `~/flowkit/scripts/install.sh`. Скрипт через `uv` ставит команду `flowkit` для вашего пользователя и печатает команды, которые добавляют плагин в Claude Code и в Codex, но сам их не выполняет. Что всё получилось, покажет `flowkit --version`.

Вы владелец машины и хотите поставить на неё FlowKit. Понадобятся:

- Linux или другая POSIX-система;
- Python 3.10 или новее;
- git;
- [uv](https://docs.astral.sh/uv/getting-started/installation/).

## Установка

```sh
git clone https://github.com/NOTMOVETON/flowkit.git ~/flowkit
~/flowkit/scripts/install.sh
```

Скрипт ставит программу из клона репозитория, в котором лежит сам, командой `uv tool install`. Ему нужна сеть, чтобы скачать репозиторий и пакеты Python. Он ни о чём не спрашивает, не требует root и ничего не пишет в ваши проекты. После строки о том, где лежит программа, он печатает, что осталось сделать:

```
FlowKit is installed: /home/you/.local/bin/flowkit

Add the plugin to Codex, then start Codex again and review the hooks with /hooks:
  codex plugin marketplace add '/home/you/flowkit'
  codex plugin add flowkit-v2@flowkit-local

Add the plugin to Claude Code, then start a new session:
  claude plugin marketplace add '/home/you/flowkit'
  claude plugin install flowkit@flowkit

Approve a project you trust, in its folder:
  flowkit allow        for a project that already has flowkit.yaml
  flowkit init         to create one
```

Клон не удаляйте: команды плагинов берут плагины из него, а при [обновлении](upgrade-flowkit.md) вы подтягиваете в него новую версию. Установленная программа — это копия, поэтому изменения в клоне начинают действовать, только когда вы снова запустите скрипт.

```mermaid
flowchart LR
    clone["Клон репозитория<br/>~/flowkit"]
    program["Программа flowkit<br/>копия, ставит uv"]
    plugin["Плагин в среде агента"]
    clone -->|"install.sh"| program
    clone -->|"команды плагина"| plugin
    plugin -->|"запускает"| program
```

Из одного клона берутся две вещи: программа и плагин. Плагин своей логики почти не несёт и запускает установленную программу.

## Параметры

| Параметр | Что делает |
|---|---|
| `--git [REF]` | ставит из git-репозитория, с нужной ветки или тега, а не из клона. Так происходит и без параметра, если скрипт лежит не в клоне. Команды плагинов тогда называют адрес репозитория |
| `--semantic` | заодно ставит на эту машину пакеты для [смыслового поиска](search-by-meaning.md) и печатает команду, которая скачает модель |
| `--force` | заменяет уже установленную программу `flowkit` |
| `-h`, `--help` | показывает параметры |

На незнакомый параметр скрипт печатает подсказку и выходит с кодом 2, ничего не поставив.

## Проверьте результат

<!-- run -->
```sh
flowkit --version
```

<!-- output -->
```
FlowKit 0.10.0
```

`flowkit help` перечисляет команды, `flowkit help <command>` — аргументы одной из них. Цель достигнута, когда обе команды отвечают в новом терминале. Больше установка ничего не создаёт: [папки настроек, расширений и кэшей](../contracts/user-folders.md) появляются, когда в них что-то впервые записывают.

## Если не получилось

| Что вы видите | Что делать |
|---|---|
| `install.sh: uv is required.` | поставьте uv и запустите скрипт ещё раз |
| `install.sh: <path> is already installed. Repeat with --force to replace the installation made by uv.` | повторите с `--force`. Он заменяет то, что ставил uv, а не `flowkit`, попавший в `PATH` другим путём |
| `<folder> is not on PATH, or another flowkit comes first.` или позже `flowkit: command not found` | выполните `uv tool update-shell` и откройте новый терминал; `command -v flowkit` покажет, какая программа отвечает |
| `Warning: <program> does not have the commands the plugins need.` | поставилась программа прежнего поколения, например `--git` со старым тегом. Поставьте новую или укажите в `FLOWKIT_BIN` программу, у которой эти команды есть |

Запуск без `--force` на машине, где программа уже есть, ничего не меняет:

```
install.sh: /home/you/.local/bin/flowkit is already installed. Repeat with --force to replace the installation made by uv.
```

## Какую программу запускают плагины

Плагины запускают тот `flowkit`, который находится в `PATH` среды агента. Если нужен другой, запишите полный путь к нему в переменную `FLOWKIT_BIN` там, откуда вы запускаете Claude Code или Codex. Если программа не найдена ни так, ни так, скрипт хука сообщает об этом.

```
The FlowKit program was not found: flowkit. Install it with scripts/install.sh or set FLOWKIT_BIN.
```

MCP-сервер Codex [запускается отдельно](../architecture/plugins.md#как-плагин-находит-программу). При той же ошибке в списке не будет инструментов FlowKit. У приложения, запущенного из меню, `PATH` бывает короче, чем в терминале. Тогда поможет `FLOWKIT_BIN` или изменение окружения.

Дальше подключите [Claude Code](install-in-claude-code.md) или [Codex](install-in-codex.md), или пусть агент [работает без плагина](work-without-plugin.md). Потом [создайте проект](start-project.md).
