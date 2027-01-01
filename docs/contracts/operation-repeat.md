# Что будет, если повторить вызов операции?

Вызов с тем же `--request-id` и тем же содержимым выполняется один раз: повтор получает первый ответ с `replayed: true`. Тот же ключ с другим содержимым отклоняется. Вызов, кончившийся ошибкой, не запоминается, и повтор запускает операцию заново.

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
    a["Вызов с ключом запроса"] --> b{"Есть квитанция с этим ключом?"}
    b -->|"нет"| run["Запустить операцию"]
    b -->|"да, то же содержимое"| replay["Вернуть сохранённый ответ"]
    b -->|"да, другое содержимое"| conflict["request_id_conflict"]
    run -->|"успех"| save["Записать состояние и квитанцию"]
    run -->|"ошибка"| none["Квитанции нет"]
```

## Ключ

`--request-id` выбирает вызывающий: от 1 до 256 печатных символов, не одни пробелы, иначе `invalid_request_id` или `schema_validation`. На каждое новое дело берите новый ключ, прежний — только чтобы получить потерянный ответ. Ключи принадлежат [сессии](session-keys.md): две сессии могут взять один и тот же и не мешать друг другу. По той же причине новая сессия не получит ответ старой. Ключи операций и ключи [поручений](assignments.md) тоже раздельны.

**Тот же запрос** — это тот же адрес, операция, входные данные и `--from`, а также та же версия расширения, а для установленного — то же содержимое. Порядок входных данных не важен. Тот же ключ с любым другим отличием отклоняется, иначе вызывающий получил бы ответ на другой вопрос:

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

Где это подводит: правки расширения в [рабочем режиме](../concepts/working-mode.md) не замечаются, у такой папки нет постоянного содержимого. Пока `version` в манифесте прежняя, ключ, использованный до правки, даёт ответ старого кода с `replayed: true`. Берите новый ключ на каждую пробу.

## Что за ответ возвращается

Ответ того самого момента: с сегодняшним состоянием он не сверяется и секреты операции не ищутся. Но проверяется заново, что экземпляр на месте, его состояние читается, проект и код расширения разрешены, а вызывающему расширение видно.

Квитанция пишется вместе с состоянием: ответ с `saved` можно повторить, а состояние без квитанции получается, только если машина остановилась ровно в этот миг. Квитанции лежат в `.flowkit/store.sqlite3` проекта и не устаревают. Кто удалит эту папку, удалит и их.

Два одновременных вызова с одним ключом не выполняются оба. Второй ждёт конца первого и получает его ответ; если первый не удался, выполняется второй.

## Операции, запущенные правилом на изменение

Операцию может запустить и [изменение заметки](change-rules.md). Вызывающего с ключом тут нет, и FlowKit вместо ключа берёт текст заметки: для одного текста операция выполняется один раз.

- Состояние передаётся, объединяется и записывается [так же, как при вызове](operation-conflicts.md).
- Ошибка не срывает регистрацию заметки. Она стоит в `problem` у эффекта, о котором сообщается вместе с изменением.
- Если изменение нашла проверка, при следующей проверке повторяются ошибки, проходящие без изменения заметки: `code_not_approved`, `unknown_operation`, `state_changed`, `secret_missing`, `secret_not_granted`, `invalid_secret`.
- Всякая другая ошибка запоминается для этого текста. Проверки её не повторяют, а новая правка заметки или её регистрация — повторяют.
- Проверка не ждёт операцию, которую другая сессия уже запустила для той же правки, и идёт дальше без неё.

## Чего это не гарантирует

**Ровно одного раза для действий вовне.** Если операция отправила сообщение и упала, или машина остановилась до сохранения ответа, следующий вызов с тем же ключом отправит его снова. Если внешний сервис принимает ключ запроса, передавайте и ему.
