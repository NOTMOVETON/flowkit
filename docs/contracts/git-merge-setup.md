# Что нужно git, чтобы сливать карты и состояние по полям?

Нужны две вещи: строки в `.gitattributes`, которые называют файлы FlowKit, и драйвер слияния в локальных настройках репозитория, то есть команда, которую git зовёт для этих файлов. Обе ставит `flowkit setup-git`. `flowkit init` делает то же, если проект лежит в репозитории git. Первая половина попадает в git, вторая — нет, поэтому после клонирования `setup-git` надо выполнить заново.

```mermaid
flowchart TD
    m["git merge"] --> a{"Файл назван<br/>в .gitattributes?"}
    a -- "нет" --> lines["git сливает по строкам"]
    a -- "да" --> c{"Драйвер есть в настройках<br/>репозитория?"}
    c -- "нет" --> lines
    c -- "да" --> p{"git находит flowkit<br/>в PATH?"}
    p -- "нет" --> fall["git сливает по строкам<br/>и объявляет конфликт"]
    p -- "да" --> f["flowkit merge-file<br/>сливает по полям"]
    f -- "не смог слить" --> fall
```

Схема показывает три условия: по полям файл сливается, только когда выполнены все три и сама команда справилась.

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
driver: 'set -- %O %A %B %P; o=$(flowkit merge-file -- "$@" 2>&1); s=$?; case $s in 126|127) o=''flowkit does not run here'';; esac; printf ''%%s\n'' "$o" >&2; nl=$(printf ''\n.''); nl=${nl%%.}; case "$s:$o" in 0:*|1:"error:${nl}  code: merge_conflict${nl}"*|1:"error:${nl}  code: work_cycle${nl}"*) ;; *) git merge-file -L ours -L base -L theirs -- "$2" "$1" "$3"; if [ "$?" -le 127 ]; then echo ''flowkit did not merge this file, so git merged it by line.'' >&2; else echo ''Neither flowkit nor git could merge this file.'' >&2; fi; printf ''%%s%%s\n'' ''Finish it by hand, or remove the cause and repeat in the top folder of the repository: git checkout --merge --'' "$(git rev-parse --sq-quote "$4")" >&2; s=1;; esac; exit $s'
# FlowKit merges these files by record and field. The command setup-git keeps this list.
/robotics/archive/works.yaml merge=flowkit
/robotics/map.yaml merge=flowkit
/robotics/state/works.yaml merge=flowkit
# End of the FlowKit list.
```

| Куда | Что | Попадает в git |
|---|---|---|
| `.gitattributes` в папке проекта | По строке на каждую карту, файл состояния и файл архива каждого экземпляра, между двумя строками-комментариями. Строки вне них ваши, их FlowKit не трогает | Да |
| `.gitignore` в папке проекта | Строку `.flowkit/`, если её нет; тогда в ответе `gitignore_updated`, а если файл не читается — `gitignore_problem` | Да |
| Локальные настройки репозитория | `merge.flowkit.name` и `merge.flowkit.driver` — команда, которую зовёт git | Нет: git никогда не берёт команду из клона |

## Что попадает в список

- Названы и файлы, которых ещё нет, поэтому первая работа в ветке уже под защитой.
- [Выключенных частей состояния](state-parts.md) и мест вне проекта в списке нет.
- У сломанного экземпляра расширение может быть неизвестно. Тогда перечисляются все YAML-файлы из его папок состояния и архива.
- Проект может быть папкой внутри большего репозитория. Тогда `.gitattributes` лежит в папке проекта, и git находит его и там.

## Когда повторять команду

`connect`, `disconnect` и `upgrade` обновляют список сами, если он в проекте уже есть. После `upgrade`, изменившего список, в ответе есть `gitattributes_updated: true`. Если обновить не удалось, команда всё равно выполнена, а в ответе есть `git_problem`: запустите `setup-git` ещё раз.

Больше список ничто не меняет. Запускайте `setup-git` сами после изменения `places` и после включения части состояния. Команду можно повторять когда угодно. `changed: false` значит, что список уже был верным, а команда драйвера в настройках обновляется при каждом вызове. После обновления FlowKit повторите `setup-git`, чтобы репозиторий получил новую команду.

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

## Когда git не может слить по полям

git запускает `flowkit` через `PATH`. Если его не запустить или он не может слить файл, например одна из сторон — негодный YAML или файл более нового формата, тот же драйвер отдаёт файл git для слияния по строкам. Он печатает причину (`flowkit does not run here`, если программы нет) и сообщает, удалось ли слияние по строкам. Git объявляет конфликт, даже когда строки сошлись, чтобы никто не закоммитил файл не глядя. Где они не сошлись, в файле стоят [метки git](merge-marks.md). Закончите файл руками или устраните причину и повторите слияние: `git checkout --merge -- <file>`.

Драйвер оставляет git разрешать конфликт, который FlowKit уже объявил с кодом `merge_conflict` или `work_cycle`. Что в этих случаях лежит в файле и как сохранить обе стороны, описано в [конфликтах слияния](merge-conflicts.md).
