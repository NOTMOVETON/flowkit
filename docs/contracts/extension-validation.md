# Что проверяет flowkit validate?

Что расширение составлено правильно: манифест, контракты, наличие всех названных файлов, ссылки на тексты, типы и контракты Core, то, что каждая подстановка `{{…}}` в текстах называет поле из контракта, и то, что операция `migrate` и операции правил на изменение принимают то, что передаёт им FlowKit. Код не запускается и ничего не устанавливается. Команду могут вызывать и агенты, в том числе вне проекта. Ту же проверку делают `install` и каждая загрузка расширения.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
E=extensions/research; mkdir -p $E/operations
printf 'format: 2\nid: research\nversion: 1.0.0\ndescription: Answer questions with evidence\nskills:\n  investigate:\n    description: Answer a question\n    instructions: {text: "Look."}\n    operations: [count]\noperations:\n  count:\n    description: Count the samples\n    inputs: core.brief\n    outputs: core.result\n    handler: operations/count.py\n' > $E/extension.yaml
echo 'print("{}")' > $E/operations/count.py
-->
<!-- run -->
```sh
flowkit validate ~/flowkit/examples/extensions/reading-list
```

<!-- output -->
```
valid: true
extension: reading-list@1.0.0
description: Keep a queue of things to read and turn each into a short summary
skills:
- frame
- read
- initialize
operations:
- next
programs:
- board
secrets: []
types:
- source
- summary
relations:
- summarises
state:
- works
- queue
```

## Первая ошибка останавливает проверку

Ошибка называет место. Вот опечатка в имени поля:

<!-- run: fails -->
```sh
mkdir ../draft
sed 's/instructions:/instuctions:/' ~/flowkit/examples/extensions/minimal/extension.yaml > ../draft/extension.yaml
flowkit validate ../draft
```

<!-- output -->
```
error:
  code: invalid_fields
  message: 'Invalid fields in skill name: unknown instuctions; missing instructions.'
  details:
    field: skill name
    unknown:
    - instuctions
    missing:
    - instructions
```

`install` отвечает на неверное расширение той же ошибкой ещё до вопроса человеку. Другой случай: навык называет операцию, которой нет.

<!-- run: fails -->
```sh
sed -i 's/operations: \[count\]/operations: [tally]/' extensions/research/extension.yaml
flowkit validate extensions/research
```
<!-- output -->
```
error:
  code: invalid_manifest
  message: skill investigate uses undeclared operation 'tally'.
  details:
    field: skill investigate
```

## Коды отказа

| Код | Когда |
|---|---|
| `invalid_manifest` | `format` не 2; нет навыка; названо необъявленное имя; операция из `migrate` или `on_change` не принимает то, что передаёт FlowKit; тип или связь уже есть в Core; нарушено правило о секретах или частях состояния; навык и операция с одним именем |
| `invalid_fields` | незнакомое поле или нет обязательного |
| `invalid_name`, `invalid_version`, `invalid_value` | имя, версия или значение неверной формы |
| `invalid_use`, `invalid_address` | маршрут ведёт к несуществующему навыку или называет поля, которых тот не берёт; у цели `ext:` неверная форма |
| `invalid_assembly`, `unknown_assembly`, `assembly_cycle`, `assembly_limit` | [секция](extension-texts.md) неверной формы или называет то, чего нет |
| `invalid_template` | `{{…}}` называет поле, которого нет в контракте |
| `invalid_contract`, `invalid_schema`, `schema_validation` | ошибка в [контракте](contract-files.md) |
| `invalid_handler` | обработчик не файл `.py` |
| `missing_file`, `invalid_path` | названного файла нет или он не может входить в расширение |
| `core_incompatible` | версия Core не подходит под `requires.core` |

## Неверное расширение в проекте

Экземпляры неверного расширения в проекте отключены с тем же кодом, остальные работают. Установленная версия была верной в момент установки. Папка в [рабочем режиме](../concepts/working-mode.md) читается каждый раз заново, поэтому там незаконченная правка отключает экземпляры, пока вы её не допишете.

## Чего проверка не говорит

Верный манифест не доказывает, что метод работает. Проверка не запускает обработчики и программы, не смотрит, отвечает ли `url`, и не судит, хороши ли инструкции. Дальше идёт сценарий [«Как проверить расширение перед тем, как им начнут пользоваться другие»](../scenarios/test-extension.md).
