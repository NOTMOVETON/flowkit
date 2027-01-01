# Как обновить сам FlowKit?

Подтяните новую версию в клон, снова запустите скрипт установки с `--force`, обновите плагин своей среды агента и начните новую сессию. В Codex, если он попросит, снова просмотрите хуки. Проекты, установленные расширения, разрешения и секреты не меняются; расширения обновляют отдельно, [в каждом проекте](upgrade-extension.md).

Вы владелец машины, FlowKit установлен из клона `~/flowkit`, и вы хотите новую версию.

## Если вы включали службу в прежней версии

Отключите её **до обновления**, пока в терминале владельца доступна старая команда. Иначе systemd сможет по-прежнему запускать программу при входе в систему. Найдите свои службы по строке `Description`. В ней указаны программа, экземпляр и папка проекта.

```sh
grep -H '^Description=FlowKit:' "${XDG_CONFIG_HOME:-$HOME/.config}"/systemd/user/flowkit-*.service
```

Запомните имя нужного файла с окончанием `.service`. Перейдите в папку проекта и отключите программу. Для `board` в экземпляре `robotics.reading` это выглядит так.

```sh
cd ~/wiki
flowkit service-disable robotics.reading board
```

Если адрес изменился, укажите прежнюю папку экземпляра от корня проекта, например `robotics/reading`. Ответ `changed: true` говорит, что прежняя версия удалила файл службы. Проверьте также `systemctl --user status <имя-файла>`. Если служба ещё активна, остановите её командой `systemctl --user stop <имя-файла>`. Если systemd недоступен, повторите проверку в своей пользовательской сессии перед обновлением.

Повторите для каждой службы FlowKit. На настоящем systemd эти шаги не проверялись. После обновления запускайте программу через [`flowkit run`](run-program.md).

## Обновите программу и плагин

```sh
git -C ~/flowkit pull
~/flowkit/scripts/install.sh --force
claude plugin update flowkit@flowkit                  # Claude Code
codex plugin add flowkit-v2@flowkit-local             # Codex
```

```mermaid
flowchart LR
    pull["git pull<br/>в клоне"] --> script["install.sh --force<br/>новая программа"]
    script --> plugin["Обновить плагин<br/>своей среды"]
    plugin --> session["Новая сессия"]
```

Обновляются по отдельности три вещи: клон, программа и плагин. Идущая сессия сохраняет прежний список хуков и уже запущенный MCP-сервер, который работает на старом коде. Но каждый хук и команда в оболочке сразу запускают новую программу. Новая сессия всё выравнивает: [что происходит при обновлении](../architecture/plugins.md).

Из двух строк про плагин возьмите строку своей среды. `git pull` и скрипту нужна сеть. Команды плагинов опробованы с локальным клоном в Claude Code 2.1.358 и codex-cli 0.180.0: обе заменили прежнюю версию версией из клона.

Если вы дали Codex не клон, а адрес репозитория, перед строкой для Codex выполните `codex plugin marketplace upgrade flowkit-local`, чтобы Codex забрал новое состояние. Для клона эта команда отвечает ``marketplace `flowkit-local` is not configured as a Git marketplace``, и она вам не нужна. Путь через адрес репозитория не проверялся.

Про строку со скриптом:

- `--force` обязателен: без него скрипт не трогает установленную программу и завершается ошибкой.
- Если на этой машине вы пользуетесь смысловым поиском, добавьте `--semantic`: `~/flowkit/scripts/install.sh --force --semantic`. Скрипт ставит то, что названо в этой строке, и без параметра пакетов для поиска в установке не будет.

Скрипт заменяет установку этого пакета в `uv`. В отдельной папке инструментов с `uv 0.11.21` после обновления с `--force --semantic` осталась одна команда `flowkit`, а пакеты для смыслового поиска были доступны. За команды, установленные другим способом, скрипт не отвечает. Если вывод версии не меняется, проверьте `command -v flowkit` и `uv tool dir --bin`.

Установка не переводит проект из другого формата. [Почему перенос делают отдельно](../decisions/one-generation.md).

## Проверьте результат

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit open --session a >/dev/null
-->

<!-- run -->
```sh
cd ~/wiki
flowkit --version
flowkit status
```

<!-- output -->
```
FlowKit 2.0.0
root: /home/you/wiki
approved: true
description: Личная вики
core: core@1.0.0
instances:
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Робототехника
broken: []
extensions: []
...
```

Цель достигнута, когда `--version` показывает новый номер, `broken` пуст и ни об одном расширении не сказано, что им нельзя пользоваться. Расширение, которому нужна другая версия Core, чем принесла новая программа, отключается с кодом `core_incompatible`. Поставьте подходящую версию расширения и [переведите проект на неё](upgrade-extension.md).

## Что может спросить новая версия

**Другая модель поиска по умолчанию.** Скачанная модель остаётся. Бывает, что новая версия предпочитает другую, а вы сами модель не выбирали. Тогда `flowkit status` или поиск один раз на этой машине скажет:

```
search_hint: 'The default model for search by meaning is now embeddinggemma-2, which finds clearly more. Until it is there, search goes by words only. A person can switch with two commands: flowkit fetch-model, then flowkit index sync. To stay with the former one: flowkit config search.model multilingual-e5-small'
```

Пока вы не сделаете одно из двух, поиск идёт только по словам.

**Новый индекс.** Когда версия меняет то, как заметки индексируются, поисковый индекс перестраивается сам. Со смысловым поиском заново считаются векторы, а это [занимает время](search-by-meaning.md).

## Обратной дороги внутри проекта нет

Новый FlowKit может изменить локальную базу проекта в `.flowkit/`. Старая программа после этого от неё отказывается:

<!-- run: fails -->
```sh
python3 -c 'import sqlite3; db = sqlite3.connect(".flowkit/store.sqlite3"); db.execute("update areas set version = 99"); db.commit()'
flowkit open --session b
```

<!-- output -->
```
error:
  code: incompatible_store
  message: A newer FlowKit has changed the delivery tables of the project database. Update FlowKit.
  details:
    area: delivery
```

(Первая строка примера только изображает базу, записанную новой версией.) Снова поставьте новую программу. Если вам нужно остаться на старой, базу можно убрать вместе с папкой `.flowkit/`; [что при этом пропадёт](repair-damaged-files.md#что-потеряется-если-удалить-flowkit), сказано отдельно. Заметки, карты и состояние от неё не зависят.

Перезапустите работающие [программы расширений](run-program.md), чтобы они взяли новый `flowkit`.
