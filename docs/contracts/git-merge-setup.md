# Что нужно git, чтобы сливать карты и состояние по полям?

Нужны две вещи: строки в `.gitattributes`, которые называют файлы FlowKit, и драйвер слияния в локальных настройках репозитория, то есть команда, которую git зовёт для этих файлов. Обе ставит `flowkit setup-git`. `flowkit init` делает то же, если проект лежит в репозитории git. Первая половина попадает в git, вторая — нет, поэтому после клонирования `setup-git` надо выполнить заново.

```mermaid
flowchart TD
    m["git merge"] --> a{"Файл назван<br/>в .gitattributes?"}
    a -- "нет" --> lines["git сливает по строкам"]
    a -- "да" --> c{"Драйвер есть в настройках<br/>репозитория?"}
    c -- "нет" --> lines
    c -- "да" --> p{"git находит flowkit<br/>в PATH?"}
    p -- "нет" --> ours["Конфликт, в файле<br/>только наша версия"]
    p -- "да" --> f["flowkit merge-file<br/>сливает по полям"]
```

Схема показывает три условия: по полям файл сливается, только когда выполнены все три.

## Что записывает setup-git

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q -b main
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
printf '# Задержки\n\nШина CAN отвечает за 2 мс.\n' > robotics/latency.md
flowkit register robotics latency.md --about "Задержки шин"
flowkit set robotics works.noise title="Почему шумит энкодер" now="Собираю измерения"
-->

<!-- run -->
```sh
flowkit setup-git
cat .gitattributes
```

<!-- output -->
```
attributes: /home/you/wiki/.gitattributes
changed: false
files:
- robotics/archive/works.yaml
- robotics/map.yaml
- robotics/state/works.yaml
driver: flowkit merge-file -- %O %A %B %P
# FlowKit merges these files by record and field. The command setup-git keeps this list.
/robotics/archive/works.yaml merge=flowkit
/robotics/map.yaml merge=flowkit
/robotics/state/works.yaml merge=flowkit
# End of the FlowKit list.
```

| Куда | Что | Попадает в git |
|---|---|---|
| `.gitattributes` в папке проекта | По строке на каждую карту, файл состояния и файл архива каждого экземпляра, между двумя строками-комментариями. Строки вне них ваши, их FlowKit не трогает | Да |
| Локальные настройки репозитория | `merge.flowkit.name` и `merge.flowkit.driver` — команда, которую зовёт git | Нет: git никогда не берёт команду из клона |

## Что попадает в список

- Названы и файлы, которых ещё нет, поэтому первая работа в ветке уже под защитой.
- [Выключенных частей состояния](state-parts.md) и мест вне проекта в списке нет.
- У сломанного экземпляра расширение может быть неизвестно. Тогда перечисляются все YAML-файлы из его папок состояния и архива.
- Проект может быть папкой внутри большего репозитория. Тогда `.gitattributes` лежит в папке проекта, и git находит его и там.

## Когда повторять команду

`connect` и `disconnect` обновляют список сами, если он в проекте уже есть. Если это не удалось, экземпляр всё равно подключён, а в ответе есть `git_problem`: запустите `setup-git` ещё раз.

Больше список ничто не меняет. Запускайте `setup-git` сами после обновления, которое добавило часть состояния, после изменения `places` и после включения части. Команду можно повторять когда угодно: `changed: false` значит, что список уже был верным.

| Код ошибки | Причина |
|---|---|
| `not_a_repository` | Репозитория git нет |
| `git_failed` | Другой сбой git или вызов git дольше 30 секунд. В сообщении текст от git |

## После клонирования не хватает второй половины

Настройки git не копирует, и тогда он молча сливает по строкам. Пока `.gitattributes` просит драйвер слияния, а репозиторий его не знает, `flowkit status` показывает `git_hint`, а при входе в проект есть раздел "Git needs a setup".

<!-- setup
git add -A && git commit -qm "Начало"
git config --local --remove-section merge.flowkit
-->

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
...
git_hint: '.gitattributes asks for the merge driver of FlowKit, but git does not know it on this machine, so maps and state would be merged line by line. Run: flowkit setup-git'
...
```

## Когда git не находит flowkit

git запускает `flowkit` через `PATH`. Если во время слияния такой программы нет, он печатает `not found` и объявляет конфликт. Но в файле остаётся только **наша** версия: ничего из другой ветки в нём нет, и отметок тоже. Сделайте `flowkit` доступным и повторите слияние этого файла: `git checkout --merge -- <file>`.

Что именно делает драйвер слияния, описано в [способе слияния по полям](merging.md).
