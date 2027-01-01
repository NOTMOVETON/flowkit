# Что происходит при закрытии работы и как вернуть закрытую?

Работа закрывается командой `set` с `status=done` или `status=cancelled`. Для `done` нужен итог `outcome`, а для обоих — ни одной живой дочерней работы. Закрытая работа уходит из `works.yaml` в архив, а редакции её материалов закрепляются, чтобы было видно, на каком тексте всё решили. `reopen` возвращает работу в конец очереди.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Роборука"
printf '# Задержки\n\nШина CAN отвечает за 2 мс.\n' > robotics/arm/latency.md
flowkit register robotics.arm latency.md --about "Задержки шин руки"
flowkit set robotics.arm works.arm title="Собрать руку"
flowkit set robotics.arm works.wiring title="Развести провода" parent=arm
flowkit set robotics.arm works.motors title="Выбрать моторы" parent=arm
flowkit set robotics.arm works.firmware title="Прошить контроллер" parent=arm after='[wiring, motors]'
flowkit set robotics.arm works.wiring status=done outcome="Провода разведены, экран на шине CAN" materials+=latency
flowkit set robotics.arm works.motors status=cancelled outcome="Взяли готовый привод"
flowkit set robotics.arm works.firmware status=active
-->

## Два условия

`status=done` требует `outcome` — в той же команде или заданный раньше:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.firmware status=done
```

<!-- output -->
```
error:
  code: outcome_required
  message: Say in outcome what came out of firmware to mark it done.
  details:
    work: firmware
```

Для `cancelled` итог не обязателен, но причина поможет тому, кто начнёт ждавшую работу.

Работа с живыми дочерними не закрывается, в том числе в `cancelled`. Дочерние вместе с ней FlowKit не закрывает:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.arm status=cancelled
```

<!-- output -->
```
error:
  code: open_children
  message: 'Close these works below arm first: firmware.'
  details:
    work: arm
    children:
    - firmware
```

## Что происходит за один шаг

```mermaid
flowchart LR
    a["set: status done или cancelled"] --> b{"Дочерних нет, у done есть итог?"}
    b -->|"нет"| r["Отказ, ничего не изменилось"]
    b -->|"да"| c{"Все материалы найдены?"}
    c -->|"нет"| r
    c -->|"да"| d["Закрепить редакции материалов"]
    d --> e["Записать работу в archive/works.yaml"]
    e --> f["Убрать из works.yaml, дописать строку родителю"]
```

Сначала все проверки, потом запись. Архив пишется первым.

1. Работа переезжает из `works.yaml` в файл с тем же именем в папке архива экземпляра, с датой в `closed`. В ответе — `status: closed`, все `fields` и `file`.
2. Её `materials` закрепляются за редакциями этого момента: `latency` становится `latency@1`, и эти тексты FlowKit хранит, даже когда заметки меняются ([старые редакции](editions.md)).
3. Живой родитель получает строку в `done`: итог в одну строку, для отменённой работы `cancelled: <outcome>` или просто `cancelled`. Когда закроют родителя, эти строки уйдут в архив вместе с ним.
4. Сессии, у которых работа была открыта, больше не числятся занятыми ею.

<!-- run -->
```sh
flowkit state robotics.arm works.arm
flowkit state robotics.arm works.wiring
```

<!-- output -->
```
instance: robotics.arm
state:
  works.arm:
    title: Собрать руку
    status: open
    done:
      wiring: Провода разведены, экран на шине CAN
      motors: 'cancelled: Взяли готовый привод'
    updated: '2026-12-31'
instance: robotics.arm
state:
  works.wiring:
    title: Развести провода
    parent: arm
    status: done
    materials:
    - latency@1
    outcome: Провода разведены, экран на шине CAN
    updated: '2026-12-31'
    closed: '2026-12-31'
```

**Если машина остановится** между записью архива и `works.yaml`, работа окажется в обоих файлах и не потеряется. Тогда она считается живой: закройте её ещё раз той же командой, запись в архиве заменится.

## Материалы

`materials` перечисляет заметки, на которые опирается работа: `<id>` для своего экземпляра, `<address>:<id>` для другого. Заметка должна существовать в момент добавления (`unknown_note`). Имеется в виду текущая редакция, поэтому ссылка с редакцией даёт `invalid_value`: редакции запишутся при закрытии.

Пока работа называет заметку, та защищена: ей нельзя дать другое имя (`id_in_use`), а `forget` отказывает (`note_in_use`), если его не заставить. Закрытые работы защищают свои заметки так же. Материал, который всё-таки пропал, покажет [`problems`](problems.md). Как сессии получают последние новости о материалах после закрытия, описано в [контракте о ведении работы](carrying-work.md#материалы).

Ненайденный материал не даёт закрыть работу. Отказ несёт код поиска заметки, например `unknown_note`, а также `work` и `material`; ничего не перемещено. Если заметка пропала насовсем, закройте без неё: `materials-=<reference> status=done outcome="…"`. Тот же выход — для заметки с файлом больше 16 МиБ: текст такого файла FlowKit не хранит, закреплять нечего, и работа с ним не закрывается (`edition_unavailable`).

## Возврат

<!-- run -->
```sh
flowkit reopen robotics.arm works.wiring
```

<!-- output -->
```
instance: robotics.arm
target: works.wiring
status: reopened
fields:
  title: Развести провода
  parent: arm
  status: open
  materials:
  - latency
  outcome: Провода разведены, экран на шине CAN
  updated: '2026-12-31'
deleted_editions:
- latency@1
```

Работа снова `open` и стоит в **конце** очереди. `outcome` остаётся, следующее закрытие может его заменить. `closed` исчезает, `materials` снова следуют за текущими редакциями, а строка в `done` родителя убирается. `deleted_editions` называет сохранённые тексты, которые больше никому не нужны; если таких нет, поля нет. У живой работы не может быть и поля, которого расширение больше не объявляет, а у закрытой может. Такие поля убираются, и `dropped_fields` отдаёт их вместе со значениями, чтобы важное можно было записать заново.

Работы, начатые из-за того, что эта была закрыта, идут дальше. Закрытый родитель остаётся закрытым; верните и его, если он должен ждать. Работу, которая после возврата ждала бы саму себя, `reopen` не возвращает (`work_cycle`, см. [порядок работ](work-order.md#кругов-не-бывает)). Не закрытую работу он не принимает (`invalid_request`), незнакомую — тоже (`unknown_work`, в `known` стоят закрытые).
