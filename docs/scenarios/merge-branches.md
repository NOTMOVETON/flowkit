# Как слить ветки git, в которых менялись заметки и состояние?

Сливайте их обычными средствами git. Карты и состояние FlowKit сливает сам, по работам и по полям, поэтому ветки, менявшие разное, сходятся без конфликта. `flowkit init` настраивает это в репозитории git. Клону или проекту, ставшему репозиторием позже, нужен один раз `flowkit setup-git`. Если обе стороны изменили одно поле, вы получите конфликт с именем поля и обоими значениями: запишите нужное и сделайте `git add`.

Участвуете вы или агент с git. Цель: одна ветка, где есть работы и заметки обеих. Начальное состояние: проект — репозиторий git, в `robotics.arm` есть работа `расчёт`, всё закоммичено.

```mermaid
flowchart TD
    merge["git merge"] --> driver{"Драйвер настроен?"}
    driver -->|"нет"| lines["git сливает YAML по строкам"]
    driver -->|"да"| fields{"Одно поле изменено с обеих сторон?"}
    fields -->|"нет"| done["Слито без конфликта"]
    fields -->|"да"| conflict["Конфликт: в файле наше значение, решаете вы"]
```

Конфликт достаётся вам только тогда, когда обе стороны изменили одно поле.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
flowkit set robotics.arm works.расчёт title="Расчёт задержки" status=active
git add -A && git commit -qm "Start"
-->

## Что заставляет git звать FlowKit

Две вещи. `.gitattributes` называет файлы и коммитится как обычный файл:

<!-- run -->
```sh
cat .gitattributes
git config --get merge.flowkit.driver | cut -d';' -f2 | cut -c2-
```

<!-- output -->
```
...
/robotics/arm/state/works.yaml merge=flowkit
...
# End of the FlowKit list.
o=$(flowkit merge-file -- "$@" 2>&1)
```

Последняя строка показывает вызов FlowKit в драйвере слияния этого клона; git не переносит его в другие клоны. Драйвер запускает `flowkit`, поэтому программа должна быть в `PATH` там, где вы сливаете. Без неё, а также когда одну из сторон не прочитать, git сливает файл по строкам, говорит об этом и всегда объявляет конфликт. Устраните причину и повторите слияние этого файла: `git checkout --merge -- <file>`. `connect`, `disconnect` и `upgrade` сами поддерживают список в `.gitattributes`; закоммитьте его вместе с остальным.

Что делать, если настройки в клоне нет, — в [«слить ветки без настройки»](merge-without-setup.md).

## Ветки меняли разное

В ветке `idea` агент пишет, чем занят, и добавляет работу. В основной ветке другой пишет вопрос:

<!-- run -->
```sh
git switch -qc idea
flowkit set robotics.arm works.расчёт now="Считаю худший случай"
flowkit set robotics.arm works.запас title="Нужен ли запас?"
git commit -qam "Idea"
git switch -q -
flowkit set robotics.arm works.расчёт question="Укладываемся ли в 10 мс?"
git commit -qam "Question"
git merge -q idea -m "Merge idea"
flowkit state robotics.arm
```

<!-- output -->
```
...
    расчёт:
      title: Расчёт задержки
      status: active
      question: Укладываемся ли в 10 мс?
      now: Считаю худший случай
      updated: '<date>'
    запас:
      title: Нужен ли запас?
      status: open
...
```

Оба поля `расчёт` и новая работа на месте. Один git сливал бы эти строки YAML как текст.

## Обе изменили одно поле

<!-- run -->
```sh
git switch -qc waiting
flowkit set robotics.arm works.расчёт now="Жду замеров"
git commit -qam "Waiting"
git switch -q -
flowkit state robotics.arm works.расчёт > /dev/null
flowkit set robotics.arm works.расчёт now="Пишу отчёт"
git commit -qam "Report"
git merge waiting -m "Merge waiting" 2>&1 || true
```

<!-- output -->
```
...
error:
  code: merge_conflict
  message: Both sides changed works.расчёт.now in robotics/arm/state/works.yaml. Everything else is merged and these fields keep our values. Set them to what is right, or repeat with take.
  details:
    path: robotics/arm/state/works.yaml
    conflicts:
    - field: works.расчёт.now
      base: Считаю худший случай
      ours: Пишу отчёт
      theirs: Жду замеров
...
```

Git объявляет конфликт в файле. Меток конфликта в файле нет: он полный, правильный и держит наше значение, поэтому FlowKit продолжает с ним работать. Решите, что верно, запишите и завершите слияние:

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт now="Жду замеров, потом отчёт"
git add robotics/arm/state/works.yaml && git commit -qm "Merge waiting"
git status --short
```

<!-- output -->
```
...
target: works.расчёт
status: changed
fields:
  now: Жду замеров, потом отчёт
```

`git status` ничего не печатает: цель достигнута. `set` сразу после смены ветки или слияния может ответить `field_changed`, потому что файл отличается от того, что сессия видела в последний раз. Прочитайте ответ и повторите.

Чтобы взять одну сторону для всех спорных полей разом, или при конфликте в карте, которую `set` не пишет, прогоните слияние заново на трёх версиях, которые хранит git:

```sh
f=robotics/arm/state/works.yaml
git show :1:./$f > base.yaml; git show :2:./$f > ours.yaml; git show :3:./$f > theirs.yaml
flowkit merge-file --take theirs base.yaml ours.yaml theirs.yaml $f
cp ours.yaml $f && rm base.yaml ours.yaml theirs.yaml
git add $f
```

Версии должны лежать внутри проекта. `merge-file` пишет результат во вторую.

Если ветки изменили разные связи работ и вместе получился круг, увидите `work_cycle` с именами работ. Рабочий файл остаётся прежним. В одной из выгруженных версий уберите связь, которая больше не нужна, и повторите `merge-file`. Если файл слился, перенесите его на место, прочтите `flowkit state` и завершите слияние через `git add` и `git commit`. [Что лежит в индексе git](../contracts/merge-conflicts.md#если-получился-круг-работ).

## Файлы заметок и настройки

Заметки git сливает как обычные тексты, и конфликты в них вы разрешаете как в любом файле. Карта берёт более новую редакцию заметки. Если git пришлось соединить два текста, следующий `flowkit check` увидит, что заметка изменена, и `register` запишет результат.

`flowkit.yaml` и `instance.yaml` git тоже сливает по строкам. Если обе ветки подключили по экземпляру, git может оставить в `flowkit.yaml` метки конфликта, и пока они там, FlowKit отказывает во всём проекте с `unresolved_merge`. Откройте файл, оставьте нужное (обычно обе строки) и удалите метки. `setup-git` и `merge-file` с этими двумя файлами не помогут.

То, что FlowKit хранит об этой машине в `.flowkit/`, например что видели сессии, остаётся на ней.

Все правила слияния, включая случай, когда две ветки зарегистрировали по своему файлу, — [в контракте о слиянии](../contracts/merging.md).
