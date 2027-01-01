# Что делать, если из-за ошибки в instance.yaml экземпляр выключился?

Посмотрите, что не так, командой `flowkit rules <instance> --check` и исправьте файл: экземпляр вернётся сам. Пока файл неверен, выключен весь экземпляр, чтобы ни один агент не работал по половине ваших правил. Заметки, карта и состояние не трогаются, остальные экземпляры работают.

Пример: в `instance.yaml` списка чтения `robotics.reading` заменён один текст навыка `read`, и в имени этой части сделана опечатка.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
cat > robotics/reading/instance.yaml <<'YAML'
format: 1
extension: reading-list
description: Что прочитать по робототехнике
rules: Пиши конспекты по-русски.
settings:
  length: short
skills:
  read:
    add: Указывай страницу для каждой цифры.
    replace:
      summary_form: {text: "Три предложения: ответ, основание, чего не хватает."}
  frame: false
YAML
-->

<!-- run -->
```sh
sed -i 's/summary_form:/sumary_form:/' robotics/reading/instance.yaml
flowkit rules robotics.reading --check
```

<!-- output -->
```
...
valid: false
problems:
- code: invalid_replacement
  message: Skill read does not use an assembly 'sumary_form'.
  details:
    field: skills read replace
    assembly: sumary_form
    used:
    - core.framing
    - core.write_note
    - read
    - summary_form
```

`used` перечисляет части, из которых собран навык. Открыть экземпляр в таком виде нельзя:

<!-- run: fails -->
```sh
flowkit open robotics.reading
```

<!-- output -->
```
error:
  code: broken_instance
  message: 'robotics.reading is disabled: Skill read does not use an assembly ''sumary_form''.'
...
```

`flowkit status` показывает этот экземпляр в `broken` с причиной. Исправьте файл:

<!-- run -->
```sh
sed -i 's/sumary_form:/summary_form:/' robotics/reading/instance.yaml
flowkit rules robotics.reading --check
```

<!-- output -->
```
...
valid: true
problems: []
```

Другие причины выключения — в [сломанных экземплярах](../contracts/broken-instances.md). Что вообще можно писать в файл — в [настройке одного экземпляра](adjust-instance.md).
