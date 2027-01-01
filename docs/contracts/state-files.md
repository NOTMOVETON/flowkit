# Где лежит состояние экземпляра и как выглядят его файлы?

Каждая часть состояния — отдельный YAML-файл в папке `state/` экземпляра, если [`places` в `instance.yaml`](instance-yaml.md) не называет другую. Файл появляется с первым содержимым части. Закрытые работы лежат в `works.yaml` папки архива. Все эти файлы идут в git.

Виды частей объясняет [заметка о частях состояния](state-parts.md), поля файла работ — [описание works.yaml](works-yaml.md).

## Пример со всеми тремя видами

Расширение `lab` хранит состояние испытательного стенда. Его папка лежит в проекте, поэтому оно работает [без установки](../concepts/working-mode.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/contracts
echo "Измерь ток и запиши его." > lab/measure.md
-->

<!-- file: lab/extension.yaml -->
```yaml
format: 2
id: lab
version: 1.0.0
description: Испытательный стенд
skills:
  measure: {description: Измерить ток привода, instructions: measure.md}
state:
  works:
    include: core.works
    fields: {risk: Что может сломаться}
  stand: {kind: document, schema: contracts/stand.yaml}
  tools: {kind: records, fields: contracts/tool.yaml, file: tools/list.yaml}
```

<!-- file: lab/contracts/stand.yaml -->
```yaml
properties:
  owner: Кто отвечает за стенд
  modes: {type: array, items: {type: string}}
  limits:
    type: object
    additionalProperties: false
    properties: {current: {type: number}, voltage: {type: number}}
```

<!-- file: lab/contracts/tool.yaml -->
```yaml
required: [title]
properties:
  title: Название
  place: Где лежит
  bought: Дата покупки
```

<!-- run -->
```sh
flowkit connect ./lab robotics/lab
flowkit set robotics.lab works.zero title="Настроить ноль" risk="Датчик уйдёт в упор"
flowkit set robotics.lab stand owner="Аня" limits.current=2.5 limits.voltage=24
flowkit set robotics.lab tools.паяльник title="Паяльник" bought=2026-05-01
flowkit state robotics.lab
```

<!-- output -->
```
...
state:
  works:
    zero:
      title: Настроить ноль
      status: open
      updated: '2026-12-31'
      risk: Датчик уйдёт в упор
  stand:
    owner: Аня
    limits:
      current: 2.5
      voltage: 24
  tools:
    паяльник:
      title: Паяльник
      bought: '2026-05-01'
```

Появляются три файла:

<!-- run -->
```sh
cd robotics/lab/state && find . -type f | sort && cat tools/list.yaml && cd ~/wiki
```

<!-- output -->
```
./stand.yaml
./tools/list.yaml
./works.yaml
паяльник:
  title: Паяльник
  bought: '2026-05-01'
```

## Как устроены файлы

- Отсутствующий или пустой файл — это пустая часть. Строже только архив работ: пустой `archive/works.yaml` считается повреждённым. FlowKit создаёт файл с первым изменением и не удаляет, когда часть снова пустеет.
- Записи части `records` стоят на верхнем уровне файла, без обёртывающего ключа; документ — это сам файл.
- Поля записи идут в порядке контракта, в каком бы порядке их ни меняли. Документ сохраняет порядок, в котором поля появились.
- Файл пишется целиком или не пишется вовсе, в одной канонической форме; пределы размера и глубины — в [правилах YAML-файлов](yaml-files.md).
- Файл можно править руками. FlowKit читает его заново при каждой команде и не держит копии, которая могла бы ему противоречить.

## Имена записей и работ

Имя может состоять из букв любого алфавита, цифр, `_` и `-` и начинается с буквы или цифры. Другие имена получают `invalid_name`, а в `suggestion` — похожее подходящее:

<!-- run: fails -->
```sh
flowkit set robotics.lab tools."старый паяльник" title="Паяльник"
```

<!-- output -->
```
error:
  code: invalid_name
  message: Use letters, digits, '_' and '-' for record name, not 'старый паяльник'; 'старый-паяльник' would do.
  details:
    field: record name
    suggestion: старый-паяльник
```
