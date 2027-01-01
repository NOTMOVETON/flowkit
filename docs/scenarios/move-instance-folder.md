# Как перенести папку экземпляра и не потерять ссылки?

FlowKit находит экземпляр по пути в `flowkit.yaml`. Если передвинуть папку через `mv` или файловый менеджер, этот экземпляр выключается, а сообщение подсказывает, где может быть папка. Подключите папку на новом месте, а ссылки на старый адрес исправьте командой `flowkit relink <old> <new>`.

```mermaid
flowchart TB
    mv["mv папки"] --> broken["Экземпляр в broken:<br/>нет instance.yaml"]
    broken -->|"disconnect и connect"| back["Подключён под новым адресом"]
    back -->|"problems"| lost["Ссылки на старый адрес<br/>в lost_addresses"]
    lost -->|"relink"| ok["Ссылки ведут по новому адресу"]
```

Пример: во вложенном экземпляре `robotics.arm` есть заметка `latency`, а `robotics` ссылается на неё.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/arm
printf '# Бюджет задержки\n\nЗадержка 5 мс.\n' > robotics/arm/latency.md
printf '# Обзор DDS\n' > robotics/dds.md
flowkit register robotics dds.md arm/latency.md
flowkit link robotics dds based_on latency
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
-->

## Передвиньте и подключите заново

<!-- run -->
```sh
mkdir hardware && mv robotics/arm hardware/arm
flowkit status
```

<!-- output -->
```
...
broken:
- address: robotics.arm
  path: robotics/arm
  extension: null
  reason:
    code: missing_file
    message: 'robotics/arm has no instance.yaml: the folder was deleted or moved. Restore it, or disconnect the instance. It may be hardware/arm now, which has the same name; then run: flowkit disconnect robotics.arm && flowkit connect core hardware/arm'
...
```

Папка забрала с собой заметки, карту, состояние и правила. Когда FlowKit [узнаёт перенесённую папку](../contracts/connecting.md#подключение-перенесённой-папки), за ней следуют [привязки сессий](../contracts/binding-lifetime.md), ожидающие уведомления и отметки о правках извне. Выполните команду из сообщения:

<!-- run -->
```sh
flowkit disconnect robotics.arm && flowkit connect core hardware/arm
flowkit problems --all
```

<!-- output -->
```
address: robotics.arm
path: robotics/arm
connected: false
address: arm
path: hardware/arm
extension: core@1.0.0
reconnected: true
initialize: arm.initialize
addresses_changed:
  robotics.arm: arm
stale_references:
  robotics.arm: 1
instances:
- instance: robotics
  lost_addresses:
  - address: robotics.arm
    links: 1
    relink: relink robotics.arm arm
  dangling_links:
  - note: dds
    relation: based_on
    target: robotics.arm:latency
    reason: unknown_instance
...
```

Папка больше не внутри `robotics`, поэтому адрес теперь `arm`. `addresses_changed` показывает, что FlowKit узнал папку по заметкам. Ссылки пока хранят старый адрес. `problems` называет их в `lost_addresses` вместе с командой для исправления:

<!-- run -->
```sh
flowkit relink robotics.arm arm
```

<!-- output -->
```
from: robotics.arm
to: arm
references: 1
changed:
- instance: robotics
  kind: links
  file: /home/you/wiki/robotics/map.yaml
  references: 1
```

Новое место — это догадка: FlowKit ищет неподключённую папку с `instance.yaml`. Убедитесь, что папка та самая, прежде чем выполнять команду, особенно если вы её не переносили, а удалили. Если кандидатов несколько, сообщение называет их. Если ни одного, оно предлагает восстановить папку или отключить экземпляр.

После переноса адрес может и не измениться: например, с `--name` или когда папка из корня проекта уходит внутрь обычной папки. Тогда исправлять ссылки не нужно. Если FlowKit узнал папку, ожидающие уведомления появляются на новом месте. [Что меняет новый адрес](../contracts/changed-addresses.md).

## Когда вокруг появляется экземпляр

Адрес меняется и тогда, когда экземпляру дают другое имя или вокруг него подключают или отключают экземпляр:

<!-- run -->
```sh
flowkit connect core hardware
```

<!-- output -->
```
address: hardware
path: hardware
extension: core@1.0.0
reconnected: false
initialize: hardware.initialize
addresses_changed:
  arm: hardware.arm
stale_references:
  arm: 1
```

`stale_references` считает ссылки, которые ещё называют старый адрес. Исправьте их так же:

<!-- run -->
```sh
flowkit relink arm hardware.arm
flowkit links robotics dds
```

<!-- output -->
```
...
instance: robotics
note: dds
outgoing:
- relation: based_on
  note: hardware.arm:latency
  type: note
  path: hardware/arm/latency.md
incoming: []
```

`relink` работает только для адреса, которого больше нет ни у одного экземпляра. Иначе он отказывает с `invalid_request` и ничего не меняет. Что он исправляет и до чего не дотягивается (например, до адреса в тексте заметки) — в [смене адресов](../contracts/relink.md). Аргументы: [`relink`](../reference/commands/notes.md#relink).
