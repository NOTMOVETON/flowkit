# Что гарантирует flowkit set?

`flowkit set` меняет одну цель — работу, запись или документ, — и записываются либо все изменения команды, либо ни одного. Значения — обычный текст, [если не записаны как YAML](set-values.md). Значение, которого эта сессия не видела, команда молча не заменит: будет отказ [`field_changed`](field-changed.md).

Какие бывают части состояния, сказано в [частях состояния](state-parts.md), что особенного у работ — в [правилах работ](works.md). Аргументы перечислены в [справочнике](../reference/commands/state.md#set).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Роборука"
flowkit connect reading-list robotics/reading
-->

<!-- run -->
```sh
flowkit set robotics.arm works.noise title="Почему шумит энкодер" now="Собираю измерения" open+="Какой датчик точнее?"
```

<!-- output -->
```
instance: robotics.arm
target: works.noise
status: created
fields:
  title: Почему шумит энкодер
  status: open
  open:
  - Какой датчик точнее?
  now: Собираю измерения
  updated: '2026-12-31'
```

## Цель

Цель — `<part>.<name>` для работы или записи и `<part>` для документа. Несуществующую цель создаёт первое изменение, которое даёт ей значение. Перепутать две формы не выйдет: `tools` без имени для части с записями и `stand.owner` для документа дают `invalid_request` с правильной формой. Поле документа пишут слева от знака: `stand owner=Аня`.

Одна команда меняет **одну** цель. Команды, меняющей две записи вместе, нет. Если две записи должны сойтись, их пишет [операция](operation-call.md): часть состояния, которую она вернула, сохраняется за один раз.

## Изменения полей

Их в команде может быть сколько угодно, выполняются слева направо.

| Изменение | Что делает | Отказ |
|---|---|---|
| `field=value` | Заменяет значение поля | `field_changed` |
| `field=` | Очищает поле; `field=null` — то же | `field_changed` |
| `field+=item` | Добавляет один элемент в список, если его там нет; список заводится сам | `invalid_value`, если в поле не список; `invalid_request` без элемента |
| `field-=item` | Убирает элемент из списка, если он там есть. Опустевший список у работы исчезает вместе с полем, у записи и документа остаётся `[]` | Те же |

`+=[a, b]` — это тоже один элемент, список внутри списка; в списке работы такой элемент не пройдёт проверку. Элементы сравниваются по значению и типу: `1`, `1.0` и `true` — три разных. У работы списки только `after`, `open` и `materials`.

В имени поля нет пробелов и `=`. Аргумент без `=` отклоняется с `schema_validation` ещё до чтения чего-либо. В документе имя может быть путём `limits.current=2.5`, который по дороге создаёт вложенные объекты. Путь сквозь значение, которое не объект, даёт `invalid_value`, пустой шаг вроде `limits..current` — `invalid_request`.

## Всё или ничего

```mermaid
flowchart LR
    a["Разобрать изменения"] --> b{"Заменяемые значения сессия видела?"}
    b -->|"нет"| r["Отказ, файл не тронут"]
    b -->|"да"| c["Применить к копии"]
    c --> d{"Правила и контракт соблюдены?"}
    d -->|"нет"| r
    d -->|"да"| e["Заменить файл целиком"]
```

FlowKit применяет изменения к копии, проверяет весь результат и только потом заменяет файл. Если не прошло одно изменение или результат нарушает правило или контракт, файл остаётся прежним, как и всё, что от него зависит.

<!-- setup
flowkit set robotics.arm works.noise now='"[черновик] проверить фильтр"'
-->

<!-- run: fails -->
```sh
flowkit set robotics.arm works.noise now="Есть первый график" status=doing
```

<!-- output -->
```
error:
  code: invalid_value
  message: status must be one of open, active, paused, done, cancelled.
  details:
    field: status
    allowed:
    - open
    - active
    - paused
    - done
    - cancelled
```

<!-- run -->
```sh
flowkit state robotics.arm works.noise.now
```

<!-- output -->
```
instance: robotics.arm
state:
  works.noise.now: '[черновик] проверить фильтр'
```

Изменения одного проекта идут по очереди: `set` держит блокировку проекта от чтения файла до его замены, поэтому две одновременные команды не потеряют поля друг друга. Прерывание оставляет старый файл или новый, но не половину.

## Ответ

| Поле | Значение |
|---|---|
| `instance`, `target` | Как заданы |
| `status` | `created`, `changed`, `unchanged`, `closed` (законченная работа) или `removed` |
| `fields` | После `created` и `closed` — все поля записи; после `changed` и `unchanged` — названные в команде, с нынешними значениями и `null` у пустых. После `removed` отсутствует |
| `file` | Только после `closed`: файл архива |
| `cancelled_prerequisites` | Только у работ, см. [начало работы](works.md#начало) |
| `open_in_another_session` | Работу недавно трогала [другая сессия](work-queue.md) |

`unchanged` значит, что у всех полей уже было нужное значение. Тогда ничего не пишется и дата `updated` у работы не меняется. Поэтому повтор команды безвреден: `=` сохраняет то же значение, а `+=` и `-=` видят, что дело сделано.

<!-- run -->
```sh
flowkit set robotics.arm works.noise open+="Какой датчик точнее?" question=
```

<!-- output -->
```
instance: robotics.arm
target: works.noise
status: unchanged
fields:
  open:
  - Какой датчик точнее?
  question: null
```

## Удаление записи

`--remove` удаляет одну запись из части вида `records`. Сессия должна видеть **всю** запись в нынешнем виде; иначе придёт `field_changed` с записью в `current`, и повтор пройдёт.

<!-- run -->
```sh
flowkit set robotics.reading queue.kalman title="Фильтр Калмана на пальцах" status=waiting
flowkit set robotics.reading queue.kalman --remove
```

<!-- output -->
```
instance: robotics.reading
target: queue.kalman
status: created
fields:
  title: Фильтр Калмана на пальцах
  status: waiting
instance: robotics.reading
target: queue.kalman
status: removed
```

Повторный `--remove` даёт `unknown_record`. Назад — только через git: удалённых записей FlowKit не хранит. Запись исчезает и тогда, когда `field=` очистило её последнее поле, ответ тот же.

Работу и документ удалить нельзя: `--remove` даёт `invalid_request`. Работу закончите через `status=cancelled`, поля документа очистите. `--remove` вместе с изменениями и команда без того и другого — тоже `invalid_request`.

## Отказы

После любого из них ничего не изменилось. У начала и закрытия работы есть свои отказы: [о начале](works.md#отказы), [о закрытии](work-closing.md).

| Код | Причина | Что делать |
|---|---|---|
| `field_changed` | Значение не то, что сессия видела в последний раз | Посмотреть `changed`; повторить, чтобы заменить |
| `invalid_yaml` | Значение начинается как YAML, но им не является | Взять всё в кавычки |
| `invalid_value` | Не тот тип у поля работы, незнакомый статус, `+=` не к списку | Сделать, как сказано в сообщении |
| `invalid_request` | Цель или изменение неверной формы | Сделать, как сказано в сообщении |
| `schema_validation` | Запись или документ нарушили бы контракт, или в изменении нет `=` | `pointer` называет место, `constraint` — правило |
| `invalid_fields`, `system_input` | Поля, которого у работ нет, или которое заполняет FlowKit | `known` перечисляет поля |
| `invalid_name` | В имени есть что-то кроме букв, цифр, `_` и `-` | Взять `suggestion` |
| `unknown_record` | `--remove` или одна только очистка того, чего нет | Проверить имя через `state` |
| `unknown_part`, `part_disabled` | Такой части нет или она выключена | `known` перечисляет части |
| `invalid_state` | [Файл части повреждён](state-damage.md) | Починить файл |
| `invalid_session` | Нет ключа сессии | Передать `--session` или задать `FLOWKIT_SESSION` |
