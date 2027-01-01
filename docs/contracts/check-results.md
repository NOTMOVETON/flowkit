# Что отвечают check и note-status?

`check` отвечает по экземплярам: сколько заметок не изменилось и какие изменены, пропали, перенесены или появились. `note-status` отвечает про один файл: заметка это или нет и в каком она состоянии. Сами статусы описаны в [обнаружении изменений](change-detection.md).

## Ответ check

В этом примере после регистрации появились один незнакомый файл с кодом, одна новая заметка и одна правка:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/обзоры robotics/код
echo "DDS передаёт сообщения без брокера." > robotics/обзоры/dds.md
echo "Опрос датчиков раз в 5 мс." > robotics/датчики.md
flowkit describe robotics обзоры --about "Обзоры технологий"
flowkit register robotics обзоры/dds.md датчики.md
echo "print('stand')" > robotics/код/stand.py
echo "MQTT работает через брокера." > robotics/обзоры/mqtt.md
echo "Проверено на CycloneDDS." >> robotics/обзоры/dds.md
flowkit check robotics --session tomorrow
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 1
  other_unregistered: 1
  changed:
  - path: обзоры/dds.md
    id: dds
    outside: true
  new:
  - обзоры/mqtt.md
```

`instances` содержит запись на каждый осмотренный экземпляр:

| Поле | Значение |
|---|---|
| `instance` | Его адрес |
| `unchanged` | Число заметок с зарегистрированным текстом |
| `other_unregistered` | Число незарегистрированных файлов вне мест для заметок; нет поля, если их нет |
| `changed` | `{path, id}`, с `outside: true`, если решать владельцу |
| `missing` | `{path, id}` |
| `moved` | `{path, id, previous_path}`, а также то, на что ссылается текст (`unlinked_prose`, `broken_prose`), заметки, чей текст ведёт на старый путь (`stale_prose`), и те, что опираются на эту (`dependents`), как в ответе `register` |
| `new` | Пути |
| `crossed` | `{from, to, path}` заметок, [сменивших экземпляр](crossed-files.md) |
| `claimed_twice` | [Файлы, записанные в двух картах](claimed-twice.md) |
| `problem` | `{code, message}` вместо всего перечисленного, когда `check` без экземпляра встретил карту, которую не может прочитать |

Пустые списки опускаются. В списке не больше 20 записей, если назван экземпляр, и 5, если нет; другие части дают `--limit` и `--offset`, а `counts` называет полные размеры, как только что-то не вошло. `check` без экземпляра пропускает сломанные экземпляры (их называет `status`); `check` сломанного отказывает с `broken_instance`. Рядом с `instances` поле `effects` показывает [результаты правил на изменение](rule-effects.md).

Если в ответе есть `missing`, `new` или `crossed`, поле `not_checked` перечисляет повреждённые файлы и сломанные экземпляры в виде `[{instance, problem: {code, message}}]`. Там может быть запись о пропавшей заметке, новом файле или ссылка на них. Нечитаемый файл задерживает [передачу заметки между экземплярами](handover-failures.md), пока файл не починят.

Проверка пишет в карты, только чтобы следовать за переносом, внутри экземпляра или через границу. Редакцию она не поднимает, правку не регистрирует и файлы не трогает.

## Что обёртка узнаёт об одном файле

`note-status <path>` говорит, чем файл приходится проекту. Путь абсолютный или относительно проекта. Для файла, который не заметка, команда не отказывает.

<!-- run -->
```sh
flowkit note-status robotics/обзоры/mqtt.md
flowkit note-status robotics/map.yaml
```

<!-- output -->
```
instance: robotics
path: обзоры/mqtt.md
status: new
candidate: true
instance: null
path: robotics/map.yaml
status: none
candidate: false
```

| Поле | Значение |
|---|---|
| `instance`, `path` | Экземпляр и путь в нём; для файла, не способного стать заметкой, `instance: null` и переданный путь |
| `status` | `none`, `new`, `unchanged`, `changed` или `missing` |
| `id` | Только у зарегистрированной заметки |
| `candidate` | Можно ли обёртке регистрировать правку без спроса: да для зарегистрированной заметки и для файла, который `check` показал бы как `new` |
| `outside` | Только с `--before-edit`, когда у заметки уже есть правка и нет правила на изменение: `path`, `id`, разница (`added`, `removed`, `diff`), `choices` с текстом трёх вариантов и `first`, равный false, если сессии уже говорили |

`--before-edit` делает ещё три вещи с неизменённой заметкой: создаёт копию, нужную для [`revert`](accept-revert.md), если её нет, снимает отметку, которая больше не действует, и запоминает [подготовку к редактированию](outside-edits.md#что-запоминает-проверка-перед-правкой) той же редакции на 120 секунд.
