# Что будет, если повторить вызов операции?

Вызов с тем же `--request-id` и тем же содержимым выполняется один раз: повтор получает первый ответ с `replayed: true`. Тот же номер с другим содержимым отклоняется. Если обработчик завершился ошибкой или его результат не удалось сохранить, повтор запускает операцию заново.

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
echo 'properties: {offset: {type: number}, runs: {type: number}}' > lab/contracts/stand.yaml
printf 'required: [offset]\nproperties: {offset: {type: number}}\n' > lab/contracts/fit.yaml
cat > lab/operations/fit.py <<'P'
import json, sys
stand = json.load(sys.stdin)["state"]["stand"]
stand["offset"] = 0.4
stand["runs"] = stand.get("runs", 0) + 1
json.dump({"result": {"offset": 0.4}, "state": {"stand": stand}}, sys.stdout)
P
flowkit connect ./lab robotics/lab
flowkit approve --path ./lab
-->

## Один и тот же запрос дважды

Операция `fit` из примера считает поправку датчика и свои запуски в состоянии. Вызывающий шлёт один запрос дважды, как агент, который не знает, не потерялся ли первый ответ:

<!-- run -->
```sh
flowkit call robotics.lab fit '{sensor: left}' --request-id fit-left
flowkit call robotics.lab fit '{sensor: left}' --request-id fit-left
flowkit state robotics.lab stand
```

<!-- output -->
```
offset: 0.4
saved:
- stand
offset: 0.4
saved:
- stand
replayed: true
instance: robotics.lab
state:
  stand:
    offset: 0.4
    runs: 1
```

`runs` равен 1: второй вызов операцию не запускал, а вернул сохранённый ответ и добавил `replayed: true`.

```mermaid
flowchart TD
    a["Вызов с номером запроса"] --> b{"Есть квитанция с этим номером?"}
    b -->|"нет"| run["Запустить операцию"]
    b -->|"да, то же содержимое"| replay["Вернуть сохранённый ответ"]
    b -->|"да, другое содержимое"| conflict["request_id_conflict"]
    run -->|"успех"| save["Записать состояние и квитанцию"]
    run -->|"ошибка"| none["Квитанции нет"]
```

## Номер

`--request-id` выбирает вызывающий. Допустимо от 1 до 256 печатных символов, среди них хотя бы один непробельный. Иначе ответом будет `invalid_request_id` или `schema_validation`. Используйте прежний номер, когда хотите получить потерянный ответ. Для нового дела берите новый.

Номера принадлежат [сессии](session-keys.md). Две сессии могут взять один и тот же номер, и ни одна не получит ответ другой. У операций и [поручений](assignments.md) тоже отдельные номера.

Для повтора должны совпасть адрес, операция, входные данные, `--from`, версия и содержимое расширения. Порядок полей входных данных не важен. Если операция запрашивает [режим вызова](contract-system-fields.md), он тоже должен совпасть. Тот же номер с другим содержимым даёт `request_id_conflict`. Код не запускается, квитанция и состояние остаются прежними.

<!-- run: fails -->
```sh
flowkit call robotics.lab fit '{sensor: right}' --request-id fit-left
```

<!-- output -->
```
error:
  code: request_id_conflict
  message: This request_id already belongs to a different request.
  details:
    request_id: fit-left
```

В [рабочем режиме](../concepts/working-mode.md) перед вызовом FlowKit считает контрольную сумму тех же файлов, которые [вошли бы в установленную версию](installing-extensions.md). Поправили обработчик или вспомогательный модуль, оставив `version` прежней, значит, для следующей пробы нужен новый номер. Это касается и правки инструкции, даже когда сам код не менялся. [Почему учитывается вся папка](../decisions/operation-receipts.md).

## Что за ответ возвращается

Ответ того самого момента: с сегодняшним состоянием он не сверяется и секреты операции не ищутся. Но проверяется заново, что экземпляр на месте, его состояние читается, проект и код расширения разрешены, а вызывающему расширение видно.

FlowKit сохраняет состояние вместе с квитанцией. Если добавление или фиксация квитанции в базе не удались, FlowKit откатывает файлы состояния, а повтор запускает операцию с прежними данными. [Ошибки записи и пределы отката](operation-failure.md#сбой-записи-состояния). Квитанции лежат в `.flowkit/store.sqlite3` проекта и не устаревают. Кто удалит эту папку, удалит и их.

Два одновременных вызова с одним номером не выполняются оба. Второй ждёт конца первого и получает его ответ; если первый не удался, выполняется второй.

## Операции, запущенные правилом на изменение

Операцию может запустить и [изменение заметки](change-rules.md). Вызывающего с номером тут нет, и FlowKit вместо номера берёт текст заметки: для одного текста операция выполняется один раз. После каких ошибок она запускается снова, сказано в [событиях правил](rule-triggers.md#незарегистрированную-правку-показывают-снова-а-операция-идёт-один-раз), а что она получает и что происходит с её файлами — в [операции по правилу](rule-operations.md).

## Чего это не гарантирует

**Ровно одного раза для действий вовне.** Если операция отправила сообщение и упала, или машина остановилась до сохранения ответа, следующий вызов с тем же номером отправит его снова. Если внешний сервис принимает номер запроса, передавайте и ему.
