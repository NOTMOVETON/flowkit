# Как перенести или переименовать заметку?

Переносите и переименовывайте любым инструментом. Файл, перенесённый без других изменений, FlowKit находит сам, внутри экземпляра и между экземплярами: имя заметки, редакция и ссылки остаются. Перенесённый и изменённый файл регистрируют с `--moved-from`. Удаление — отдельный разговор: [как удалить заметку](delete-note.md).

```mermaid
flowchart TB
    check["check: файла заметки<br>нет на старом месте"] --> same{"Пара по тексту<br>однозначна?"}
    same -->|"да"| moved["moved или crossed:<br>карта исправлена сама"]
    same -->|"нет"| missing["missing: назовите старый путь<br>через --moved-from"]
```

Пара однозначна, когда ровно один новый файл имеет текст ровно одной пропавшей заметки.

Решение `бюджет-задержки` в `robotics.arm` ссылается на обзор `обзор-dds` в `robotics` связью `based_on`, а в тексте решения есть ссылка на файл обзора.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
mkdir -p robotics/обзоры robotics/arm/решения
printf '# Обзор DDS\n\nDDS без брокера.\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Бюджет задержки\n\nНа обмен 4 мс, см. [обзор]''(<../../обзоры/Обзор DDS.md>).\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics обзоры
flowkit register robotics.arm решения
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds
-->

## Перенести без правок

Агент (или вы в файловом менеджере) переносит обзор и даёт ему имя покороче. Потом экземпляр проверяют; это же происходит при каждом входе сессии в него.

<!-- run -->
```sh
mkdir robotics/статьи
mv "robotics/обзоры/Обзор DDS.md" robotics/статьи/DDS.md
flowkit check robotics
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  moved:
  - path: статьи/DDS.md
    id: обзор-dds
    previous_path: обзоры/Обзор DDS.md
    stale_prose:
    - note: robotics.arm:бюджет-задержки
      link: ../../обзоры/Обзор DDS.md
      line: 3
    dependents:
    - note: robotics.arm:бюджет-задержки
      relation: based_on
```

В карте новый путь, а имя заметки осталось `обзор-dds`: имя выбирается при первой регистрации, и переименование файла его не меняет. Сменить его может `flowkit describe <instance> <note> --id <new>`, но только пока на заметку никто не ссылается, иначе отказ `id_in_use`.

Ссылки в картах называют имена, поэтому все работают. Ссылки в тексте называют пути: `stale_prose` перечисляет те, что ведут на старый. FlowKit ваш текст не правит: агент исправляет строку в решении и регистрирует его.

Перенос в папку другого экземпляра замечается так же. Следующая проверка любого из двух сообщает о нём в `crossed`:

<!-- run -->
```sh
mv robotics/статьи/DDS.md robotics/arm/решения/DDS.md
flowkit check robotics.arm
```

<!-- output -->
```
instances:
- instance: robotics.arm
  unchanged: 2
  crossed:
  - from: robotics:обзор-dds
    to: robotics.arm:обзор-dds
    path: robotics/arm/решения/DDS.md
```

Теперь заметка называется `robotics.arm:обзор-dds`. Ссылки, называвшие её, переписаны во всех картах и в работах, поэтому решение ссылается просто на `обзор-dds`. Что ещё заметка сохраняет и теряет при смене экземпляра — [в контракте](../contracts/notes-changing-instance.md).

Цель достигнута, когда `check` не показывает перенесённый файл ни в `missing`, ни в `new`, а `flowkit links` показывает те же ссылки.

Если перенесены или появились два файла с одинаковым текстом, FlowKit не гадает: назовите старый путь сами, как ниже.

## Если файл заодно изменили

Начало то же, но файл перенесли и изменили раньше, чем что-то его проверило. Содержимое не совпадает, поэтому для FlowKit одна заметка пропала и появился один неизвестный файл:

<!-- run -->
```sh
mv robotics/arm/решения/DDS.md robotics/статьи/DDS.md
echo "Проверено на CycloneDDS." >> robotics/статьи/DDS.md
flowkit check robotics.arm
```

<!-- output -->
```
instances:
- instance: robotics.arm
  unchanged: 1
  missing:
  - path: решения/DDS.md
    id: обзор-dds
```

Агент знает, что перенёс файл, и регистрирует его, называя прежнее место: путь в том же экземпляре или `<address>:<id>` из другого.

<!-- run -->
```sh
flowkit register robotics статьи/DDS.md --moved-from robotics.arm:обзор-dds
```

<!-- output -->
```
instance: robotics
crossed:
- from: robotics.arm:обзор-dds
  to: robotics:обзор-dds
  path: robotics/статьи/DDS.md
notes:
- status: changed
  path: статьи/DDS.md
  id: обзор-dds
  type: note
  edition: 2
  dependents:
  - note: robotics.arm:бюджет-задержки
    relation: based_on
```

Заметка сохраняет имя и ссылки и получает следующую редакцию. Не регистрируйте такой файл без `--moved-from`: он станет новой заметкой, а старая так и останется пропавшей со своими ссылками. Если правка чужая и вы решили её оставить, команда — `flowkit accept robotics статьи/DDS.md --moved-from <old>` ([правки извне](decide-on-outside-edit.md)).
