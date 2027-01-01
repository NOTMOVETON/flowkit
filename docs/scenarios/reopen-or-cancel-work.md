# Как вернуть закрытую работу или отменить ненужную?

Закрытую работу возвращает `reopen`: она снова `open`. Работу, которую делать не будут, закрывают с `status=cancelled`, и агент делает это только с вашего согласия. Писать в закрытую работу, не открыв её заново, нельзя.

Участвуете вы и агент. Начальное состояние: экземпляр `robotics.arm`, где под `контур` были две работы, `часы` и ждавшая их `расчёт`, и обе уже сделаны. Как к этому пришли, показывает [«провести работу»](carry-work.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
flowkit set robotics.arm works.контур title="Контур управления за 10 мс"
flowkit set robotics.arm works.часы title="Проверить часы" parent=контур
flowkit set robotics.arm works.расчёт title="Расчёт задержки" parent=контур after=[часы]
flowkit set robotics.arm works.часы status=done outcome="Часы монотонны"
flowkit set robotics.arm works.расчёт status=done outcome="Укладываемся: 4 мс"
-->

## Открыть заново

Допустим, проверка часов оказалась неверной. `reopen` переносит работу обратно со статусом `open`, убирает её строку у родителя, а её материалы снова следуют за текущими редакциями.

<!-- run -->
```sh
flowkit reopen robotics.arm works.часы
```

<!-- output -->
```
instance: robotics.arm
target: works.часы
status: reopened
fields:
  title: Проверить часы
  parent: контур
  status: open
  outcome: Часы монотонны
  updated: '<date>'
```

Старый `outcome` остаётся в записи, пока вы его не замените. Закрытые работы, ждавшие эту, остаются закрытыми.

## Запись в закрытую работу

Писать в неё без `reopen` нельзя: так законченная работа не оживёт случайно, а её имя не займут заново.

<!-- run: fails -->
```sh
flowkit set robotics.arm works.расчёт now="Пересчитываю"
```

<!-- output -->
```
error:
  code: work_closed
  message: 'The work расчёт is closed: done on <date>. Reopen it, or use another name for new work.'
...
```

## Отменить

Отменённая работа никого не держит: та, что называла её в `after`, может начаться, а ответ скажет об отмене и о причине.

<!-- run -->
```sh
flowkit set robotics.arm works.часы status=cancelled outcome="Часы уже проверены поставщиком"
flowkit set robotics.arm works.замер title="Замер на стенде" after=[часы]
flowkit set robotics.arm works.замер status=active
```

<!-- output -->
```
...
status: changed
fields:
  status: active
cancelled_prerequisites:
- work: часы
  outcome: Часы уже проверены поставщиком
```
