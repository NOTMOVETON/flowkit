# Что получает операция и что она может вернуть?

Операция — это файл на Python из расширения, который отвечает на один вызов. FlowKit запускает его отдельным процессом, подаёт на стандартный ввод один объект JSON с `inputs`, `state` и `system` и ждёт на стандартном выводе один объект JSON с `result`, а при изменениях — ещё `state` и `files`. Обе стороны проверяются по контрактам, и новое состояние сохраняется, только когда весь ответ верен.

Запускают операцию `flowkit call` или [правило на изменение](change-rules.md). В обоих случаях человек должен сначала [разрешить код](code-approval.md).

```mermaid
sequenceDiagram
    participant a as Агент
    participant k as FlowKit
    participant o as Операция
    a->>k: flowkit call
    k->>k: проверяет разрешение, входные поля, секреты
    k->>o: JSON с inputs, state, system
    o->>k: JSON с result, state, files
    k->>k: проверяет ответ по контрактам
    k->>k: сохраняет изменённые части состояния
    k->>a: result и saved
```

Что лежит в запросе и в каком окружении идёт процесс, описано в заметке [о запросе операции](operation-input.md). Что происходит при отказе и сбое — в заметке [об отказах операции](operation-failure.md). Отдельно разобраны [повторы запроса](operation-repeat.md) и [чужие изменения состояния](operation-conflicts.md). Как написать операцию — в [сценарии](../scenarios/write-operation.md), когда нужна именно операция — в заметке [об операциях и программах](../concepts/operation-and-program.md).

## Объявление

```yaml
operations:
  add:
    description: Записать измерение и вернуть среднее
    inputs: contracts/value.yaml
    outputs: contracts/average.yaml
    handler: operations/add.py
    timeout: 20
    secrets: [service-token]
```

Обязательны `description`, `inputs`, `outputs` и `handler`. `timeout` — число секунд от 1 до 300, по умолчанию 10. `secrets` называет потребности расширения, значения которых получит эта операция ([как код получает секрет](secret-delivery.md)). Все поля описаны в заметке [о навыках и коде в extension.yaml](extension-skills-and-code.md#операции).

Агент видит операции в тексте навыка вместе с их контрактами, если навык перечисляет их в `operations`. Контракт любой операции показывает `flowkit brief <instance>.<operation>`.

## Пример

Расширение `lab` хранит измерения стенда как документ. Операция `add` добавляет значение и не принимает значения выше предела стенда.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/contracts lab/operations
echo "Измерь ток и запиши его операцией add." > lab/measure.md
-->

<!-- file: lab/extension.yaml -->
```yaml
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
```

<!-- file: lab/contracts/stand.yaml -->
```yaml
properties:
  limit: {type: number}
  values: {type: array, items: {type: number}}
```

<!-- file: lab/contracts/value.yaml -->
```yaml
required: [value]
properties:
  value: {type: number, description: Ток в амперах}
```

<!-- file: lab/contracts/average.yaml -->
```yaml
required: [accepted]
properties:
  accepted: {type: boolean}
  average: {type: number}
  reason: Почему значение не принято
```

<!-- file: lab/operations/add.py -->
```python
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
```

<!-- setup
flowkit connect ./lab robotics/lab
flowkit approve --path ./lab
flowkit set robotics.lab stand limit=5
-->

<!-- run -->
```sh
flowkit call robotics.lab add '{value: 2.4}' --request-id first
flowkit call robotics.lab add '{value: 2.8}' --request-id second
```

<!-- output -->
```
accepted: true
average: 2.4
saved:
- stand
accepted: true
average: 2.5999999999999996
saved:
- stand
```

Команда отвечает тем, что операция положила в `result`, и добавляет `saved` — имена изменившихся частей состояния.

## Что операция возвращает

| Ключ | Тип | Обязателен | Смысл |
|---|---|---|---|
| `result` | Объект | Да, `{}`, если сказать нечего | Ответ по контракту `outputs`. Имена `ok`, `replayed` и `saved` заняты FlowKit |
| `state` | Объект: имя части → объект | Нет | Новое содержимое частей. Каждая часть дана **целиком**, а не разницей: запись, которой в ней нет, удаляется. Части без изменений не указывайте |
| `files` | Список строк | Нет | Пути записанных файлов относительно папки экземпляра |

Любой другой ключ — отказ. Вывод должен быть одним строгим объектом JSON: без текста до и после, без повторов ключей, без `NaN` и `Infinity`. Для сообщений есть стандартный поток ошибок. Если в ответе стоит текст выданного секрета, FlowKit [заменяет его](secret-delivery.md) до проверок.

Возвращённая часть проверяется целиком: каждая запись и документ — по своему контракту, работы — по [правилам их формы](works-yaml.md). Новое значение `parent` должно называть живую работу, а новый предшественник в `after` — живую или закрытую. Изменённые связи не должны замыкать круг, а новая работа не может взять имя закрытой. Здесь действуют [те же проверки связей, что у `set`](work-order.md). Операция **не может закрыть работу**: менять `now` или `status: paused` можно, а `done` и `cancelled` не принимаются, потому что закрытие пишет ещё и архив. Попросите агента закрыть её командой `set`.

FlowKit сравнивает части с теми, что отдал. Равная часть не записывается и в `saved` не попадает; если не изменилось ничего, `saved` нет вовсе. Порядок работ задаёт очередь, поэтому его изменение тоже записывается. Если запись одной части не удалась, [FlowKit восстанавливает прежние значения](operation-failure.md#сбой-записи-состояния).

`files` важен после правила на изменение: эти файлы FlowKit регистрирует, и правка самой операции не принимается за правку человека ([какое правило действует на файл](rule-operations.md)). После `flowkit call` FlowKit только проверяет, что пути в порядке. Назовите записанные файлы в `result`, чтобы агент мог их зарегистрировать.

## Чего вызов не делает

- Не ставит операции в очередь: две операции одного проекта могут идти одновременно, и проект на это время не блокируется.
- Не сообщает о ходе дела: ответ приходит в конце.
- Не держит ничего запущенным, для этого есть [программы](programs.md).

Если дочерний процесс держит вывод открытым, FlowKit ждёт его до `timeout`. И при успехе, и при отказе оставшиеся помощники операции завершаются в следующих пределах.

- В Linux с доступным списком дочерних процессов в `/proc/thread-self/children` FlowKit собирает и завершает всех потомков вызова, даже если они сменили группу или начали новую сессию. Это действует и при остановке всей группы самим обработчиком. Если система запрещает назначить процесс, который их соберёт, операция не стартует и возвращается `handler_failed`.
- На других системах и без этого списка FlowKit завершает группу процессов операции. Потомок, который вышел из неё, может остаться работать.

Это [граница времени жизни вызова](../architecture/operation-run.md#процесс-операции). Защиты от намеренных действий разрешённого кода она не даёт.
