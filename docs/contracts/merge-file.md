# Что делает команда `flowkit merge-file`?

`flowkit merge-file <base> <ours> <theirs> <path>` сливает три версии одной карты, части состояния или архива и записывает результат на место `<ours>`. Это команда, которую зовёт git; при случае её можно вызвать и самому. `<path>` говорит, что это за файл и, значит, какие правила применять. Содержимое берётся из трёх версий. Пустая версия значит, что файла не было.

Сами правила описаны в [слиянии по полям](merging.md).

## Взять значения одной стороны

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q -b main
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit set robotics works.noise title="Почему шумит энкодер" now="Меняю подшипник, потом отчёт"
flowkit setup-git
git add -A && git commit -qm "Начало"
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

После конфликта в `now` три версии лежат в индексе git. Возьмём значение из вливаемой ветки:

<!-- run -->
```sh
file=robotics/state/works.yaml
git show :1:$file > base.yaml
git show :2:$file > ours.yaml
git show :3:$file > theirs.yaml
flowkit merge-file base.yaml ours.yaml theirs.yaml $file --take theirs
cp ours.yaml $file && rm base.yaml ours.yaml theirs.yaml
git add $file && git commit -qm "Слияние"
```

<!-- output -->
```
path: robotics/state/works.yaml
taken: theirs
resolved:
- field: works.noise.now
  base: Меняю подшипник, потом отчёт
  ours: Отчёт готов
  theirs: Проверяю кабель
```

`--take ours` или `--take theirs` решает только конфликтные поля. Всё остальное сливается как обычно.

## Исходы

| Исход | Код выхода | Ответ | `<ours>` |
|---|---|---|---|
| Всё слилось | 0 | `path` | Результат слияния |
| Конфликт | 1 | `merge_conflict` с `path` и `conflicts` | Результат, в спорных полях наши значения |
| Конфликт с `--take ours` или `--take theirs` | 0 | `path`, `taken`, решённые конфликты в `resolved` | Результат, в спорных полях значения этой стороны |
| Результат добавляет круг зависимостей работ | 1 | `work_cycle` с `path` и `works`, в том числе при `--take` | Не тронут |
| Версия — не годный файл своего вида | 1 | Ошибка чтения | Не тронут |

## Что команда может трогать

Она пишет в файл, путь которого ей даёт другая программа, поэтому пути ограничены:

| Путь | Условие | Иначе |
|---|---|---|
| `<path>` | Один из файлов, которые `setup-git` перечисляет для проекта, где он лежит | `invalid_path`; вне любого проекта — `project_not_found` |
| Три версии | Лежат в том же проекте, но не в `.git`, `.flowkit`, `.secrets` и не в другом проекте внутри него. Или это временные файлы `.merge_file_…`, которые git создаёт в верхней папке репозитория | `invalid_path` |
| Все пути | Не проходят через символическую ссылку и не ведут в папки FlowKit в домашней папке | `invalid_path` |

Разрешение на проект для этого не нужно: команда не отдаёт агенту текстов проекта. Экземпляр, который сейчас не загружается, не мешает слить его файлы. Карта это или список работ, видно по содержимому. Другой файл состояния тогда сливается по полям по общим правилам.
