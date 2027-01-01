# Как отдать часть работы субагенту?

Попросите агента отдать эту часть субагенту. Агент создаёт [поручение](../concepts/assignment.md): навык и заполненную постановку. Имя поручения он вписывает в задание субагенту. Субагент открывает поручение, получает нужные тексты и присылает результат, а FlowKit проверяет его по выходному контракту навыка. Самих агентов FlowKit не запускает: это делает среда агента.

Участвуют агент, с которым вы говорите (он заказчик поручения), и субагент (исполнитель). Цель: субагент пишет конспект одного источника, а результат можно прочитать. Начальное состояние: список чтения `robotics.reading` с зарегистрированной заметкой-источником `dds`.

```mermaid
sequenceDiagram
    participant o as Заказчик
    participant f as FlowKit
    participant e as Субагент
    o->>f: assignments.create с --delegate
    f-->>o: имя поручения
    o->>e: задание с именем поручения
    e->>f: open --assignment
    f-->>e: правила, навык, постановка
    alt постановку можно выполнить
        e->>f: assignments.complete
        Note over f: проверяет форму результата
    else нельзя
        e->>f: assignments.problem
        o->>f: assignments.correct
    end
    o->>f: assignments.get
```

Заказчик и субагент общаются только через имя поручения и его запись. Ветка «нельзя» возвращает вопрос заказчику.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
mkdir -p robotics/reading/sources robotics/reading/summaries
printf '# DDS QoS\n\nDeadline and latency budget.\n' > robotics/reading/sources/dds.md
flowkit register robotics.reading sources/dds.md --type source
-->

## Заказчик создаёт поручение

<!-- run -->
```sh
flowkit assignments.create robotics.reading.read \
  --inputs '{source: dds, question: "От чего зависит задержка?"}' \
  --instructions "Только раздел про QoS." --delegate --request-id read-dds > assignment.txt
cat assignment.txt
```

<!-- output -->
```
...
address: robotics.reading.read
instance: robotics.reading
extension: reading-list@1.0.0
instructions: Только раздел про QoS.
owner_session: reader
session: null
parent_id: null
delegated: true
claimed: false
inputs:
  source: dds
  question: От чего зависит задержка?
status: open
revision: 1
```

Постановка проверяется уже сейчас: без поля или с неверным полем команду отклонят с `schema_validation`, и ничего не создастся. `--request-id` — это ключ, который выбирает агент. Если ответ потерялся и команду с тем же ключом повторили, вернётся то же поручение, а не второе. Файл здесь только хранит имя для следующих команд.

С `--delegate` исполнителем становится первая другая сессия, которая откроет поручение, поэтому имя кладут в задание только этому субагенту. Среда, которая знает ключ сессии исполнителя заранее, может назвать его через `--child-session`.

## Исполнитель открывает поручение

У субагента свой ключ сессии (здесь `исполнитель`), и ему не нужно ничего, кроме имени:

<!-- run -->
```sh
id=$(sed -n 's/^id: //p' assignment.txt)
flowkit open --assignment $id --session исполнитель
```

<!-- output -->
```
# Working with FlowKit
...
# robotics.reading.read
...
### From the assignment

Только раздел про QoS.
...
Send the result with `assignments.complete`. If the brief cannot be carried out, say why with `assignments.problem`.
```

Он получил правила работы с FlowKit, ту часть текста экземпляра, что предназначена для передачи, навык с постановкой и инструкции этого поручения, которые сильнее остальных ([что передаётся](../contracts/delegated-context.md)). В постановке стоит `mode: agent`, поэтому навык велит не спрашивать, а идти дальше с допущениями. Никто другой поручение уже не возьмёт:

<!-- run: fails -->
```sh
id=$(sed -n 's/^id: //p' assignment.txt)
flowkit open --assignment $id --session другой
```

<!-- output -->
```
error:
  code: assignment_claimed
...
```

## Результат

Исполнитель пишет конспект в экземпляре, регистрирует его и возвращает имя заметки в `summary`. Одного `answer` для завершения поручения мало. Если конспект пропущен, поручение остаётся открытым.

<!-- run: fails -->
```sh
id=$(sed -n 's/^id: //p' assignment.txt)
flowkit assignments.complete $id --outputs '{answer: "От настроек QoS."}' --request-id done-1 --session исполнитель
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'robotics.reading.read outputs: {''answer'': ''От настроек QoS.''} is not valid under any of the given schemas'
...
```

<!-- run -->
```sh
id=$(sed -n 's/^id: //p' assignment.txt)
printf '# Задержка DDS\n\nЗависит от настроек QoS.\n' > robotics/reading/summaries/dds-latency.md
flowkit register robotics.reading summaries/dds-latency.md --type summary --session исполнитель
flowkit assignments.complete $id --outputs '{summary: dds-latency, answer: "От настроек QoS."}' --request-id done-2 --session исполнитель
```

<!-- output -->
```
...
status: completed
revision: 2
outputs:
  summary: dds-latency
  answer: От настроек QoS.
```

Ту же запись заказчик читает командой `flowkit assignments.get <id>`. Сам FlowKit о завершении не сообщает: заказчик узнаёт о нём, когда субагент закончит в своей среде, или когда спросит. Цель достигнута, когда `status` равен `completed`, а заметка из `outputs` существует. Содержание заказчик проверяет сам: FlowKit проверяет только форму.

## Если постановку нельзя выполнить

То же поручение, но источник оказался заглушкой из двух строк. Исполнитель не гадает. Вместо результата он сообщает поле, чего ждал, что нашёл и что изменить:

<!-- setup
cd ~/wiki
flowkit assignments.create robotics.reading.read --inputs '{source: dds}' --delegate --request-id read-dds-2 > second.txt
flowkit open --assignment $(sed -n 's/^id: //p' second.txt) --session второй
-->

<!-- run -->
```sh
id=$(sed -n 's/^id: //p' second.txt)
flowkit assignments.problem $id --problem '{field: source, expected: "стандарт целиком", actual: "заметка из двух строк", request: "Дай ссылку на спецификацию"}' --request-id p-1 --session второй
```

<!-- output -->
```
...
status: needs_input
revision: 2
problem:
  field: source
  expected: стандарт целиком
  actual: заметка из двух строк
  request: Дай ссылку на спецификацию
```

Сделанное не теряется, и ничего не завершено. Ответить может только заказчик, причём целой новой постановкой:

<!-- run -->
```sh
id=$(sed -n 's/^id: //p' second.txt)
flowkit assignments.correct $id --inputs '{source: "https://www.omg.org/spec/DDS/"}' --request-id fix-1
```

<!-- output -->
```
...
inputs:
  source: https://www.omg.org/spec/DDS/
status: open
revision: 3
```

Тот же исполнитель открывает поручение снова, читает новую постановку и продолжает. Заказчик может вернуть и негодный результат: `assignments.problem` на завершённом поручении убирает выходы и ставит `needs_output`, а исполнитель завершает поручение заново.

## Что ещё отклоняется

| Случай | Код |
|---|---|
| Создавшая поручение с `--delegate` сессия открывает или завершает его раньше, чем взял кто-то другой | `assignment_unclaimed` |
| Посторонняя сессия просит поручение, которое уже взяли | `assignment_claimed` |
| Заказчик открывает или завершает поручение, взятое субагентом, или исполнитель правит постановку | `assignment_forbidden` |
| Навык, путь к нему или правила его экземпляра изменились после создания | `assignment_changed`; создайте новое |
| Статус не допускает действия, например повторное завершение с другим результатом | `invalid_transition` |

Поручение можно создать и для разового вызова `ext:<extension>.<skill>` ([использовать метод один раз](use-method-once.md)). Исполнитель может создавать дочерние поручения через `--parent-id`, и `flowkit assignments.resume <id>` показывает ему поручение с их результатами. Все правила — [в контракте о поручениях](../contracts/assignments.md).
