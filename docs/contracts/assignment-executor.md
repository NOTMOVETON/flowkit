# Кто может исполнить поручение?

Исполнитель у поручения один. Его называют заранее или им становится первый, кто откроет поручение по `id`. Сам `id` и есть разрешение: он случайный и известен только заказчику, поэтому заказчик передаёт его субагенту как часть задания, и никто другой не займёт поручение случайно.

```mermaid
flowchart TB
  create["assignments.create"] --> kind{"Кто исполнитель?"}
  kind -->|"--delegate"| free["Свободно: ждёт первого, кто откроет"]
  kind -->|"--child-session"| named["Сессия с названным ключом"]
  kind -->|"ничего"| self["Сессия заказчика"]
  free -->|"open чужой сессией"| taken["Занято этой сессией"]
  free -->|"open заказчиком"| denied["assignment_unclaimed"]
  taken -->|"open другой сессией"| claimed["assignment_claimed"]
```

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
flowkit assignments.create robotics.reading.read --delegate --request-id read-kalman \
  --inputs '{source: "https://example.org/kalman", question: "Когда фильтр расходится?"}' \
  | sed -n 's/^id: //p' > ~/id
-->

## Кто первый

С `--delegate` исполнителем становится первая сессия, **кроме заказчика**, которая выполнит `flowkit open --assignment <id>`. Все следующие получают отказ:

<!-- run: fails -->
```sh
flowkit --session worker open --assignment $(cat ~/id) > /dev/null
flowkit --session late open --assignment $(cat ~/id)
```

<!-- output -->
```
error:
  code: assignment_claimed
  message: Another session has opened this assignment and executes it; its status is open. An assignment has one executor. Its owner can create another one.
...
```

Поручение занимается, только когда исполнитель действительно получил тексты. Если `open` не прошёл, потому что работа [заблокирована](works.md), предел размера не оставил ничего полезного или вызов отменён, поручение остаётся свободным. `open --assignment` берёт адрес, постановку, заказчика и работу из записи; передать их тоже — `invalid_request`.

Забрать занятое поручение у исполнителя нельзя, и само оно не освобождается ни через какое время. Если субагент пропал, создайте новое поручение. Если исполнитель потерял контекст, но сохранил ключ сессии, `open --assignment <id> --full` даёт все тексты снова.

## Кому что можно

| Сессия | `get`, `resume <id>`, `attachment` | `open` | `complete` | `problem` | `correct` |
|---|---|---|---|---|---|
| Заказчик | Да | Только если он и исполнитель | Только если он и исполнитель | О результате | Да |
| Исполнитель | Да | Да | Да | О постановке | Нет |
| Другая | Нет | Занимает свободное | Нет | Нет | Нет |

Отказы:

| Код | Когда |
|---|---|
| `assignment_unclaimed` | Исполнителя ещё нет |
| `assignment_claimed` | Поручение занято другой сессией |
| `assignment_forbidden` | Сессия участвует, но сейчас не её очередь (`actor` называет чья), или не участвует в поручении без `--delegate` |
| `assignment_not_found` | Неизвестный `id` |

Сессии различаются только [ключами](session-keys.md). Это не даёт агентам мешать друг другу, но не защищает от программы того же пользователя, которая передаст чужой ключ.
