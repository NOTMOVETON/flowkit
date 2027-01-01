# Что делать, когда заметка, на которую опираются, изменилась?

Прочитайте обе редакции и проверьте опирающуюся заметку. Если она всё ещё верна, переставьте закреплённую ссылку на новую редакцию, если нет — исправьте. Потом подтвердите уведомление: `flowkit notices <instance> --ack`.

Когда у заметки регистрируют новую редакцию, каждый экземпляр, где есть ссылающаяся на неё заметка, получает уведомление. Оно показывается каждой сессии, входящей в экземпляр, и считается во вводном тексте проекта, пока кто-нибудь не проверит опирающуюся заметку и не подтвердит его.

```mermaid
sequenceDiagram
    participant a as Агент
    participant f as FlowKit
    a->>f: open robotics.arm
    f-->>a: уведомление об обзоре
    a->>f: read редакции 1 и текущей
    a->>a: проверяет решение
    a->>f: unlink и link с новой редакцией
    a->>f: notices robotics.arm --ack
```

Здесь решение `бюджет-задержки` в `robotics.arm` опирается на `robotics:обзор-dds@1`, а вы поправили обзор и [приняли правку](decide-on-outside-edit.md): он стал редакцией 2.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
mkdir -p robotics/обзоры robotics/arm/решения
printf '# Обзор DDS\n\nDDS передаёт сообщения без брокера. Задержка зависит от настроек QoS.\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Бюджет задержки\n\nНа обмен сообщениями отводим 4 мс.\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics обзоры
flowkit register robotics.arm решения
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds@1
echo "Проверено на CycloneDDS." >> "robotics/обзоры/Обзор DDS.md"
flowkit check robotics --session tomorrow
flowkit accept robotics обзор-dds --session tomorrow
-->

<!-- run -->
```sh
flowkit open robotics.arm --session tomorrow
```

<!-- output -->
```
...
## Notices

These notes got new texts. Check whether the notes that rely on them are still right, then run `notices robotics.arm --ack`.

- `robotics:обзор-dds` changed, edition 1 → 2; `бюджет-задержки` relies on it
...
```

Агент читает оба текста. `flowkit read robotics.arm robotics:обзор-dds@1` даёт файл той редакции, на которую опиралось решение, `flowkit read robotics.arm robotics:обзор-dds` — текущий. Если решение держится, ссылку переставляют на проверенную редакцию; если нет, решение переделывают. Затем уведомление подтверждают.

<!-- run -->
```sh
flowkit unlink robotics.arm бюджет-задержки based_on robotics:обзор-dds@1
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds@2
flowkit notices robotics.arm --ack
```

<!-- output -->
```
...
notices:
- target: robotics:обзор-dds
  from: 1
  to: 2
  notes:
  - note: бюджет-задержки
    relation: based_on
    pinned: 1
  text: '`robotics:обзор-dds` changed, edition 1 → 2; `бюджет-задержки` relies on it'
acknowledged: true
```

Цель достигнута: в карте ваш текст как редакция 2, решение проверено по нему, а `flowkit notices robotics.arm` ничего не перечисляет.

Несколько изменений до подтверждения дают одно уведомление, от первой редакции к последней. `--ack` подтверждает все перечисленные уведомления экземпляра сразу, для всех сессий. Кому сообщают и как уведомления следуют за переименованными заметками — [в контракте](../contracts/dependents.md).
