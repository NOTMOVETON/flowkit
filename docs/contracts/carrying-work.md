# Какая сессия ведёт работу?

Та, что сделала работу `active` или открыла для неё навык с `--work`. Она узнаёт об изменениях самой работы и заметок из её `materials`. `set` и операция при этом освобождают остальных, а открытие навыка — нет, поэтому ведущих может быть и несколько.

## Кто становится ведущей

| Действие | Что с другими ведущими этой работы |
|---|---|
| `flowkit set <instance> works.<name> status=active`, даже если работа уже `active` | Освобождаются |
| Операция, которую вызвала сессия, делает работу `active` | Освобождаются |
| `flowkit open <instance>.<skill> --work <name>`, если после этого работа `active` | Остаются |

Работа, ставшая `active` после правки файла состояния, новой ведущей не получает: неизвестно, кто это сделал. `reopen` даёт статус `open`, поэтому тоже никого не привязывает.

## Материалы

Материалы читаются в момент, когда разбирают событие. Заметка, добавленная в `materials` позже, покрыта с того времени, как сессия взяла работу: изменение, ставшее с тех пор событием (у заметки есть правило или она материал другой ведомой работы), сообщат теперь. Убранная из `materials` заметка больше не покрыта.

По той же причине о материалах ничего не говорят, когда сессия работу уже не ведёт, даже об изменении, сделанном раньше и не дошедшем до неё.

## Узнаёт ли прежняя ведущая, что всё

| Чем кончилось | Сообщают ли ей |
|---|---|
| Другая сессия закрыла работу или дала ей статус не `active` | Да, это последнее, что она слышит о работе |
| То же сделали в файле состояния | Да |
| Она сама закрыла или приостановила работу | Нет, она знает |
| Другая сессия ещё раз сделала `active`-работу `active` и тем забрала её | Нет. Ни об этом, ни о том, что тот же `set` изменил ещё. В следующем `follow` работы нет |

```mermaid
sequenceDiagram
    participant a as Сессия A
    participant f as FlowKit
    participant b as Сессия B
    a->>f: set status=active
    Note over a,f: A ведёт работу
    b->>f: set status=active
    Note over a,f: A освобождена молча
    Note over b,f: B ведёт работу
    b->>f: set status=done
    Note over a,f: о закрытии A тоже не услышит
```

На схеме последняя строка таблицы: перехват проходит молча.

В примере первая сессия снова берёт работу после своего `unfollow`, а потом сессия `second` ещё раз делает `active`-работу `active`:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
mkdir robotics/arm/решения
flowkit describe robotics.arm решения --about "Принятые решения" --on-change notify
echo "# Бюджет задержки" > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.arm "решения/Бюджет задержки.md"
flowkit set robotics.arm works.расчёт title="Расчёт задержки" status=active materials+=бюджет-задержки
flowkit follow robotics.reading
flowkit unfollow robotics.arm
-->

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт status=active
flowkit --session second state robotics.arm works.расчёт
flowkit --session second set robotics.arm works.расчёт status=active
flowkit --session second follow
flowkit follow
```

<!-- output -->
```
...
bound:
- instance: robotics.arm
  why: work
  work: works.расчёт
bound:
- instance: robotics.reading
  why: follow
```

Первый список — у `second`, второй — у первой сессии: работы в нём нет.

## Если о работе нужно знать в любом случае

Следите за экземпляром: тогда о работах сообщают, кто бы их ни вёл.

Нарушение видно, если две сессии по очереди сделали работу `active` командой `set`, а в списках [привязок](bindings.md) она есть у обеих.
