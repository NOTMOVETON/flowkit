# Как посмотреть и проверить местные правила экземпляра?

`flowkit rules <address>` показывает, что действует в экземпляре и откуда взялось каждое значение. `flowkit rules <address> --check` проверяет местные правила и правила пользователя. Сами правила и их границы описаны в [заметке о местных правилах](local-rules.md).

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect core robotics >/dev/null
flowkit connect reading-list robotics/reading >/dev/null
cat > robotics/reading/instance.yaml <<'Y'
format: 1
extension: reading-list
rules: Пиши конспекты по-русски.
settings: {length: short}
skills:
  read:
    add: Указывай страницу для каждой цифры.
    replace:
      summary_form: {text: "Три предложения: ответ, основание, чего не хватает."}
  frame: false
Y
-->
## Посмотреть

<!-- run -->
```sh
flowkit rules robotics.reading
```

<!-- output -->
```
instance: robotics.reading
file: /home/you/wiki/robotics/reading/instance.yaml
extension: reading-list@1.0.0
...
settings:
  length:
    value: short
    from: instance.yaml
    defaults:
      read: normal
...
skills:
  frame:
    enabled: false
    from: instance.yaml
...
rules:
  text: Пиши конспекты по-русски.
  from: instance.yaml
```

Поле `from` называет `instance.yaml`, путь к файлу правил пользователя, `extension` или `default`. Пользовательский файл описан в `extension_rules`. Если у навыка есть добавка пользователя, она показана как `skills.<name>.user_add`, рядом с местной `skills.<name>.add`.

## Изменить

Агент правит `instance.yaml` как обычный файл, сначала спросив владельца. Для правил всех экземпляров одного расширения есть `flowkit extension-rules`. Настройки можно менять командой `flowkit settings <address> <name> <value>` проверяет значение до записи. Изменение действует со следующей команды. Сессия, уже открывшая навык, получит новый текст, когда откроет его снова.

## Проверить

`--check` проверяет файл экземпляра в том числе у сломанного экземпляра. Проверка охватывает и применимые правила пользователя, а путь к ним возвращается в `extension_rules_file`, когда FlowKit прочитал id расширения. Команда ничего не меняет и завершается с кодом 0, даже если нашла ошибки. Результат проверки стоит в `valid`.

<!-- file: robotics/reading/instance.yaml -->
```yaml
format: 1
extension: reading-list
settings: {length: huge}
skills:
  read:
    replace:
      summary_shape: {text: "Три предложения."}
```

<!-- run -->
```sh
flowkit rules robotics.reading --check
```

<!-- output -->
```
instance: robotics.reading
file: /home/you/wiki/robotics/reading/instance.yaml
valid: false
problems:
- code: schema_validation
  message: 'setting length: ''huge'' is not one of [''short'', ''normal'', ''long'']'
  details:
    label: setting length
    pointer: ''
    constraint: enum
- code: invalid_replacement
  message: Skill read does not use an assembly 'summary_shape'.
  details:
    field: skills read replace
    assembly: summary_shape
    used:
    - core.framing
    - core.write_note
    - read
    - summary_form
```

`problems` перечисляет сразу все ошибки, какие можно найти, каждую со своим полем. Некоторые видны только после исправления других, например неверная подстановка в заменённом тексте, поэтому после правки проверьте ещё раз.

| Код | Ошибка |
|---|---|
| `invalid_fields` | несуществующее поле, например `inputs` у навыка |
| `invalid_instance` | неверное значение, занятое имя типа, неизвестный навык, часть состояния, секрет или операция, либо неподходящие входы операции в правиле на изменение |
| `invalid_replacement` | навык не использует эту часть; в деталях перечислены используемые |
| `unknown_assembly` | список в замене называет несуществующую часть |
| `invalid_use` | псевдоним маршрута занят или его цель не имеет формы адреса навыка |
| `unknown_skill`, `unknown_instance`, `not_visible`, `route_cycle` | маршрут ведёт в никуда, к скрытому или по кругу |
| `unknown_setting`, `schema_validation` | у расширения нет такой настройки или значение не разрешено |
| `invalid_template` | подстановка, которую контракт навыка не знает |
| `missing_file`, `path_not_approved`, `invalid_path` | файл с правилами нельзя использовать |

У работающего экземпляра тоже бывает `valid: false`. Ошибка цели местного маршрута мешает пройти по нему, неверная подстановка в `add` или замене мешает открыть навык, а несовместимые входы известной операции мешают вызову из правила на изменение. В последнем случае в деталях `invalid_instance` есть `field: types <имя> on_change`, `operation` и список имён полей `fields`. Выберите операцию с [подходящими входами](rule-operations.md) или замените правило подсказкой. [Почему здесь возможен работающий экземпляр?](../decisions/instance-checks-optional-rules.md)

Ошибки при загрузке, в том числе неизвестная операция, [отключают экземпляр](broken-instance-reasons.md). Ошибка в файле правил пользователя мешает открыть текст расширения и получает свой путь в `details.source`. Она тоже даёт `valid: false`. Правила из карты проверяет [`problems`](problems.md).

## Предупреждения

`warnings` перечисляет то, что ничего не останавливает, прежде всего факт о проекте, которым нельзя воспользоваться:

<!-- file: robotics/reading/instance.yaml -->
```yaml
format: 1
extension: reading-list
project: {code: firmware}
```

<!-- run -->
```sh
flowkit rules robotics.reading --check
```

<!-- output -->
```
instance: robotics.reading
file: /home/you/wiki/robotics/reading/instance.yaml
valid: true
problems: []
...
warnings:
- code: missing_file
  message: project code names firmware, which does not exist
  details:
    path: /home/you/wiki/robotics/reading/firmware
    field: project code
```
