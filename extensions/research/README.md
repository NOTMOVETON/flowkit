# Исследования · `research@0.6.0`

Русскоязычное расширение для FlowKit 0.7.0 с `core@0.3.6`, который устанавливается при `init`. Профиль `investigate` отвечает на ограниченный вопрос и возвращает точные редакции свидетельств. `inspect-source` проверяет источник, `prototype` проводит изолированный опыт, `synthesize` сопоставляет наблюдения. Навыки можно читать отдельно; открытие сессии не запускает исследование.

## Создание лаборатории

Из корня пакета запустите в Bash. Пример использует отдельный workspace и новый каталог проекта.

```bash
demo="$(mktemp -d)"
flowkit init "$demo/workspace"
fk() { flowkit --workspace "$demo/workspace" "$@"; }
fk install "$PWD"
fk project templates research@0.6.0
fk project create research@0.6.0 laboratory lab "$demo/lab"
# При необходимости уточните условия владельца в "$demo/lab/method.md".
fk register "$demo/lab"
```

В существующем workspace пропустите `init` и укажите его путь. Шаблон `laboratory` задаёт место для наблюдений и отчётов. `project create` читает установленный снимок, подставляет ID в `AGENTS.md` и создаёт `instance.yaml`, `map.yaml` и `work/tree.yaml`. `method.md` принадлежит лаборатории: в нём уточняют разрешённые данные, среду и условия опытов. Место публикации определяет поручение. В шаблоне роль `observations` принимает `research.observation@0.6.0` в `observations/`, роль `reports` — `research.report@0.6.0` в `reports/`. `placement context` показывает правила и заготовку для каждого типа; шаблон проекта не создаёт этих материалов.

## Пример: сравнить выдачу для `ORWELL` и `Orwell`

```bash
fk processes lab
fk skill children lab investigate
fk skill view lab investigate contract
fk session open lab --skill investigate
```

Сохраните ключ сессии (`Session` в ответе) в `SESSION`. Создайте назначение из пяти входов; каталог содержит только две записи, а приложение не проверяется.

```bash
cat > "$demo/question.yaml" <<'YAML'
name: comparison
title: Сравнить выдачу для ORWELL и Orwell
current_state: Подготовлены вопрос, данные и критерий для проверки в модели.
assignment:
  skill: investigate
  inputs:
    question: {text: 'Совпадают ли результаты для ORWELL и Orwell?'}
    scope: {text: 'Только локальная модель, не работающая библиотека.'}
    sources: {text: 'Orwell → book-1; Wells → book-2.'}
    criterion: {text: 'У обоих запросов единственный результат book-1.'}
    destination:
      data: {instance: lab, path: reports/comparison.md, type: research.report@0.6.0}
  result: Ответ по модели, ограничение и точные редакции отчёта и наблюдения.
  return: Вернуть экземпляр, путь и ID@VERSION каждого сохранённого материала.
YAML
fk work create lab --id comparison --input-file "$demo/question.yaml" --session "$SESSION"
fk work instructions lab comparison --session "$SESSION"
fk work start lab comparison --session "$SESSION"
fk skill view lab investigate.prototype contract
fk skill instructions lab investigate.prototype --pointer /task
python3 - <<'PY'
catalog = [('Orwell', 'book-1'), ('Wells', 'book-2')]
for query in ('ORWELL', 'Orwell'):
    print(query, [book for name, book in catalog if name.casefold() == query.casefold()])
PY
```

Ожидаемый вывод опыта: `ORWELL ['book-1']` и `Orwell ['book-1']`. Это свидетельство о двух запросах в модели с `casefold()`, а не проверка работающей библиотеки. Запишите фактический исход после запуска.

```bash
fk placement context lab --role observations --type research.observation@0.6.0
fk material open lab observations/casefold.md --session "$SESSION"
mkdir -p "$demo/lab/observations"
cat > "$demo/lab/observations/casefold.md" <<'MD'
# Выдача для двух записей фамилии в модели

Набор: `Orwell → book-1; Wells → book-2`. В Python 3 оставляем записи,
для которых `name.casefold() == query.casefold()`.

`ORWELL` вернул `['book-1']`, `Orwell` вернул `['book-1']`.
Опыт не запускался в библиотечном приложении.
MD
printf 'attributes: {origin: model}\n' > "$demo/observation.yaml"
fk material save lab observations/casefold.md --metadata-file "$demo/observation.yaml" --session "$SESSION"
```

Из квитанции возьмите ID и версию наблюдения в `OBS_ID` и `OBS_VERSION`. Не подставляйте примерный ID. Сохраните отчёт со связью на эту редакцию:

```bash
fk placement context lab --role reports --type research.report@0.6.0
fk material open lab reports/comparison.md --session "$SESSION"
mkdir -p "$demo/lab/reports"
cat > "$demo/lab/reports/comparison.md" <<MD
# ORWELL и Orwell нашли одну и ту же книгу в модели

На наборе из двух записей оба запроса вернули единственный результат book-1.
Критерий выполнен по наблюдению $OBS_ID@$OBS_VERSION.
Для повторения примените casefold() к запросу и фамилии перед сравнением.
Вывод не относится к выдаче приложения, другим наборам или раскладкам.
MD
cat > "$demo/report.yaml" <<YAML
attributes: {evidence_origin: model}
relations:
  - relation: core.based_on@0.3.0
    target: {kind: note, id: '$OBS_ID', version: $OBS_VERSION}
YAML
fk material save lab reports/comparison.md --metadata-file "$demo/report.yaml" --session "$SESSION"
```

Из последней квитанции возьмите ID и версию отчёта в `REPORT_ID` и `REPORT_VERSION`. Если проверка состоялась и адреса доступны заказчику, верните ответ и обе точные редакции в результате работы:

```bash
cat > "$demo/answer.yaml" <<YAML
text: 'В модели оба запроса нашли book-1; приложение не проверено. В lab доступны reports/comparison.md и observations/casefold.md.'
materials: ['$REPORT_ID@$REPORT_VERSION', '$OBS_ID@$OBS_VERSION']
YAML
fk close comparison --project lab --outcome-file "$demo/answer.yaml" --session "$SESSION"
```

Для повторного чтения содержания используйте `fk read lab ID@VERSION --session "$SESSION"`. Не перечитывайте материал для проверки номера редакции: используйте квитанцию сохранения. В рабочих файлах нет служебной шапки. Для состояния работ используйте `fk work overview lab` и `fk work show lab comparison`, а не чтение дерева `format: 2` или карты материалов.

## Что передать отдельному исполнителю

Если опыт выполняет тот же агент, ему достаточно исходного задания и методики шага. Для отдельного назначения прочитайте `skill view PROJECT PATH contract` у `investigate` или `prototype`; у `inspect-source` и `synthesize` используйте `skill brief`. Передайте ребёнку конкретные входы по полному пути вхождения и условия возврата, а не только ссылку на родителя. Отдельная работа получает `--parent WORK`, исполнитель — свой ключ сессии и `work instructions PROJECT CHILD --session KEY`. CLI проверяет наличие полей, а исполнитель — их достаточность и совместимость с правилами.

## Вызов из другого проекта

Подключение не требует конкретного пакета заказчика. Проект вызова задаёт свой `baseline`, связывает выбранный псевдоним `connections` с зарегистрированной лабораторией и объявляет применение с `target: connection:ALIAS/investigate`. Найдите полный путь `PATH` через `flowkit skill children PROJECT PARENT_PATH`; прочитайте `flowkit skill view PROJECT PATH contract`. Сохраните поручение в дереве `PROJECT`, указав найденный путь в `assignment.skill`. Полное применение читайте через `flowkit session open PROJECT --skill PATH`. Для вложенных шагов используйте `skill children PROJECT PATH`: `inspect-source`, `prototype` и `synthesize` получают свои входы и условия возврата по фактическим путям.

У внешнего задания `baseline` и маршрут предков принадлежат **проекту вызова**. Условия его подключения дополняют методику; обязательные условия самой лаборатории берутся из её `method.md` и действуют и при местном запуске, и при внешнем вызове со всеми шагами. Если правила ветви лаборатории ограничивают внешние поручения, включите их в лабораторный `method.md`, а не в правила заказчика; при смене ветви перепроверьте их.

Проект вызова не становится получателем по умолчанию. Для сохранённого поручения исполнитель открывает дочернюю сессию в `PROJECT`, читает `work instructions PROJECT WORK --session KEY` и использует её ключ для разрешённых действий по согласованному адресу (например, `material open lab …` и `material save lab …`). Маршрут не даёт обратного доступа и не объединяет области знаний. Если согласованное место не принимает точный тип или путь, сообщите о препятствии, не публикуйте в другом месте.
