# Что происходит, если файл состояния повреждён?

Повреждённая часть не читается и не меняется: отказ `invalid_state` с `path` и `reason`. Файл FlowKit не трогает и ждёт, пока его починят. Остальные части и навыки экземпляра работают, но некоторые команды, которым надо знать, какие заметки названы в работах, отказывают **во всём проекте**.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/contracts
echo "Измерь ток и запиши его." > lab/measure.md
cat > lab/extension.yaml <<'Y'
format: 2
id: lab
version: 1.0.0
description: Испытательный стенд
skills:
  measure: {description: Измерить ток привода, instructions: measure.md}
state:
  stand: {kind: document, schema: contracts/stand.yaml}
Y
echo 'properties: {owner: Кто отвечает, limits: {type: object}}' > lab/contracts/stand.yaml
flowkit connect ./lab robotics/lab
flowkit set robotics.lab stand owner="Аня" limits.current=2.5 limits.voltage=24
-->

## Что считается повреждением

Файл не читается как YAML, на верхнем уровне или в записи стоит не объект, или в `works.yaml` есть [работа неверной формы](works-yaml.md#что-проверяется-при-чтении).

<!-- run: fails -->
```sh
cp robotics/lab/state/stand.yaml ~/stand.yaml
printf -- '- Аня\n- 24\n' > robotics/lab/state/stand.yaml
flowkit set robotics.lab stand owner="Борис"
```

<!-- output -->
```
error:
  code: invalid_state
  message: '/home/you/wiki/robotics/lab/state/stand.yaml: Expected a mapping.'
  details:
    path: /home/you/wiki/robotics/lab/state/stand.yaml
    reason:
      code: invalid_value
      message: Expected a mapping.
      details: {}
```

Почините файл, и всё продолжится:

<!-- run -->
```sh
cat robotics/lab/state/stand.yaml
cp ~/stand.yaml robotics/lab/state/stand.yaml
flowkit set robotics.lab stand owner="Борис"
```

<!-- output -->
```
- Аня
- 24
instance: robotics.lab
target: stand
status: changed
fields:
  owner: Борис
```

## Что ещё страдает

Обзор экземпляра открывается и на месте работ пишет "Not available". `flowkit status` о повреждении не сообщает. Заметки можно читать, связывать и регистрировать.

Но пока повреждён **любой** такой файл в проекте, FlowKit не знает, какие заметки названы в работах. Поэтому во всех экземплярах:

| Команда | Что будет |
|---|---|
| `forget` и `describe` с новым `--id` | Отказ `invalid_state` ([регистрация заметки](registration.md)) |
| `relink` | Отказ `invalid_state` ([смена адресов](changed-addresses.md)) |
| `disconnect --merge-into-parent` | Отказ `invalid_state` ([переезд заметок](notes-changing-instance.md)) |
| `connect` папки с заметками окружающего экземпляра | Папка подключается, но заметки не передаются; в ответе `transfer_problem` |
| `problems` | Не показывает `dead_materials` ни для одного экземпляра и само повреждение не называет ([problems](problems.md)) |

## Архив и незавершённое слияние

Повреждённый файл **закрытых** работ оставляет живые читаемыми — в `state` и в обзоре, — но изменить ни одну нельзя: каждое изменение заглядывает в архив. Пустой `archive/works.yaml` тоже повреждение; удалите его.

Другое дело — метки незавершённого слияния git в карте или файле состояния: из-за них недоступен весь экземпляр, см. [слияние веток](merging.md).
