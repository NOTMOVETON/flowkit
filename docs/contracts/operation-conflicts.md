# Что происходит, если состояние меняют, пока идёт операция?

Пока операция работает, ничего не заблокировано, и другие сессии занимаются своим. Когда она заканчивается, FlowKit объединяет её новое состояние с тем, что изменилось за это время, по полям. Если обе стороны изменили одно и то же поле, не записывается ничего, вызов кончается отказом `state_changed`, и его можно просто повторить.

Что операция получает и возвращает, сказано в [контракте вызова](operation-call.md), что будет при [повторе того же запроса](operation-repeat.md) — отдельно.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/contracts lab/operations
echo "Подбери поправку операцией fit." > lab/measure.md
cat > lab/extension.yaml <<'Y'
format: 2
id: lab
version: 1.0.0
description: Измерения на стенде
skills:
  measure: {description: Подобрать поправку датчика, instructions: measure.md, operations: [fit]}
state:
  stand: {kind: document, schema: contracts/stand.yaml}
operations:
  fit:
    description: Подобрать поправку датчика
    inputs: contracts/sensor.yaml
    outputs: contracts/fit.yaml
    handler: operations/fit.py
    timeout: 90
Y
echo 'properties: {sensor: {type: string}}' > lab/contracts/sensor.yaml
echo 'properties: {offset: {type: number}, runs: {type: number}, owner: {type: string}}' > lab/contracts/stand.yaml
printf 'required: [offset]\nproperties: {offset: {type: number}}\n' > lab/contracts/fit.yaml
cat > lab/operations/fit.py <<'P'
import json, pathlib, sys, time
request = json.load(sys.stdin)
stand, folder = request["state"]["stand"], pathlib.Path(request["system"]["folder"])
pause, file = folder / "pause", folder / "state" / "stand.yaml"
if pause.exists():
    before = file.read_text()
    pause.unlink()
    end = time.monotonic() + 80
    while file.read_text() == before and time.monotonic() < end:
        time.sleep(0.05)
stand["offset"] = 0.4
stand["runs"] = stand.get("runs", 0) + 1
json.dump({"result": {"offset": 0.4}, "state": {"stand": stand}}, sys.stdout)
P
flowkit connect ./lab robotics/lab
flowkit approve --path ./lab
flowkit call robotics.lab fit '{sensor: left}' --request-id fit-left
touch robotics/lab/pause
-->

## Путь одного вызова

```mermaid
sequenceDiagram
    participant k as FlowKit
    participant o as Операция
    participant s as Другая сессия
    Note over k: читает под блокировкой
    k->>o: состояние и входные данные
    s->>k: set другого поля
    o-->>k: новое состояние
    Note over k: пишет под блокировкой
```

Блокировка проекта держится только на чтении и на записи. Модель, считающая минуту, никому не мешает.

## Изменения разных полей складываются

Здесь операция `fit` считает поправку датчика и свои запуски в `runs` (один запуск уже был). Вызов уходит в фон, и до его конца меняется другое поле:

<!-- run -->
```sh
flowkit call robotics.lab fit --request-id second > answer.txt &
while [ -e robotics/lab/pause ]; do sleep 0.1; done   # операция убирает этот файл, когда начинает работу
flowkit set robotics.lab stand owner="Аня"
wait $! && cat answer.txt
flowkit state robotics.lab stand
```

<!-- output -->
```
...
offset: 0.4
saved:
- stand
instance: robotics.lab
state:
  stand:
    offset: 0.4
    runs: 2
    owner: Аня
```

Есть оба изменения. Операция вернула документ без `owner` и всё же его не стёрла. FlowKit сравнивает три версии каждой части: **что операция получила**, **что лежит сейчас** и **что она вернула**. Поле, изменённое только одной стороной, берёт это изменение. Правила для списков, записей и вложенных объектов те же, что при [слиянии двух веток](merging.md). Перед записью результат ещё раз проверяется по контрактам.

## Одно и то же поле — отказ

<!-- setup
touch robotics/lab/pause
-->

<!-- run: fails -->
```sh
flowkit call robotics.lab fit --request-id third > answer.txt 2>&1 &
while [ -e robotics/lab/pause ]; do sleep 0.1; done
flowkit set robotics.lab stand runs=10 > /dev/null
wait $! || { cat answer.txt; false; }
```

<!-- output -->
```
error:
  code: state_changed
  message: Others changed stand.runs while the operation ran. The state is as they left it; repeat the call.
  details:
    instance: robotics.lab
    conflicts:
    - part: stand
      field: runs
      base: 2
      ours: 10
      theirs: 3
```

В `conflicts` `base` — значение, которое получила операция, `ours` — то, что лежит сейчас, `theirs` — то, что она вернула. `field` — путь в части.

После `state_changed`:

- из ответа не записано **ничего**, даже поля без конфликта, и результат потерян;
- состояние такое, каким его оставили другие;
- квитанции нет, поэтому повторите вызов с тем же ключом — операция возьмёт новое состояние;
- файлы, записанные операцией, и всё прочее, что она сделала вне состояния, остаётся сделанным.

<!-- run -->
```sh
flowkit call robotics.lab fit --request-id third
flowkit state robotics.lab stand
```

<!-- output -->
```
offset: 0.4
saved:
- stand
instance: robotics.lab
state:
  stand:
    offset: 0.4
    runs: 11
    owner: Аня
```

Тот же код без `conflicts`, только с `instance`, приходит, если сам экземпляр уже не тот, для которого операция стартовала: его отключили, подключили заново, либо у расширения теперь другая версия или, у установленного, другое содержимое.

Часто вызываемая операция должна менять мало полей и возвращать только части, которые меняет. Счётчик, растущий при каждом запуске, как `runs`, конфликтует, едва два запуска пересеклись.

**Что сессия видела.** Поля, изменённые операцией, считаются виденными вызвавшей сессией, и она может заменить их через [`set`](set-state.md) без [`field_changed`](field-changed.md). Остальные поля той же части — нет.

## Перенос состояния на новую версию

`migrate` новой версии расширения устроен иначе: пока состояние переезжает, менять его нельзя никому. Он идёт во время `flowkit upgrade`, который всё это время держит блокировку проекта, и остальные команды ждут. Все переносы всех экземпляров выполняются и проверяются до записи первого файла, так что объединять нечего, а ошибка не меняет ничего. Остальное — в [обновлении расширений](upgrading-extensions.md).

## Чего FlowKit не гарантирует

- **Порядка.** Две одновременные операции записывают результаты в том порядке, в каком заканчиваются.
- **Резервирования.** Отсутствие конфликта говорит лишь, что поле никто не менял за это время, а не что результат имеет смысл рядом с другими изменениями.
- **Одной записи для нескольких частей.** Части пишутся по очереди. Если машина остановится между ними, сохранится только часть изменений, а квитанции не будет.
