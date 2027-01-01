# Как удалить FlowKit и что после этого останется?

Отключите программы, которые вы держите запущенными, уберите плагин из среды агента и выполните `uv tool uninstall flowkit`. Проекты останутся: заметки, карты и состояние — обычные файлы. В каждом git-репозитории ещё удалите раздел `merge.flowkit` из настроек git, иначе git будет и дальше звать программу, которой нет.

Вы владелец и хотите убрать FlowKit с машины.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q -b main
flowkit init --description "Личная вики" --agents-file
flowkit connect core robotics --description "Робототехника"
printf '# DDS\n' > robotics/dds.md
flowkit register robotics dds.md
git add -A && git commit -qm wiki
git checkout -qb other && printf '# QoS\n' > robotics/qos.md && flowkit register robotics qos.md && git add -A && git commit -qm qos
git checkout -q main && printf '# ROS\n' > robotics/ros.md && flowkit register robotics ros.md && git add -A && git commit -qm ros
cp -a ~/wiki ~/forgotten
-->

## Уберите программу и плагин

Порядок важен: первому шагу нужна программа.

```mermaid
flowchart LR
    services["1. Отключить службы<br/>нужен flowkit"] --> plugin["2. Убрать плагин"]
    plugin --> program["3. Удалить программу"]
    program --> repos["4. Почистить<br/>репозитории"]
```

1. Остановите программы, которые для вас держит запущенными systemd: больше их никто не уберёт. `ls ~/.config/systemd/user/flowkit-*.service` перечисляет их, а строка `Description` в каждом файле называет программу, экземпляр и проект. В этом проекте выполните `flowkit service-disable <instance> <program>`. Для [отключённого](disconnect-instance.md) экземпляра годится и адрес из этой строки, и его папка.
2. Уберите плагин:
   - Claude Code: `claude plugin uninstall flowkit@flowkit`, потом `claude plugin marketplace remove flowkit`
   - Codex: `codex plugin remove flowkit-v2@flowkit-local`, потом `codex plugin marketplace remove flowkit-local`
3. `uv tool uninstall flowkit`

В каждой паре первая команда убирает плагин, а вторая заставляет среду забыть, откуда он взят. Они опробованы в Claude Code 2.1.358 и codex-cli 0.180.0; команда `uv` для этой заметки не выполнялась. Клон `~/flowkit` — обычная папка, потом её можно удалить.

## Почистите репозиторий

В каждом проекте, который лежит в git:

<!-- run -->
```sh
cd ~/wiki
git config --remove-section merge.flowkit
sed -i '/^# FlowKit merges these files/,/^# End of the FlowKit list\.$/d' .gitattributes
sed -i '/^This project is managed with FlowKit:/d' AGENTS.md
rm -r .flowkit
git status --short
```

<!-- output -->
```
 M .gitattributes
 M AGENTS.md
```

Первая строка убирает драйвер слияния из `.git/config`. Вторая — список файлов, который FlowKit записал в `.gitattributes` между двумя своими строками-комментариями. Третья — строку, которая отправляет агентов в `flowkit open`; если она есть и в вашем `CLAUDE.md`, уберите её и там. В `.flowkit/` только память этой машины, git её игнорирует. Два изменения закоммитьте.

`flowkit.yaml`, `instance.yaml`, `map.yaml` и папки `state/` и `archive/` — ваши данные: имена, ссылки, описания и работы. Сохраните их. Это простой YAML, он читается и без FlowKit, а новая установка подхватит его; если вы удалили папку настроек, она снова попросит `flowkit allow`. В `.secrets/` проекта лежат ключи, которые вы для него сохранили; удалите папку, если их больше никто не читает.

Цель достигнута, когда `command -v flowkit` и `ls ~/.config/systemd/user/flowkit-*.service` ничего не находят, новая сессия агента ничего не говорит о FlowKit, а `git config --get-regexp merge.flowkit` в репозиториях ничего не печатает.

## Что остаётся на машине

Ваши личные папки удаление не трогает:

| Папка | Что в ней |
|---|---|
| `~/.config/flowkit/` | настройки, секреты для всех проектов, всё, что вы разрешили |
| `~/.local/share/flowkit/` | установленные расширения |
| `~/.cache/flowkit/` | скачанные модели поиска, по несколько сотен мегабайт каждая |

Если заданы `FLOWKIT_HOME` или переменные XDG, папки лежат [в другом месте](../contracts/user-folders.md). Если возвращаться не собираетесь, удалите их руками. Вместе с папкой настроек удалятся ваши секреты, и вернуть их будет нечем.

## Если вы забыли про службу

Служба, программа которой исчезла, остаётся включённой. systemd пытается запустить её при каждом входе, не может и после пяти попыток сдаётся. Без `flowkit` уберите её средствами системы — по разу для каждого файла, который показывает `ls ~/.config/systemd/user/flowkit-*.service`:

```sh
systemctl --user disable --now flowkit-board-2e5a060936b0.service
rm ~/.config/systemd/user/flowkit-board-2e5a060936b0.service
systemctl --user daemon-reload
```

Это те же шаги, что делает `service-disable`; на настоящем systemd для этой заметки они не выполнялись. Разрешение, которое сохранил `service-enable`, остаётся в `~/.config/flowkit/` и исчезнет вместе с этой папкой.

## Если вы забыли про настройки git

Репозиторий, где драйвер слияния всё ещё назван, вызовет `flowkit` при следующем слиянии карты или файла состояния. Пример делает слияние с таким `PATH`, где программы нет, во второй копии репозитория, которую не чистили:

<!-- run: fails -->
```sh
cd ~/forgotten
PATH=/usr/bin:/bin git merge --no-edit other
```

<!-- output -->
```
flowkit does not run here
...
Auto-merging robotics/map.yaml
CONFLICT (content): Merge conflict in robotics/map.yaml
Automatic merge failed; fix conflicts and then commit the result.
```

Среди пропущенных строк стоит `flowkit did not merge this file, so git merged it by line`. Там, где обе ветки меняли одни и те же строки, в файле обычные метки git. Неслитым он считается, даже если меток нет. Слияние можно довести до конца, как в любом YAML. Чтобы git дальше обходился без FlowKit, `git merge --abort` сначала вернёт репозиторий в прежний вид:

<!-- run -->
```sh
git merge --abort
git config --remove-section merge.flowkit
git status --short
```

Теперь повторите слияние. Без драйвера git сливает эти файлы построчно и помечает то, что соединить не смог. Две ветки, которые обе добавили заметки в одну карту, могут тогда конфликтовать там, где FlowKit соединил бы их сам. Разрешайте такой конфликт руками и оставляйте обе записи, как в любом YAML. Чтобы вернуть [слияние по записям и полям](../contracts/merging.md), поставьте FlowKit снова и выполните `flowkit setup-git`.
