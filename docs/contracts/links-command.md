# Что показывает flowkit links?

Ссылки одной заметки в обе стороны по всему проекту: `outgoing` берётся из её записи, `incoming` собирается из всех карт, в том числе сломанных экземпляров, пока сама карта читается. Заметку называют путём или ссылкой.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
echo "DDS передаёт сообщения без брокера." > robotics/dds.md
echo "На обмен отводим 4 мс." > robotics/arm/бюджет.md
flowkit register robotics dds.md
flowkit register robotics.arm бюджет.md
flowkit link robotics.arm бюджет based_on robotics:dds
-->
<!-- run -->
```sh
flowkit links robotics dds
flowkit links robotics.arm robotics:dds
```

<!-- output -->
```
instance: robotics
note: dds
outgoing: []
incoming:
- relation: based_on
  note: robotics.arm:бюджет
  type: note
  path: robotics/arm/бюджет.md
instance: robotics.arm
note: robotics:dds
outgoing: []
incoming:
- relation: based_on
  note: бюджет
  type: note
  path: robotics/arm/бюджет.md
```

Оба вызова спрашивают об одной заметке из двух экземпляров, и ссылки в ответе пишутся так, как они выглядят из спрашивающего.

| Поле ссылки | Значение |
|---|---|
| `relation` | Имя связи |
| `note` | Другая заметка. У исходящей закреплённой здесь стоит `@N` |
| `pinned` | Только у входящих: редакция, на которой закрепила другая заметка |
| `type`, `about`, `path` | Другой заметки; путь относительно проекта |
| `problem` | Вместо трёх предыдущих, когда другую заметку не достать: `unknown_note`, `unknown_instance`, `broken_instance`, `not_visible` или `edition_unavailable` |

Заметка невидимого экземпляра называется, но из её описания не даётся ничего. В каждую сторону не больше 100 ссылок; `--limit`, `--offset` и `counts` работают, как во [всяком перечне](command-answers.md). Ссылки всегда показывают настоящее: карты читаются при каждом вызове, а `.flowkit/maps.json` лишь избавляет от разбора неизменённых. Как поставить и снять ссылку, сказано в [гарантиях о ссылках](links.md).
