# Какое правило на изменение действует на файл?

Действует самое близкое к файлу правило, и только оно: правило самого файла, иначе правило ближайшей описанной папки вокруг него, иначе правило его типа. Правило записано в поле `on_change`, и значений у него три: показать разницу (`notify`), дать подсказку (`{hint: <text>}`) или запустить операцию расширения (`{operation: <name>}`). Что это такое и чем правило не является, объяснено в [понятии «правило на изменение»](../concepts/change-rule.md).

Отдельно описано, [когда правило срабатывает](rule-triggers.md) и [что получает агент](rule-effects.md).

## Где стоят правила

| Место | Кто пишет | На что действует |
|---|---|---|
| `on_change` файла в `map.yaml` | `flowkit describe <instance> <note> --on-change <rule>` | на этот файл |
| `on_change` папки в `map.yaml` | `flowkit describe <instance> <folder> --on-change <rule>` | на все файлы под ней, зарегистрированы они или нет |
| `on_change` типа в `instance.yaml` | человек или агент руками | на зарегистрированные заметки этого типа в экземпляре |
| `on_change` типа в `extension.yaml` | автор расширения | на зарегистрированные заметки этого типа во всех экземплярах |

```mermaid
flowchart TD
    a["Правило самого файла"] -- "нет" --> b["Правило ближайшей папки,<br/>затем папок выше,<br/>до папки экземпляра"]
    b -- "нет" --> c["Правило типа заметки"]
    c -- "нет" --> d["Правила нет"]
```

Поиск идёт сверху вниз и останавливается на первом найденном правиле.

- `describe` с `--on-change null` убирает правило из этого места.
- Папке сначала нужно описание, поэтому в первом вызове передают и `--about`.
- У самой папки экземпляра правила не бывает: `describe <instance> .` отвечает `not_registered`, а карта с папкой `.` не принимается.

## Ближайшее правило заменяет остальные

В примере у типа `source` из расширения `reading-list` есть своя подсказка.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
mkdir -p robotics/reading/sources
echo "# Спецификация DDS" > "robotics/reading/sources/Спецификация DDS.md"
flowkit register robotics.reading "sources/Спецификация DDS.md" --type source --id dds
-->

<!-- run -->
```sh
echo "Раздел 2.2.3 описывает QoS." >> "robotics/reading/sources/Спецификация DDS.md"
flowkit check robotics.reading
```

<!-- output -->
```
instances:
- instance: robotics.reading
  unchanged: 0
  changed:
  - path: sources/Спецификация DDS.md
    id: dds
effects:
- instance: robotics.reading
  path: sources/Спецификация DDS.md
  id: dds
  event: found
  edition: 1
  action: hint
  hint: Check that the summaries linked to this source still agree with it.
```

Правило папки встаёт на его место. Подсказка типа к нему не добавляется:

<!-- run -->
```sh
flowkit describe robotics.reading sources --about "Прочитанные тексты" --on-change '{hint: "Сверь цитаты с новым текстом."}'
flowkit check robotics.reading
```

<!-- output -->
```
...
  action: hint
  hint: Сверь цитаты с новым текстом.
```

А правило файла заменяет и это:

<!-- run -->
```sh
flowkit describe robotics.reading dds --on-change notify
flowkit check robotics.reading
```

<!-- output -->
```
...
  action: notify
  diff: "--- registered/sources/Спецификация DDS.md\n+++ current/sources/Спецификация DDS.md\n@@ -1 +1,2 @@\n # Спецификация DDS\n+Раздел 2.2.3 описывает QoS.\n"
```

Отсюда следует:

- Правила не складываются. `urgent: true` у папки не действует на файл со своим правилом.
- Описанная папка без правила поиск не останавливает. Правило `sources` действует на `sources/2026/a.md`, даже если у `sources/2026` есть описание, но нет правила.
- Значения «ничего» не существует. `--on-change null` на файле только убирает его правило, и снова действует правило папки. Чтобы освободить один файл, вынесите его из папки или ставьте правила на файлы вместо папки.
- Поиск кончается на границе экземпляра. Правило папки в `robotics` не действует на файлы `robotics.reading`: у того [своя карта](../concepts/nested-instance.md).
- У незарегистрированного файла нет ни типа, ни записи в карте, поэтому на него может действовать только правило папки.

Если у файла со своим `notify` показывается подсказка папки или типа, эта гарантия нарушена.

## Неверное значение

Всё, кроме трёх значений, отклоняется с `invalid_value`, и карта остаётся прежней. Операция должна существовать: `describe` отвергает незнакомое имя и перечисляет известные.

<!-- run: fails -->
```sh
flowkit describe robotics.reading dds --on-change '{operation: refresh}'
```

<!-- output -->
```
error:
  code: invalid_value
  message: reading-list has no operation 'refresh'.
  details:
    field: on_change
    known:
    - next
```

<!-- run: fails -->
```sh
flowkit describe robotics.reading dds --on-change '{hint: "Сверь", urgent: soon}'
```

<!-- output -->
```
error:
  code: invalid_value
  message: Expected true or false in on_change urgent.
...
```

`instance.yaml` и `extension.yaml` с незнакомой операцией не загружаются (`invalid_instance`, `invalid_manifest`). Незнакомую операцию, вписанную в `map.yaml` руками, покажет [`problems`](problems.md). При срабатывании правила эффект содержит проблему `unknown_operation`. Где FlowKit заранее сверяет [входы известной операции](rule-operations.md), зависит от места правила.
