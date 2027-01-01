# Как устроена очередь работ и что о работах видят другие сессии?

Очередь — это порядок записей в файле работ. Она выражает желание и никому ничего не запрещает; переставляют работы командой `move`. Списки при входе показывают только часть работ. Сессии ничего не резервируют: FlowKit лишь подсказывает, что работу недавно трогала другая.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Роборука"
flowkit set robotics.arm works.arm title="Собрать руку"
flowkit set robotics.arm works.firmware title="Прошить контроллер" parent=arm
flowkit set robotics.arm works.wiring title="Развести провода" parent=arm
-->

## Очередь и срочность

`move` меняет место работы среди работ с тем же родителем:

<!-- run -->
```sh
flowkit move robotics.arm works.wiring before firmware
```

<!-- output -->
```
instance: robotics.arm
target: works.wiring
order:
- wiring
- firmware
```

`order` — соседи в новом порядке. Работы с разными родителями и работа сама с собой дают `invalid_request`, закрытая — `work_closed`, незнакомая — `unknown_work`.

`urgent=true` помечает работу и не двигает её. Вводный текст проекта ставит срочные идущие работы первыми, а сессиям, которые узнают о такой работе, велят заняться ею сразу.

## Что где перечислено

| Где | Что видно |
|---|---|
| Вход в экземпляр | Первые 20 живых работ, дочерние под родителем; остальные посчитаны |
| Вводный текст проекта | Только `active`, не больше 20 на все экземпляры |
| `flowkit state <instance>` | Все живые работы, [страницами](state-reading.md) |

Закрытые работы нигде не перечисляются. `state` находит их по имени, а [поиск](search.md) просматривает с `--archive`.

`updated` — местная дата последней команды, изменившей работу. Времени там нет, и кто менял, не сказано.

## Кто ещё открыл эту работу

Ничего не блокируется. FlowKit 12 часов помнит, какие сессии трогали живую работу командами `set`, `reopen`, `move` или `open --work`, и сообщает остальным: `open_in_another_session` в ответах `set` и `state`, "also open in another session" во вводных текстах.

<!-- run -->
```sh
flowkit --session second state robotics.arm works.wiring
```

<!-- output -->
```
...
open_in_another_session:
- works.wiring
```

Это подсказка: договоритесь с той сессией или возьмите другую работу. Она не говорит, что та сессия ещё жива. И её отсутствие не значит, что над работой никто не трудится: чтение через `state` следов не оставляет.
