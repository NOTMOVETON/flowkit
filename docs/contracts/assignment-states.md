# Через какие состояния проходит поручение?

Поручение открыто, пока исполнитель не сдал результат; потом заказчик может вернуть его на доработку. Если постановка не годится, исполнитель отдаёт ход заказчику. Любой другой шаг даёт `invalid_transition` с полями `status` и `operation` и ничего не меняет. Если навык с тех пор изменился, шаги отклоняются.

```mermaid
stateDiagram-v2
  state "open" as open
  state "needs_input" as needs_input
  state "completed" as completed
  state "needs_output" as needs_output
  [*] --> open
  open --> completed: complete
  open --> needs_input: problem о постановке
  needs_input --> open: correct
  completed --> needs_output: problem о результате
  needs_output --> completed: complete
```

| Статус | Чей ход | Следующий шаг |
|---|---|---|
| `open` | Исполнитель | `complete` с результатом → `completed`; `problem` о постановке → `needs_input` |
| `needs_input` | Заказчик | `correct` с новой постановкой → `open` |
| `completed` | Никто или заказчик | `problem` о результате → `needs_output` |
| `needs_output` | Исполнитель | `complete` с исправленным результатом → `completed` |

Состояния «отменено» нет: ненужное поручение просто оставляют. Каждый шаг берёт `--request-id`, и повтор с тем же содержимым возвращает первый ответ.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
flowkit assignments.create robotics.reading.read --delegate --request-id read-kalman \
  --inputs '{source: "https://example.org/kalman", question: "Когда фильтр расходится?"}' \
  --instructions "Не больше страницы." | sed -n 's/^id: //p' > ~/id
flowkit --session worker open --assignment $(cat ~/id) > /dev/null
-->

## Постановка не годится

Исполнитель описывает беду ровно четырьмя текстовыми полями; все обязательны и не пусты:

<!-- run -->
```sh
flowkit --session worker assignments.problem $(cat ~/id) --request-id no-access --problem '{
  field: source,
  expected: "Текст, который можно прочитать",
  actual: "Страница требует входа",
  request: "Дайте файл или другой источник"}' | grep -A 6 '^status'
flowkit assignments.correct $(cat ~/id) --request-id other-source \
  --inputs '{source: "Глава 5 учебника", question: "Когда фильтр расходится?"}' | grep -A 4 '^inputs'
```

<!-- output -->
```
status: needs_input
revision: 2
problem:
  field: source
  expected: Текст, который можно прочитать
  actual: Страница требует входа
  request: Дайте файл или другой источник
inputs:
  source: Глава 5 учебника
  question: Когда фильтр расходится?
status: open
revision: 3
```

`correct` заменяет **всю** постановку, а не отдельные поля, и проверяет её так же, как `create`. Навык, работу и инструкции он поменять не может: для этого создайте другое поручение. Претензия исчезает из записи.

## Результат

`complete` проверяет `--outputs` по контракту результата навыка:

<!-- run: fails -->
```sh
flowkit --session worker assignments.complete $(cat ~/id) --request-id answer --outputs '{answer: "Когда шум занижен."}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'robotics.reading.read outputs: {''answer'': ''Когда шум занижен.''} is not valid under any of the given schemas'
  details:
    label: robotics.reading.read outputs
    pointer: ''
    constraint: anyOf
```

Результат, не прошедший контракт, не сохраняется, статус не меняется, и исполнитель шлёт исправленный. Три поля можно добавить всегда, что бы ни говорил контракт: `brief` — постановка, как её поняли на деле; `assumptions` и `open_questions` — списки текстов.

<!-- run -->
```sh
flowkit --session worker assignments.complete $(cat ~/id) --request-id answer --outputs '{
  summary: kalman-divergence,
  answer: "Фильтр расходится, когда шум процесса занижен.",
  assumptions: ["Речь о линейном фильтре"]}' > /dev/null
flowkit assignments.get $(cat ~/id) | grep -A 8 '^status'
```

<!-- output -->
```
status: completed
revision: 4
outputs:
  summary: kalman-divergence
  answer: Фильтр расходится, когда шум процесса занижен.
  assumptions:
  - Речь о линейном фильтре
```

FlowKit проверяет только **форму**. Верен ли ответ, есть ли заметка `kalman-divergence` и хороша ли она, судит заказчик. Если результат плох, заказчик пишет `problem` в той же форме; `outputs` убираются из записи, а исполнитель видит претензию при следующем `open`, `get` или `resume`.

Сданное поручение не закрывает работу. Работа из `--work` остаётся `active`, и закрывает её тот, кто за неё отвечает, командой [`set`](work-closing.md).

## Кто узнаёт о шаге

Поручение никого не будит. Заказчик узнаёт о результате от своей среды, когда та сообщает, что субагент закончил, или спрашивает `get` или `resume`. Исполнитель узнаёт об исправлении, только когда спросит снова; для этого годится среда, где заказчик может писать работающему субагенту.

`flowkit assignments.resume` без `id` перечисляет то, что сессия заказала или исполняет, начиная со старого, [страницами](command-arguments.md): `id`, адрес, работа, родитель, сессии, статус и `revision`. Это путь назад после потери контекста. С `id` он возвращает всю запись; исполнитель получает ещё `children` — поручения, созданные им с `--parent-id`, с результатами и претензиями.

## Если навык изменился

Поручение фиксирует, о чём просили. Если потом меняется то, что формирует задачу, `open`, `complete`, `problem`, `correct` и создание дочернего поручения отклоняются с `assignment_changed`. Меняют задачу:

- версия или содержимое расширения, его экземпляра или заказчика;
- любое поле `instance.yaml` у них, например настройка, местное правило или описание;
- маршрут в адресе или видимость расширения;
- выключенный навык или исчезнувший экземпляр.

У расширения в рабочем режиме сравниваются только объявления и контракты, а не тексты: автор правит их всё время. Местное правило в отдельном файле сравнивается по пути файла: исполнитель получает его текст таким, какой он при открытии поручения, и правка не меняет поручение. Текст правил репозитория и [добавки пользователя](extension-rules.md) тоже берутся при открытии. Если пользовательское правило выключило нужный навык или направило вызов к другой цели, поручение отклоняется с `assignment_changed`.

Сама запись остаётся читаемой: `get`, `resume` и повторённые запросы работают, и готовый результат не теряется. Всё остальное в проекте, например заметки, работы и другие экземпляры, меняется свободно. Выход — новое поручение с той же постановкой. Старое оживает только после отмены изменения: сравнение идёт с тем временем, поэтому та же версия и те же правила снова делают его годным.
