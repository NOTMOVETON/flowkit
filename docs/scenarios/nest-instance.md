# Как сделать из папки с заметками отдельный экземпляр?

Выполните `flowkit connect core <folder>` или попросите агента. Заметки этой папки переезжают из карты внешнего экземпляра в новую карту в самой папке с теми же именами, редакциями и ссылками, а ссылки снаружи переписываются на новый адрес. Файлы на диске не перемещаются. Это нужно, когда папке требуются свои местные правила, состояние или метод. Если ей нужно только описание, пусть остаётся папкой.

```mermaid
flowchart LR
    subgraph before["До"]
        m1["Карта robotics:<br/>dds, latency, firmware"]
    end
    subgraph after_["После connect"]
        m2["Карта robotics: dds"]
        m3["Карта robotics.arm:<br/>latency, firmware"]
        m2 -->|"ссылка на robotics.arm:latency"| m3
    end
    before --> after_
```

Пример: вы владелец вики. У `robotics` есть зарегистрированные заметки в `robotics/arm`, заметка снаружи, которая ссылается на одну из них, и работа. Манипулятор вырос в отдельную тему.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/arm
printf '# Бюджет задержки\n\nЗадержка 5 мс.\n' > robotics/arm/latency.md
printf '# Прошивка\n' > robotics/arm/firmware.md
printf '# Обзор DDS\n' > robotics/dds.md
flowkit register robotics dds.md arm
flowkit describe robotics arm --about "Всё про манипулятор"
flowkit link robotics dds based_on latency
flowkit set robotics works.motor title="Подобрать мотор"
-->

## До

<!-- run -->
```sh
cd ~/wiki
cat robotics/map.yaml
```

<!-- output -->
```
format: 1
folders:
  arm:
    about: Всё про манипулятор
files:
  arm/firmware.md:
    id: firmware
    type: note
    edition: 1
    digest: sha256:<digest>
  arm/latency.md:
    id: latency
    type: note
    edition: 1
    digest: sha256:<digest>
  dds.md:
    id: dds
    type: note
    links:
      based_on:
      - latency
    edition: 1
    digest: sha256:<digest>
```

## Подключите папку

<!-- run -->
```sh
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
extension: core@1.0.0
reconnected: false
initialize: robotics.arm.initialize
transferred:
  from: robotics
  notes: 2
  references: 1
notices:
- code: existing_content
  message: The folder already had files. Nothing was moved; describe its folders and notes in the map.
```

`transferred` говорит, что две заметки сменили карту и переписана одна ссылка. Уведомление в ответе (`existing_content`) — о файлах: они там же, где были.

## Проверьте результат

<!-- run -->
```sh
cat robotics/map.yaml robotics/arm/map.yaml
```

<!-- output -->
```
format: 1
folders:
  arm:
    about: Всё про манипулятор
files:
  dds.md:
    id: dds
    type: note
    links:
      based_on:
      - robotics.arm:latency
    edition: 1
    digest: sha256:<digest>
format: 1
folders: {}
files:
  firmware.md:
    id: firmware
    type: note
    edition: 1
    digest: sha256:<digest>
  latency.md:
    id: latency
    type: note
    edition: 1
    digest: sha256:<digest>
```

Цель достигнута: в новой карте лежат заметки с путями внутри папки, а внешняя ссылается на `robotics.arm:latency`. Что осталось у `robotics`:

- описание самой папки `arm`, потому что `robotics` по-прежнему показывает эту папку (описания папок ниже `arm` переехали с заметками);
- его работа, даже если она про манипулятор.

У нового экземпляра своё пустое состояние и нет местных правил. Правила `robotics` он не берёт: они не наследуются. [Что общего у вложенного экземпляра с внешним](../concepts/nested-instance.md).

Адрес складывается из имён экземпляров вокруг папки. Экземпляр в корневой папке проекта в нём не участвует, а `--name` задаёт последнюю часть вместо имени папки.

Если имя заметки в новой карте уже занято или там есть редакции под этим именем, заметка получает другое имя, и ответ называет её в `renamed`. Если перенос невозможен, экземпляр всё равно подключается, причину называет `transfer_problem`, а записи заметок остаются во внешней карте.

Свернуть папку обратно во внешний экземпляр можно [отключением с `--merge-into-parent`](disconnect-instance.md). Если папку надо передвинуть — [перенос папки экземпляра](move-instance-folder.md). Аргументы: [`connect`](../reference/commands/extensions.md#connect).
