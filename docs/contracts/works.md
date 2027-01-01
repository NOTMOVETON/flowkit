# Каким правилам подчиняется работа от открытия до закрытия?

У работы пять значений `status`: `open`, `active` и `paused`, пока она жива, `done` и `cancelled`, когда она закрыта. Начать работу можно, только когда закрыты все работы из её `after`. Закрыть как `done` — только с итогом `outcome` и без живых дочерних работ, и тогда она сразу уходит в архив. Закрытая работа не меняется, вернуть её может только `reopen`.

Здесь — статусы, имя работы и начало. Остальное в соседних заметках: [родитель и порядок](work-order.md), [закрытие и возврат](work-closing.md), [очередь и другие сессии](work-queue.md). Что такое работа вообще, сказано в [понятии о работе](../concepts/work.md), весь путь с ней — в [сценарии](../scenarios/carry-work.md), поля файла — в [описании works.yaml](works-yaml.md). Меняют работы командой [`flowkit set`](set-state.md), поэтому её правила о значениях, `field_changed` и «всё или ничего» действуют и здесь.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Роборука"
flowkit connect reading-list robotics/reading
printf '# Задержки\n\nШина CAN отвечает за 2 мс.\n' > robotics/arm/latency.md
flowkit register robotics.arm latency.md --about "Задержки шин руки"
-->

## Статусы

```mermaid
stateDiagram-v2
    state "Живая работа" as live {
        state "open" as open
        state "active" as active
        state "paused" as paused
        open --> active : все из after закрыты
        active --> paused
        paused --> active : все из after закрыты
    }
    state "done, в архиве" as done
    state "cancelled, в архиве" as cancelled
    [*] --> live
    live --> done : есть итог, нет живых дочерних
    live --> cancelled : нет живых дочерних
    done --> live : reopen
    cancelled --> live : reopen
```

Пока работа жива, её статус меняют и назад, проверяется только начало. Из архива дорога одна — `reopen`.

| Откуда | Куда | Условие | Что делает FlowKit |
|---|---|---|---|
| ничего | любой | Задан `title` и выполнены условия, с которыми в этот статус переходят из `open`. Без `status` работа получает `open` | Ставит в конец очереди или сразу закрывает |
| `open`, `paused` | `active` | Все работы из `after` закрыты | Сессия [ведёт работу](carrying-work.md) |
| `open` | `done` | То же, плюс `outcome` и нет живых дочерних | Закрывает |
| `active`, `paused` | `done` | `outcome` и нет живых дочерних | Закрывает |
| `open`, `active`, `paused` | `cancelled` | Нет живых дочерних | Закрывает |
| `open`, `active`, `paused` | `paused` или `open` | Нет | Ничего больше |
| `done`, `cancelled` | `open` | Только командой `reopen` | Достаёт из архива |

Статус и другие поля можно менять одной командой. Правила смотрят на работу такой, какой она станет после команды, поэтому `status=done outcome="…" after-=wiring` — один шаг. Очищенный `status=` снова значит `open`.

Сам FlowKit статус не меняет, кроме одного случая: открытие навыка для работы в `open` делает её `active`. Следующую работу после закрытия он не начинает, а закрытие последней дочерней не закрывает родителя.

Всё это проверяют `set` и `open --work`. У результата [операции](operation-call.md) проверяется форма всех работ, а ещё имя каждой новой работы и каждый изменённый `parent` и `after` — как у `set`. Закрыть работу операция не может. Но она может поставить `active` работе, которая должна ждать, и убрать живую работу без следа в архиве.

## Имя работы

Имя уникально в экземпляре среди живых **и** закрытых работ и не меняется. Годятся буквы любого алфавита, цифры, `_` и `-`. Имя закрытой работы даёт отказ `work_closed` с её `status` и `outcome`:

- продолжается то же дело — верните работу через `reopen`;
- это новое дело — возьмите другое имя.

Новой работе нужен `title` в одну строку. Поэтому опечатка в имени не заведёт работу случайно, если в команде нет заголовка:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.arn now="Меняю подшипник"
```

<!-- output -->
```
error:
  code: invalid_fields
  message: There is no work 'arn' yet. A new one needs a title.
  details:
    field: arn
    missing:
    - title
    known: []
```

## Начало

`status=active` получает отказ, пока не закрыта хотя бы одна работа из `after`:

<!-- setup
flowkit set robotics.arm works.arm title="Собрать руку"
flowkit set robotics.arm works.wiring title="Развести провода" parent=arm
flowkit set robotics.arm works.motors title="Выбрать моторы" parent=arm
flowkit set robotics.arm works.firmware title="Прошить контроллер" parent=arm after='[wiring, motors]'
-->

<!-- run: fails -->
```sh
flowkit set robotics.arm works.firmware status=active
```

<!-- output -->
```
error:
  code: blocked
  message: firmware has to wait for wiring, motors.
  details:
    work: firmware
    by:
    - work: wiring
      status: open
    - work: motors
      status: open
```

`by` называет все работы, которые мешают. Статус `unknown` там значит, что работы с таким именем нет; уберите её через `after-=<name>`.

Проверка происходит только в момент начала:

- `open` → `done` тоже считается началом, поэтому нельзя закончить работу в обход предшествующих;
- `paused` → `active` проверяется заново, `active` → `done` — нет;
- предшествующая работа, добавленная к уже идущей или возвращённая после начала, идущую не останавливает. Если это нужно, поставьте её на паузу сами.

**Отменённая предшествующая работа не держит**, потому что её результата уже не будет. Но тому, кто начинает, об этом говорят, и решить, нужна ли ещё работа, должен он:

<!-- run -->
```sh
flowkit set robotics.arm works.wiring status=done outcome="Провода разведены, экран на шине CAN" materials+=latency
flowkit set robotics.arm works.motors status=cancelled outcome="Взяли готовый привод"
flowkit set robotics.arm works.firmware status=active
```

<!-- output -->
```
...
target: works.firmware
status: changed
fields:
  status: active
cancelled_prerequisites:
- work: motors
  outcome: Взяли готовый привод
```

`cancelled_prerequisites` приходит при каждом начале, в том числе после паузы.

Сколько работ идёт сразу и кому можно менять статус, FlowKit не ограничивает. Если вторая сессия ставит `status=active` уже идущей работе, она получает `unchanged`, но с этого момента [ведёт работу](carrying-work.md) она, а первая — нет.

### Начало через открытие навыка

`flowkit open <instance>.<skill> --work <name>` показывает запись работы и пишет имя навыка в поле `skill`. Работа в `open` становится `active` по тем же условиям; при `blocked` навык не открывается и ничего не меняется. Работа в `paused` получает имя навыка и остаётся на паузе. Чтобы продолжить, выполните `set` с `status=active`. Если предшествующая работа отменена, под записью стоит строка "It came after works that were cancelled: … Check that it still makes sense." Уже активную работу открывшая навык сессия [ведёт вместе](carrying-work.md) с другими ведущими.

<!-- run -->
```sh
flowkit set robotics.reading works.kalman title="Прочитать про фильтр Калмана"
flowkit open robotics.reading.read --work kalman --inputs '{source: "https://example.org/kalman"}' > /dev/null
flowkit state robotics.reading works.kalman
```

<!-- output -->
```
...
target: works.kalman
status: created
fields:
  title: Прочитать про фильтр Калмана
  status: open
  updated: '2026-12-31'
instance: robotics.reading
state:
  works.kalman:
    title: Прочитать про фильтр Калмана
    status: active
    skill: read
    updated: '2026-12-31'
```

В `skill` лежит только последний навык, по имени без адреса. Это заметка следующей сессии, а не правило: `set` может её изменить, и для работы можно открыть любой навык. Работа должна жить в экземпляре навыка: незнакомое имя даёт `unknown_work`, новая работа не заводится.

## Отказы

После любого из них ничего не изменилось. Отказы о круге — в [порядке работ](work-order.md), о закрытии и материалах — в [закрытии](work-closing.md).

| Код | Причина | Что делать |
|---|---|---|
| `blocked` | Работа из `after` не закрыта; `by` их называет | Сделать сначала их или убрать из `after` |
| `work_closed` | Имя принадлежит закрытой работе | `reopen` или другое имя |
| `unknown_work` | Такой работы нет; `known` перечисляет живые | Исправить имя |
| `invalid_fields` | Новая работа без `title` или незнакомое поле | Посмотреть `missing` и `known` |
| `system_input` | Задано `done`, `updated` или `closed` | Их заполняет FlowKit; чтобы закончить работу, задайте `status` |
| `invalid_value` | Незнакомый статус, заголовок в несколько строк, число вместо текста | Сделать, как сказано в сообщении |
