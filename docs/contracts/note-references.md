# Как сослаться на заметку, работу или редакцию?

Ссылка на заметку — это адрес её экземпляра и её имя: `robotics:обзор-dds`. Внутри своего экземпляра хватает имени. Суффикс `@<edition>` называет конкретную редакцию. Работы и другое состояние называют иначе: адрес и `<part>.<record>` двумя отдельными значениями. Сами адреса описаны в [заметке об адресах](addresses.md).

## Форма ссылки

`[<address>:]<id>[@<edition>]`

| Написано | Значит |
|---|---|
| `обзор-dds` | заметка того же экземпляра, текущая редакция |
| `robotics:обзор-dds` | заметка экземпляра `robotics` |
| `robotics:обзор-dds@2` | её редакция 2, какая бы ни была текущей |
| `обзор-dds@2` | редакция 2 заметки того же экземпляра |

«Тот же экземпляр» — тот, в чьей карте, работе или команде стоит ссылка. Перед записью в файл FlowKit убирает собственный адрес экземпляра: в `robotics` ссылка `robotics:обзор-dds` сокращается до `обзор-dds`, а значит то же самое.

Имя заметки постоянное, его даёт [карта](map-yaml.md). Это не путь и не заголовок. Номер редакции — целое число от 1 без ведущих нулей. Когда ссылке стоит называть редакцию, объясняет [заметка о редакциях](../concepts/edition.md).

Некоторые команды принимают вместо имени путь, когда спрашивают о заметке заданного экземпляра. Так делает, например, [`link`](../reference/commands/notes.md#link) для первой заметки, а [`read`](../reference/commands/notes.md#read) не делает. Цель ссылки и ссылка в файле всегда пишутся с именем.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
mkdir -p robotics/parts/arm
flowkit connect core robotics
flowkit connect core robotics/parts/arm --name manipulator
echo "# Обзор DDS" > "robotics/Обзор DDS.md"
echo "# Бюджет задержки" > "robotics/parts/arm/Бюджет задержки.md"
flowkit register robotics "Обзор DDS.md"
flowkit register robotics.manipulator "Бюджет задержки.md"
-->

<!-- run -->
```sh
flowkit link robotics.manipulator бюджет-задержки based_on robotics:обзор-dds@1
flowkit read robotics.manipulator robotics:обзор-dds
```
<!-- output -->
```
instance: robotics.manipulator
note: бюджет-задержки
path: Бюджет задержки.md
added:
- robotics:обзор-dds@1
links:
  based_on:
  - robotics:обзор-dds@1
archived_editions:
- robotics:обзор-dds@1
ref: robotics:обзор-dds
instance: robotics
path: Обзор DDS.md
status: unchanged
id: обзор-dds
type: note
edition: 1
file: /home/you/wiki/robotics/Обзор DDS.md
```

## Работы и другое состояние

Команда называет часть состояния или запись в ней как `<part>` и `<part>.<record>`, всегда вместе с адресом экземпляра: `flowkit set robotics works.обзор …`. Внутри состояния работу называют одним именем, потому что `parent` и `after` не выходят из своего экземпляра. `<address>` и `works.<name>` — два значения, а не один текст с точками.

## Что отклоняется

| Написано | Код | Почему |
|---|---|---|
| `:dds`, `a b`, `a:b:c`, `dds@0`, `dds@01`, `dds@1.0`, `dds@` | `invalid_note_reference` | Не подходит под форму выше |
| `robotics:nothing` | `unknown_note` | Экземпляр есть, но такой заметки в его карте нет |
| редакция больше текущей или та, чей текст не сохранён | `edition_unavailable` при создании ссылки | Закрепить можно только текущую редакцию или старую, которая ещё хранится |
