# Что происходит, когда операция отказывает или падает?

Ожидаемый отказ — это обычный результат: операция объясняет причину в `result`, а команда успешна. Сбой (код выхода не 0, превышенное время, неверный вывод) даёт отказ с кодом ошибки. Состояние тогда остаётся прежним, квитанция не сохраняется, и тот же `--request-id` можно использовать снова. То, что процесс успел сделать вне состояния, остаётся.

Обзор вызова — в [контракте о вызове операции](operation-call.md).

```mermaid
flowchart TD
    run["Процесс операции"] --> code{"В срок, код 0, вывод верен?"}
    code -->|да| res["result: принято или отказ с причиной"]
    code -->|нет| err["Код ошибки"]
    res --> save["state сохраняется, если он есть в ответе"]
    err --> keep["Состояние прежнее, квитанции нет"]
```

Слева — то, что операция решила сама, справа — то, что FlowKit считает поломкой.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/contracts lab/operations
echo "Измерь ток и запиши его операцией add." > lab/measure.md
cat > lab/extension.yaml <<'Y'
format: 2
id: lab
version: 1.0.0
description: Измерения на стенде
skills:
  measure: {description: Измерить ток привода, instructions: measure.md, operations: [add]}
state:
  stand: {kind: document, schema: contracts/stand.yaml}
operations:
  add:
    description: Записать измерение и вернуть среднее
    inputs: contracts/value.yaml
    outputs: contracts/average.yaml
    handler: operations/add.py
Y
printf 'properties:\n  limit: {type: number}\n  values: {type: array, items: {type: number}}\n' > lab/contracts/stand.yaml
printf 'required: [value]\nproperties:\n  value: {type: number, description: Ток в амперах}\n' > lab/contracts/value.yaml
printf 'required: [accepted]\nproperties:\n  accepted: {type: boolean}\n  average: {type: number}\n  reason: Почему значение не принято\n' > lab/contracts/average.yaml
cat > lab/operations/add.py <<'P'
import json
import sys

request = json.load(sys.stdin)
value = request["inputs"]["value"]
stand = request["state"]["stand"]

if value > stand.get("limit", 10):
    answer = {"result": {"accepted": False, "reason": "больше предела стенда"}}
else:
    stand["values"] = [*stand.get("values", []), value]
    average = sum(stand["values"]) / len(stand["values"])
    answer = {"result": {"accepted": True, "average": average}, "state": {"stand": stand}}

json.dump(answer, sys.stdout)
P
flowkit connect ./lab robotics/lab
flowkit approve --path ./lab
flowkit set robotics.lab stand limit=5
-->

## Ожидаемый отказ

Операция, которая не может сделать то, о чём просят, но сама не сломана, говорит об этом в `result` полями своего контракта. Здесь `lab` не принимает значения выше предела стенда:

<!-- run -->
```sh
flowkit call robotics.lab add '{value: 7}' --request-id third
```

<!-- output -->
```
accepted: false
reason: больше предела стенда
```

Команда успешна (код выхода 0), вызывающий читает причину, и ничего не сохраняется: в ответе не было `state`. Ненулевой код выхода — для поломок программы: тогда вызывающий получит трассировку вместо причины, а результат пропадёт.

## Сбой

Пусть обработчик падает, когда у стенда ещё нет предела:

<!-- run: fails -->
```sh
sed -i 's/^stand = .*/&\nif "limit" not in stand:\n    sys.exit("У стенда нет предела: поле limit пусто")/' lab/operations/add.py
flowkit set robotics.lab stand limit= > /dev/null
flowkit call robotics.lab add '{value: 3}' --request-id fourth
```

<!-- output -->
```
error:
  code: handler_failed
  message: The operation ended with the exit code 1.
  details:
    exit_code: 1
    stderr: 'У стенда нет предела: поле limit пусто'
```

В `stderr` лежат последние 4096 байт стандартного потока ошибок: там Python пишет причину трассировки. Если текста было больше, `stderr_cut` говорит сколько: `The last 4096 of … bytes.` Поток ошибок успешной операции отбрасывается.

| Код | Причина |
|---|---|
| `handler_failed` | Процесс не запустился, завершился с кодом не 0 (`exit_code`) или написал в поток ошибок больше 1 МиБ |
| `handler_timeout` | Не уложился в `timeout`. FlowKit [завершает операцию и её помощников](operation-call.md#чего-вызов-не-делает), даже когда вывод держит открытым один дочерний процесс |
| `invalid_proposal` | Вывод больше 1 МиБ, не один строгий объект JSON, есть лишний ключ, в `result` занятое имя, или `state` либо `files` неверной формы |
| `schema_validation` | `result` или возвращённая часть не подходит под контракт; место называют `label` и `pointer` |
| `unknown_part`, `part_disabled` | В ответе часть, которую расширение не объявляет или экземпляр выключил |
| `invalid_value`, `invalid_fields` | Возвращённый список работ нарушает форму работ |
| `unknown_work` | Новый `parent` или предшественник в `after` называет несуществующую работу. Исправьте имя |
| `work_cycle` | Работа с новой связью ждала бы саму себя. Уберите одну из связей, перечисленных в `works` |
| `work_closed` | Новый `parent` закрыт или имя новой работы уже занято закрытой. Выберите другое имя или верните закрытую работу через `reopen` |
| `invalid_path` | Путь в `files` не относительный или ведёт из экземпляра наружу |
| `file_error` | Не удалось записать файл. Проверьте путь, место на диске и права, затем повторите вызов |
| `store_error`, `store_busy` | База проекта вернула ошибку или занята. После устранения причины повторите вызов с тем же номером |

## Сбой записи состояния

Изменённые части одного вызова записываются вместе. Если запись любой части дала ошибку, FlowKit восстанавливает прежние байты каждого файла, который начал менять, и удаляет новые файлы состояния, созданные вызовом. При `call` тот же откат происходит, если добавление или фиксация квитанции в базе вернули ошибку. Квитанции нет, тот же номер запроса можно повторить.

Если даже восстановление части файлов не удалось, например диск стал недоступен, `file_error` перечисляет их в `details.paths`. Проверьте их перед повтором. Вынужденная остановка самого FlowKit между заменами файлов или между записью состояния и квитанцией может оставить уже записанное. [Как устроена запись](../architecture/safe-writing.md).

**Всё сделанное вне состояния остаётся**: записанный файл, отправленное сообщение. Отменить это FlowKit не может. Такие действия операции лучше делать в конце или уметь узнавать, что они уже сделаны.

## До запуска

Ещё до процесса возможны `unknown_operation` (`known` перечисляет имеющиеся), `code_not_approved` с командой для владельца и ошибки [секретов](secret-grants.md). В этих случаях ничего не запускалось.
