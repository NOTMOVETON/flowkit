# Как провести работу от начала до конца?

Создайте работу командой `set` с названием и положите под неё мелкие через `parent`. Одну работу можно заставить ждать другую через `after`. Когда берётесь, ставьте `status=active`, по ходу держите свежими `now` и `open`, а в конце закройте: `status=done` и итог. Закрытая работа сразу уходит в архив и оставляет строку у родителя.

Участвуете вы, потому что говорите, что надо сделать, и агент, который ведёт запись. Работы он создаёт и законченные закрывает сам, а перед отменой спрашивает вас. Начальное состояние: экземпляр `robotics.arm` с зарегистрированной заметкой `бюджет-задержки` и без работ. [Работа](../concepts/work.md) — это запись о начатом деле, которое надо закончить.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
mkdir -p robotics/arm/решения
printf '# Бюджет задержки\n\nНа обмен 4 мс.\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.arm решения
-->

## Создайте работы

<!-- run -->
```sh
flowkit set robotics.arm works.контур title="Контур управления за 10 мс"
flowkit set robotics.arm works.часы title="Проверить часы" parent=контур
flowkit set robotics.arm works.расчёт title="Расчёт задержки" parent=контур after=[часы] materials+=бюджет-задержки
```

<!-- output -->
```
...
target: works.расчёт
status: created
fields:
  title: Расчёт задержки
  parent: контур
  after:
  - часы
  status: open
  materials:
  - бюджет-задержки
  updated: '<date>'
```

Новой работе нужно только `title`, одна строка. В имени работы, здесь `расчёт`, можно буквы, цифры, `_` и `-`; по этому имени её называют все следующие команды. `parent` ставит работу под большую, `after` называет работы, которые надо закрыть раньше, `materials` — заметки, на которых она держится. `status` сначала `open`, а `updated` заполняет FlowKit.

В примере получается такая картина:

```mermaid
flowchart TD
    loop["контур: Контур управления за 10 мс"]
    clock["часы: Проверить часы"]
    calc["расчёт: Расчёт задержки"]
    loop -->|"parent"| clock
    loop -->|"parent"| calc
    clock -->|"after: сначала часы"| calc
```

## Порядок

Порядок работ в списке — это очередь. `move` меняет его среди работ с общим родителем. `urgent=true` отмечает работу, за которую надо браться первой:

- вводные тексты показывают отметку;
- вводный текст проекта перечисляет срочные активные работы первыми;
- новость об изменении такой работы велит тем, кто [следит](follow-instance.md), заняться ею сейчас.

Список самого экземпляра `urgent` не переставляет.

<!-- run -->
```sh
flowkit move robotics.arm works.расчёт before часы
flowkit set robotics.arm works.расчёт urgent=true
flowkit open robotics.arm
```

<!-- output -->
```
...
## Works

In the order of the queue; `state robotics.arm works.<name>` shows one completely.

- `контур` [open] — Контур управления за 10 мс
  - `расчёт` [open, urgent] — Расчёт задержки — after часы
  - `часы` [open] — Проверить часы
...
```

`after` сильнее очереди. Работу, которая ждёт, нельзя сделать активной:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.расчёт status=active
```

<!-- output -->
```
error:
  code: blocked
  message: расчёт has to wait for часы.
  details:
    work: расчёт
    by:
    - work: часы
      status: open
```

## Закройте первую, возьмитесь за вторую

Чтобы отметить работу сделанной, нужно сказать, что получилось, иначе команду отклонят с кодом `outcome_required`. Работу, под которой есть живые, отклонят с `open_children`. Когда первая закрыта, ждавшую можно начать.

<!-- run -->
```sh
flowkit set robotics.arm works.часы status=done outcome="Часы монотонны"
flowkit set robotics.arm works.расчёт status=active now="Сравниваю две оценки" open+="Учитывать ли джиттер?"
flowkit state robotics.arm
```

<!-- output -->
```
...
state:
  works:
    контур:
      title: Контур управления за 10 мс
      status: open
      done:
        часы: Часы монотонны
      updated: '<date>'
    расчёт:
      title: Расчёт задержки
      parent: контур
      after:
      - часы
      status: active
      urgent: true
      open:
      - Учитывать ли джиттер?
      now: Сравниваю две оценки
      materials:
      - бюджет-задержки
      updated: '<date>'
```

Закрытой `часы` в живом списке уже нет, а `контур` хранит её итог в `done`. Сессия, сделавшая `расчёт` активной, теперь [ведёт](../concepts/binding.md) эту работу и узнаёт, когда её меняют другие.

С навыком то же делается одним шагом. `flowkit open <instance>.<skill> --work <name>` показывает запись, делает работу из `open` активной и записывает, каким навыком её делают. Отложенную работу продолжают через `status=active`.

Пока вы работаете, `now` говорит, что происходит. В `open` лежат мелкие вопросы без ответа: их добавляют через `open+=`, а убирают через `open-=` с тем же текстом. Большому вопросу нужна своя работа. Работу можно отложить: `status=paused`.

## Закончите

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт open-="Учитывать ли джиттер?"
flowkit set robotics.arm works.расчёт status=done outcome="Укладываемся: 4 мс"
```

<!-- output -->
```
...
status: closed
fields:
  title: Расчёт задержки
  parent: контур
  after:
  - часы
  status: done
  urgent: true
  now: Сравниваю две оценки
  materials:
  - бюджет-задержки@1
  outcome: 'Укладываемся: 4 мс'
  updated: '<date>'
  closed: '<date>'
file: /home/you/wiki/robotics/arm/archive/works.yaml
```

Цель достигнута. Запись лежит в `archive/works.yaml` экземпляра с итогом и датой. Материалы закреплены за теми редакциями, что были при закрытии, здесь `бюджет-задержки@1`. Эти тексты FlowKit хранит, даже если заметка потом изменится. У родителя `контур` теперь обе строки в `done`, и его самого можно закрыть. Закрытую работу всё ещё находят по имени командой `flowkit state robotics.arm works.расчёт` и поиском `search` с `--archive`.

Работы, которые ждали бы друг друга по кругу, отклоняются с `work_cycle`. Перед закрытием работа ждёт и своих дочерних.

Что делать, если работу надо открыть заново или отменить, — в [«вернуть или отменить работу»](reopen-or-cancel-work.md). Все правила имён, порядка, ожидания, закрытия и архива — [в контракте о работах](../contracts/works.md), а что `set` делает со значениями — [в контракте о `set`](../contracts/set-values.md). Когда одну работу пишут несколько сессий, смотрите [«работать параллельно»](work-in-parallel.md). Работа — один из видов [состояния](../concepts/state.md). Расширение может держать рядом и другие, например очередь чтения в `reading-list`, и меняет их тот же `set`.
