# Что делать, если git оставил в файле метки конфликта?

Метки `<<<<<<<` и `>>>>>>>` появляются, когда git сливал файл по строкам. FlowKit их не чинит и не убирает. В карте или файле состояния они отключают весь экземпляр, в `instance.yaml` — тоже только его, а в `flowkit.yaml` — весь проект. Код ошибки во всех случаях один: `unresolved_merge`. Что делать, зависит от файла.

```mermaid
flowchart TD
    q{"В каком файле метки?"}
    q -- "карта, состояние, архив" --> s["Отключён экземпляр.<br/>Настроить git и слить<br/>файл заново"]
    q -- "instance.yaml" --> i["Отключён экземпляр.<br/>Исправить руками"]
    q -- "flowkit.yaml" --> p["Недоступен весь проект.<br/>Исправить руками"]
```

## Карта или файл состояния

Так бывает, когда драйвер слияния FlowKit в репозитории не настроен или не смог слить файл по полям ([что нужно git](git-merge-setup.md)). Экземпляр [отключается целиком](broken-instances.md) с причиной `unresolved_merge`: ни его карте, ни состоянию верить нельзя. Другие экземпляры работают.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q -b main
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit set robotics works.noise title="Почему шумит энкодер" question="Откуда шум?" open+="Где экран?" open+="Какой датчик точнее?" now="Меняю подшипник"
flowkit setup-git
git add -A && git commit -qm "Начало"
git config --local --remove-section merge.flowkit
git checkout -qb cable
flowkit state robotics
flowkit set robotics works.noise now="Проверяю кабель"
git commit -qam "Кабель"
git checkout -q main
flowkit state robotics
flowkit set robotics works.noise now="Отчёт готов"
git commit -qam "Готово"
git merge -q cable || true
-->

<!-- run: fails -->
```sh
flowkit state robotics
```

<!-- output -->
```
error:
  code: broken_instance
  message: 'robotics is disabled: Unresolved git merge in robotics/state/works.yaml. In the project folder either run flowkit setup-git and then: git checkout --merge -- robotics/state/works.yaml. Or write the three versions (git show :1:./robotics/state/works.yaml, :2: and :3:; without the first, an empty file) into files of the project, run flowkit merge-file <base> <ours> <theirs> robotics/state/works.yaml and put the result in its place. If the marks are committed already, keep what is right in the file and delete the lines with the marks.'
...
```

Пока git хранит версии обеих веток, можно настроить драйвер слияния и слить этот файл заново. Если FlowKit прочтёт все версии, получится слитый файл или конфликт без меток.

<!-- run -->
```sh
flowkit setup-git > /dev/null
git checkout --merge -- robotics/state/works.yaml > /dev/null 2>&1 || true
flowkit state robotics works.noise
```

<!-- output -->
```
instance: robotics
state:
  works.noise:
    title: Почему шумит энкодер
    status: open
    question: Откуда шум?
    open:
    - Где экран?
    - Какой датчик точнее?
    now: Отчёт готов
    updated: '2026-12-31'
```

Без настройки драйвера можно записать три версии в файлы проекта и вызвать [`merge-file`](merge-file.md) самому. Если файл создали в обеих ветках и общего предка у него нет, для первой версии возьмите пустой файл. Если метки уже попали в коммит, оставьте нужные строки и удалите метки вручную.

Если убрать метки руками, помните: годный YAML-файл, в котором потеряна одна сторона, для FlowKit выглядит здоровым.

## flowkit.yaml и instance.yaml

Эти файлы FlowKit не сливает своим способом. Это настройки, которые люди и агенты правят руками, поэтому git сливает их по строкам, а конфликт может решить только тот, кто знает замысел. Обычный случай: каждая ветка подключила свой экземпляр, и обе добавили строку в одно место.

<!-- setup
flowkit setup-git
git add -A && git commit -qm "Слияние"
git checkout -qb fork
flowkit connect core robotics/arm
git add -A && git commit -qm "Рука"
git checkout -q main
flowkit connect core cooking
git add -A && git commit -qm "Кухня"
git merge -q fork || true
-->

<!-- run: fails -->
```sh
tail -n 7 flowkit.yaml
flowkit status
```

<!-- output -->
```
instances:
  - robotics
<<<<<<< HEAD
  - cooking
=======
  - robotics/arm
>>>>>>> fork
error:
  code: unresolved_merge
...
```

Сообщение само говорит, что делать, и это не то, что для карт и состояния: `setup-git` эти файлы не перечисляет, а `merge-file` отказывает с `invalid_path`. Откройте файл, оставьте нужное (для подключённых экземпляров обычно обе строки) и уберите метки:

<!-- run -->
```sh
sed -i -e '/^<<<<<<< /d' -e '/^=======$/d' -e '/^>>>>>>> /d' flowkit.yaml
cat flowkit.yaml
flowkit setup-git > /dev/null
git add -A && git commit -qm "Слияние"
```

<!-- output -->
```
format: 2
description: Личная вики
instances:
  - robotics
  - cooking
  - robotics/arm
```

`setup-git` здесь нужен: `.gitattributes` тоже слит по строкам, а список должен называть файлы всех подключённых сейчас экземпляров. Проверьте результат командой `flowkit status`, она называет каждый неработающий экземпляр, а исправленный `instance.yaml` — командой `flowkit rules <instance> --check`.
