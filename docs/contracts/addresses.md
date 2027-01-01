# Как называются экземпляры и навыки?

Адрес экземпляра — это имена через точку, например `robotics.arm`. Сначала идут имена подключённых папок вокруг него, снаружи внутрь, в конце его собственное имя. Навык добавляет своё имя: `robotics.arm.investigate`. Навык расширения без экземпляра называется `ext:<extension>.<skill>`. Все эти имена действуют внутри одного проекта: имени, которое вело бы в другой проект, нет. Как называют заметки, описано в [ссылках на заметки](note-references.md).

## Имя экземпляра

| Путь папки | Имя |
|---|---|
| любая папка | последняя часть пути |
| `.`, корень проекта | идентификатор расширения, например `core`. Пока `instance.yaml` не читается и `name` не задано, экземпляр виден под именем `.` |

Другое имя задают поле `name` в [`flowkit.yaml`](flowkit-yaml.md) или `connect --name`. Имя начинается с буквы любого алфавита или с цифры, дальше идут буквы, цифры, `_` и `-`. Регистр различается: `Arm` и `arm` — два разных имени. Поэтому папке `мои заметки` или `v1.2` нужно `name`. Отказ `invalid_name` предлагает подходящее.

## Адрес экземпляра

В счёт идут только *подключённые* папки. Папка между ними, которая не экземпляр, в адрес не попадает:

| Папка | Подключена | Адрес |
|---|---|---|
| `robotics` | да | `robotics` |
| `robotics/parts` | нет | |
| `robotics/parts/arm` | да, как `manipulator` | `robotics.manipulator` |
| `robotics/parts/arm/grip` | да | `robotics.manipulator.grip` |
| `deep/tools` (`deep` не подключена) | да | `tools` |
| `.` | да, расширение `core` | `core` |

У последней строки есть следствие. Экземпляр в корне проекта стоит рядом с остальными, а не вокруг них. В его папке лежит `robotics`, но адрес не `core.robotics`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
mkdir -p robotics/parts/arm/grip deep/tools
flowkit connect core robotics
flowkit connect core robotics/parts/arm --name manipulator
flowkit connect core robotics/parts/arm/grip
flowkit connect core deep/tools
flowkit connect core .
echo "# Обзор DDS" > "robotics/Обзор DDS.md"
echo "# Бюджет задержки" > "robotics/parts/arm/Бюджет задержки.md"
flowkit register robotics "Обзор DDS.md"
flowkit register robotics.manipulator "Бюджет задержки.md"
-->
<!-- run -->
```sh
flowkit status | grep -A 1 'address:'
```
<!-- output -->
```
- address: robotics
  path: robotics
--
- address: robotics.manipulator
  path: robotics/parts/arm
--
- address: robotics.manipulator.grip
  path: robotics/parts/arm/grip
--
- address: tools
  path: deep/tools
--
- address: core
  path: .
```

На схеме те же папки. У подключённых папок после стрелки стоит адрес, остальные помечены «не экземпляр».

```mermaid
flowchart TD
  root[". → core"]
  rob["robotics → robotics"]
  parts["robotics/parts: не экземпляр"]
  arm["arm → robotics.manipulator"]
  grip["grip → robotics.manipulator.grip"]
  deep["deep: не экземпляр"]
  tools["deep/tools → tools"]
  root --> rob
  rob --> parts
  parts --> arm
  arm --> grip
  root --> deep
  deep --> tools
```

Стрелки показывают вложенность папок, а не адресов: `robotics` лежит внутри папки `core`, но адрес от `core` не наследует.

Адрес в проекте уникален. Две папки с одинаковым адресом FlowKit не принимает. `connect` отказывает до того, как что-то записать. Если `flowkit.yaml` правили руками, отказывает любая команда:

<!-- run: fails -->
```sh
flowkit connect core shared/tools
```
<!-- output -->
```
error:
  code: invalid_project
  message: Two instances have the address tools. Give one a name.
  details:
    address: tools
```

Здесь помогает `flowkit connect core shared/tools --name shared-tools`.

Адрес следует из путей и имён. Он меняется, когда папку подключают под другим именем или путём и когда подключают или отключают папку вокруг неё. Если подключить `robotics/parts` из таблицы, `robotics.manipulator` станет `robotics.parts.manipulator`. Что происходит со ссылками на старый адрес, описано в [заметке о смене адреса](changed-addresses.md).

## Навыки

`<address>.<skill>` называет навык экземпляра, `ext:<extension>.<skill>` — навык расширения, которым пользуются без экземпляра. Такое расширение должно быть Core, быть объявлено в проекте или установлено: см. [расширение без подключения](../scenarios/use-method-once.md).

Маршрут навыка можно открыть по псевдониму: `robotics.manipulator.investigate.prepare`. Маршрут, объявленный расширением, ведёт в вызываемый навык с инструкциями этого маршрута. Маршрут, который [добавил экземпляр](instance-overrides.md), ведёт в навык как он есть. За псевдонимом могут идти следующие.

Адрес навыка выглядит так же, как адрес экземпляра, поэтому один текст может значить и то и другое. FlowKit берёт самую длинную часть, которая совпадает с адресом подключённого экземпляра, а остаток читает как навык и псевдонимы. Если у `robotics` есть навык `check` и вложенный экземпляр тоже называется `check`, то `robotics.check` — это экземпляр. Навык по этому адресу не достать, и внутреннюю папку надо подключить под другим именем.

Операции через точку не адресуются. [`call`](../reference/commands/work.md#call) принимает экземпляр и имя операции двумя значениями; вместо экземпляра может стоять `ext:<extension>`.

## Что отклоняется

| Написано | Код | Почему |
|---|---|---|
| `robotics/arm`, `a..b`, `robotics.` | `invalid_address` | В адресе имена и точки, без косых черт и пустых имён |
| `ext:research` вместо навыка, `ext:Research.x` | `invalid_address` | Нужна форма `ext:<extension>.<skill>` с именами, допустимыми для расширения |
| `nowhere` | `unknown_instance`, со списком `known` | Подключённого экземпляра с таким адресом нет |
| `robotics.nothing` | `unknown_skill`, со списком `known` | У экземпляра нет такого навыка |

Существующий адрес тоже может оказаться бесполезным. `broken_instance` значит, что экземпляр [отключён из-за ошибки](broken-instances.md), `skill_disabled` — что владелец выключил навык, `not_visible` — что экземпляру, в котором вы работаете, [нельзя им пользоваться](visibility.md).

<!-- run: fails -->
```sh
flowkit open robotics.arm
```
<!-- output -->
```
error:
  code: unknown_skill
  message: robotics has no skill 'arm'.
  details:
    address: robotics.arm
    known:
    - use-flowkit
    - frame
    - initialize
```

Папка называется `arm`, но экземпляр подключён как `manipulator`. Поэтому FlowKit видит экземпляр `robotics` и навык `arm`, которого у него нет. Все адреса перечисляет `flowkit status`.
