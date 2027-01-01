# Как убрать экземпляр из проекта, не потеряв его данные?

Выполните `flowkit disconnect <address>` или попросите агента. Команда убирает экземпляр из `flowkit.yaml` и не удаляет ни одного файла: в папке остаются заметки, карта, состояние, архив и местные правила, и повторное подключение возвращает всё. Программу экземпляра, которую держит systemd, команда не останавливает: сначала отключите её. Если экземпляр лежит внутри другого и его заметки должны остаться у внешнего, добавьте `--merge-into-parent`.

```mermaid
flowchart TB
    on["robotics.arm подключён:<br/>заметки в своей карте"]
    on -->|"disconnect"| off["Только файлы в папке,<br/>ссылки на них ведут в никуда"]
    on -->|"disconnect --merge-into-parent"| merged["Заметки в карте robotics,<br/>ссылки переписаны"]
    off -->|"connect"| on
    merged -->|"connect"| on
```

Пример: вы владелец вики. В ней есть `robotics`, а внутри — `robotics.arm` с заметкой о задержке, одной работой и ссылкой на эту заметку из внешнего экземпляра. Держать манипулятор отдельно вы больше не хотите.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
mkdir -p robotics/arm/расчёты
printf '# Задержка\n\nЗадержка контура не больше 5 мс.\n' > robotics/arm/расчёты/latency.md
flowkit describe robotics.arm расчёты --about "Расчёты манипулятора"
flowkit register robotics.arm расчёты/latency.md
printf '# Выбор шины\n' > robotics/bus.md
flowkit register robotics bus.md
flowkit link robotics bus based_on robotics.arm:latency
flowkit set robotics.arm works.tune title="Настроить контур"
-->

## Отключите

<!-- run -->
```sh
cd ~/wiki
flowkit disconnect robotics.arm
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
connected: false
notes_left:
  count: 1
  now_unregistered_in: robotics
  hint: The notes keep their entries only in map.yaml of the folder. Connect it again to use them, or connect and then disconnect with merge_into_parent.
```

Папка осталась прежней:

<!-- run -->
```sh
find robotics/arm -type f | sort
```

<!-- output -->
```
robotics/arm/instance.yaml
robotics/arm/map.yaml
robotics/arm/state/works.yaml
robotics/arm/расчёты/latency.md
```

Изменилось то, что видит проект. Файл `arm/расчёты/latency.md` лежит теперь в папке `robotics` без записи в карте, то есть заметкой там не считается, и поиск его не находит. Ссылка, которая вела внутрь отключённого экземпляра, никуда не ведёт:

<!-- run -->
```sh
flowkit problems --all
```

<!-- output -->
```
instances:
- instance: robotics
  other_unregistered: 1
  lost_addresses:
  - address: robotics.arm
    links: 1
  dangling_links:
  - note: bus
    relation: based_on
    target: robotics.arm:latency
    reason: unknown_instance
```

Работы и другое состояние нельзя прочитать командами, пока экземпляр не подключён: они ждут в папке `state/`. Если расширением больше никто в проекте не пользуется, в ответе стоит `extension_removed`, и `flowkit.yaml` его больше не называет. На машине расширение остаётся установленным.

## Программа, которая продолжает работать

`disconnect` не останавливает программу, которую вы отдали systemd командой [`service-enable`](keep-program-running.md). Служба остаётся включённой: запущенная программа работает дальше, а каждый следующий запуск кончается отказом `human_required`, потому что ваше постоянное разрешение было дано подключённому экземпляру. Поэтому посмотрите заранее. Если `flowkit programs <address>` показывает `service: true`, выполните в своём терминале, здесь для программы `board` экземпляра `robotics.reading`:

```sh
flowkit service-disable robotics.reading board
```

Когда экземпляр уже отключён, назовите вместо него папку относительно проекта:

```sh
flowkit service-disable robotics/reading board
```

Старый адрес больше не действует: с ним команда отвечает `changed: false` и службу не трогает. `changed: true` значит, что служба удалена.

## Подключите снова

<!-- run -->
```sh
flowkit connect core robotics/arm
flowkit state robotics.arm works.tune
flowkit problems --all
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
extension: core@1.0.0
reconnected: true
initialize: robotics.arm.initialize
instance: robotics.arm
state:
  works.tune:
    title: Настроить контур
    status: open
    updated: '<date>'
instances: []
```

`reconnected: true` значит, что имеющийся `instance.yaml` взят как есть: с описанием, местными правилами и настройками. Экземпляр вернулся, когда `problems` больше не называет его адрес. Чтобы адрес был прежним, подключайте ту же папку. Имя, заданное через `--name`, хранилось в `flowkit.yaml` и ушло вместе с записью, так что задайте его снова. Если адрес изменился, ссылки исправит `flowkit relink <old> <new>`.

## Отдайте заметки внешнему экземпляру

<!-- run -->
```sh
flowkit disconnect robotics.arm --merge-into-parent
flowkit links robotics bus
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
connected: false
transferred:
  to: robotics
  notes: 1
  references: 1
instance: robotics
note: bus
outgoing:
- relation: based_on
  note: latency
  type: note
  path: robotics/arm/расчёты/latency.md
incoming: []
```

Теперь запись заметки стоит в карте `robotics` с путём `arm/расчёты/latency.md`, с теми же именем, редакциями и ссылками, а ссылка из `bus` переписана с `robotics.arm:latency` на `latency`. Описания папок внутри `arm` переезжают вместе с заметками. На диске ни один файл не перемещён.

Переезжают только заметки. Работы, остальное состояние, местные правила и настройки остаются в папке отключённого экземпляра без дела. Работы, которые должны продолжаться снаружи, закройте или создайте заново.

Назад ведёт тот же `connect`:

<!-- run -->
```sh
flowkit connect core robotics/arm
```

<!-- output -->
```
...
reconnected: true
initialize: robotics.arm.initialize
transferred:
  from: robotics
  notes: 1
  references: 1
```

## Когда внешнего экземпляра нет

`--merge-into-parent` нужен работающий экземпляр вокруг папки:

<!-- run: fails -->
```sh
flowkit disconnect robotics --merge-into-parent
```

<!-- output -->
```
error:
  code: invalid_request
  message: No working instance encloses robotics, so there is none to merge its notes into.
  details:
    address: robotics
```

Ничего не изменилось. Уберите ключ: заметки останутся в карте папки и пригодятся при следующем подключении.

У отключения внешнего экземпляра есть ещё одно следствие: вложенные экземпляры остаются подключёнными, а их адреса становятся короче.

<!-- run -->
```sh
flowkit disconnect robotics
```

<!-- output -->
```
address: robotics
path: robotics
connected: false
addresses_changed:
  robotics.arm: arm
stale_references:
  robotics.arm: 0
```

`stale_references` считает ссылки оставшихся экземпляров, которые ещё называют старый адрес. Их исправляет `flowkit relink`: [что происходит при смене адреса](../contracts/changed-addresses.md). Программе под systemd у экземпляра с новым адресом нужен ещё один `flowkit service-enable`, потому что служба называет старый.

Чтобы удалить данные, после отключения удалите папку сами. Аргументы: [`disconnect`](../reference/commands/extensions.md#disconnect).
