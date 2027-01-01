# Как FlowKit узнаёт файл, переехавший в другой экземпляр?

Если файл перенесли в папку другого экземпляра и больше ничего в нём не меняли, ближайшая проверка любого из двух экземпляров узнаёт его по контрольной сумме, [как и внутри одного](moved-files.md). То же делает `register` этого файла. Если по сумме узнать нельзя, например файл правили, заметку называют сами: `--moved-from <address>:<id>`. Что сохраняется у заметки после этого, описано в [передаче заметок](notes-changing-instance.md).

```mermaid
flowchart TD
    m["Файл появился в другом<br/>экземпляре"] --> q{"Один потерянный и один<br/>новый с той же суммой?"}
    q -- "да" --> a["Заметка передаётся сама:<br/>crossed"]
    q -- "нет" --> n["Старая заметка missing,<br/>файл новый"]
    n --> f["register --moved-from<br/>address:id"]
```

Ничего не угадывается: как только кандидатов не один, решает человек или агент.

## Неизменённый файл узнаётся сам

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir robotics/arm
echo "Мотор держит 2 А." > robotics/arm/мотор.md
echo "Обзор стенда." > robotics/обзор.md
flowkit register robotics .
echo "После замены: 3 А." >> robotics/arm/мотор.md
flowkit register robotics arm/мотор.md
-->

<!-- run -->
```sh
flowkit connect core reading --description "Чтение"
mv robotics/arm/мотор.md reading/мотор.md
flowkit check reading
```

<!-- output -->
```
  crossed:
  - from: robotics:мотор
    to: reading:мотор
    path: reading/мотор.md
```

`path` указан относительно проекта. Файл узнаётся, если выполнены все условия:

- ровно одна заметка во всех работающих экземплярах потеряла файл и имела эту контрольную сумму;
- ровно один незарегистрированный файл во всех работающих экземплярах имеет эту сумму сейчас;
- читаются все карты проекта. Иначе потерянная заметка может быть в нечитаемой, и FlowKit ждёт. Сюда же относится [сломанный экземпляр](broken-instance-reasons.md), чья папка пропала.

## Переехал и изменился

Если файл скопировали в два экземпляра и удалили оригинал, заметка остаётся `missing` там, где была, а оба файла — незарегистрированными. Тогда, и всякий раз, когда файл ещё и **правили**, назовите заметку:

<!-- run -->
```sh
mv reading/мотор.md robotics/двигатель.md
echo "Заменили на шаговый." >> robotics/двигатель.md
flowkit register robotics двигатель.md --moved-from reading:мотор
```

<!-- output -->
```
instance: robotics
crossed:
- from: reading:мотор
  to: robotics:мотор
  path: robotics/двигатель.md
notes:
- status: changed
  path: двигатель.md
  id: мотор
  type: note
  edition: 3
...
```

Сначала передаётся заметка со своей редакцией 2, затем правка регистрируется редакцией 3. Без `--moved-from` получилась бы новая заметка с редакцией 1, а `reading:мотор` так и осталась бы пропавшей. Это поправимо: та же команда с `--moved-from` соединит две записи.

## Отказы --moved-from

| Ошибка | Условие |
|---|---|
| `invalid_request` | Файл названной заметки на месте, значит его не переносили |
| `not_registered` | В том экземпляре такой заметки нет |
| `broken_instance` | Экземпляр сломан |
| `changed_outside` | Кто-то другой поправил текст до переноса. Ничего не передаётся до `accept <instance> <path> --moved-from <address>:<id>` |

У `accept` с `--moved-from`, называющим не пропавшую заметку, ошибка `unknown_note`.

<!-- run: fails -->
```sh
flowkit register robotics двигатель.md --moved-from robotics.arm:мотор
flowkit register robotics обзор.md --moved-from reading:мотор
```

<!-- output -->
```
error:
  code: not_registered
...
```

Первая команда здесь проходит: адреса `robotics.arm` нет ни у одного экземпляра, поэтому весь текст считается прежним путём, который никогда не был заметкой, и не учитывается. Ошибку даёт вторая: в `reading` такой заметки уже нет. Поэтому читайте статус в ответе.
