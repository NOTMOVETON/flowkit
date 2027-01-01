# Что возвращают read, map, types и links?

`flowkit read <instance> <ref>` превращает ссылку в файл, который надо открыть, и говорит, тот ли в нём зарегистрированный текст. `flowkit map <instance>` перечисляет описанные папки и зарегистрированные заметки. `flowkit types <instance>` — типы заметок и связи, которыми здесь можно пользоваться. `flowkit links <instance> <ref>` — [ссылки заметки](#links-показывает-ссылки-одной-заметки) в обе стороны. Текста заметок ни одна не отдаёт: они дают пути, а файл открывает читающий. Редакцию не поднимает ни одна.

Искать заметку по содержанию помогает [`search`](search.md); эти четыре отвечают, когда вы знаете экземпляр или ссылку. Ответ `read` разобран в [отдельной заметке](read-note.md).

## `map` перечисляет записанное

`map <instance> [<folder>] [--type <type>]` читает только карту. На файлы не смотрит, поэтому не знает, что какой-то изменён или пропал.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/обзоры/сети
echo "DDS передаёт сообщения без брокера." > robotics/обзоры/dds.md
echo "CAN в стенде." > robotics/обзоры/сети/can.md
flowkit describe robotics обзоры --about "Обзоры технологий"
flowkit register robotics обзоры/dds.md --about "Обзор DDS"
flowkit register robotics обзоры/сети/can.md
-->
<!-- run -->
```sh
flowkit map robotics обзоры
```

<!-- output -->
```
instance: robotics
folder: robotics/обзоры
folders:
- path: обзоры
  about: Обзоры технологий
  files: 2
files:
- path: обзоры/dds.md
  id: dds
  type: note
  about: Обзор DDS
  edition: 1
- path: обзоры/сети/can.md
  id: can
  type: note
  edition: 1
```

| Поле | Значение |
|---|---|
| `folder` | Рассматриваемая папка относительно проекта |
| `folders` | Все описанные папки в ней и ниже: `path`, `about`, `on_change`, а в `files` число заметок на любой глубине. Папка без описания, как `обзоры/сети`, не перечисляется |
| `files` | Заметки в ней и ниже по пути: `path`, `id`, `type`, `about`, `edition`, `on_change`. Ссылок нет, их показывает `links` |
| `total` | Число подходящих заметок, когда показаны не все |

Отдаётся не больше 100 заметок; другие части дают `--limit` (до 1000) и `--offset`, см. [страницы списков](command-arguments.md). `--type` оставляет заметки одного типа по короткому имени; папки всё равно перечисляются с полными счётами. Папка или тип, которых нет, дают пустые списки без ошибки. Пути относительны экземпляру, поэтому годятся для `register`, `describe` и `link`. Заметки вложенных экземпляров не входят: у них свои карты. Полные записи со ссылками и суммами стоят в [`map.yaml`](map-yaml.md); читать его можно, а менять только командами.

## `types` перечисляет слова для `--type` и `link`

`types <instance>` даёт типы Core, затем расширения экземпляра, затем его собственные, и связи Core и расширения.

<!-- run -->
```sh
flowkit types robotics
```

<!-- output -->
```
instance: robotics
types:
- name: note
  defined_by: core
  description: The answer to one question, linked to the notes it relies on
  when: Something is worth keeping and no other type of the instance fits it better
...
relations:
- name: based_on
  defined_by: core
  description: The source uses the target as evidence, as a decision or as earlier content. From the conclusion to its ground.
...
- name: about
  defined_by: core
  description: The target is a main subject of the source. From the text to its subject.
```

| Поле типа | Значение |
|---|---|
| `name` | То, что берёт `--type`. `<defined_by>.<name>` тоже принимается и хранится коротким |
| `defined_by` | `core`, имя расширения или `instance` для типа из `instance.yaml` |
| `description`, `when` | Что это за заметка и когда её выбирать |
| `template` | Абсолютный путь к файлу-заготовке; сам он никуда не копируется |
| `on_change` | [Правило на изменение](change-rules.md) всех заметок типа, пока у папки или заметки нет своего |

| Поле связи | Значение |
|---|---|
| `name`, `defined_by`, `description` | Описание говорит, что утверждает ссылка и в какую сторону читается |
| `from`, `to` | Типы с каждой стороны как `<defined_by>.<name>`; нет, когда годятся любые |

Ссылка на заметку экземпляра другого расширения может брать и его связи. `types` вашего экземпляра их не покажет, спросите с адресом того. Правила постановки ссылок — в [гарантиях о ссылках](links.md).

В карте может стоять тип, которого в перечне нет: заметка пришла из другого экземпляра или расширение убрало тип в новой версии. Такую читают, правят и связывают как прежде, только без правила и шаблона, и ни одна связь, ограниченная типами, ей не подходит.

## `links` показывает ссылки одной заметки

`links <instance> <ref>` даёт ссылки в обе стороны по всему проекту: `outgoing` берётся из записи самой заметки, `incoming` собирается из всех карт, в том числе сломанных экземпляров. Карта, которую нельзя прочитать, названа в `not_checked` с причиной: ссылок оттуда в ответе нет.

<!-- setup
flowkit connect core robotics/arm --description "Манипулятор"
echo "На обмен отводим 4 мс." > robotics/arm/бюджет.md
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

Заметка невидимого экземпляра называется, но из её описания не даётся ничего. В каждую сторону не больше 100 ссылок; `--limit`, `--offset` и `counts` работают, как во [всяком перечне](command-arguments.md). Ссылки всегда показывают настоящее: карты читаются при каждом вызове, а `.flowkit/maps.json` лишь избавляет от разбора неизменённых. Как поставить и снять ссылку, сказано в [гарантиях о ссылках](links.md).

Гарантия нарушена, если `read` назвал файл с байтами не той редакции, о которой спрашивали, ссылка без редакции дала архивный текст или `map` перечислил то, чего нет в `map.yaml`. Все аргументы — в [справочнике](../reference/commands/notes.md#read).
