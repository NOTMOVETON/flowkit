# Как проверить операции и всё, что не видно из текстов?

Запустите. Человек один раз разрешает папку, после чего каждую операцию вызывают с верным и неверным вводом. Состояние, заметки, программы, правила на изменение и маршруты в чужие расширения тоже проверяются только действием: `validate` кода не запускает.

## С чего начинаем

Это продолжение [проверки расширения](test-extension.md): папка `extensions/decisions` подключена пробным экземпляром `trial`. В обработчике операции `count` синтаксическая ошибка, а `validate` проходит.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
printf 'properties: {}\n' > extensions/decisions/contracts/nothing.yaml
printf 'required: [count]\nproperties: {count: {type: integer, description: Open questions}}\n' > extensions/decisions/contracts/count.yaml
printf 'import json, sys\njson.dump({"result": {"count": 0}}, sys.stdout\n' > extensions/decisions/operations/count.py
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
    operations: [count]

operations:
  count:
    description: Count the open questions
    inputs: contracts/nothing.yaml
    outputs: contracts/count.yaml
    handler: operations/count.py
Y
flowkit connect ./extensions/decisions trial --description "Проба"
-->

## Операции

Человек разрешает папку, и операцию можно вызывать:

<!-- run -->
```sh
flowkit approve --path extensions/decisions
```

<!-- run: fails -->
```sh
flowkit call trial count '{}' --request-id try
```

<!-- output -->
```
error:
  code: handler_failed
  message: The operation ended with the exit code 1.
...
```

`validate` прошёл: файл обработчика есть, а в нём синтаксическая ошибка. Найти её может только вызов. Исправьте и вызовите снова. Неудачный запрос не записывается, поэтому тот же `--request-id` годится ещё раз:

<!-- run -->
```sh
printf 'import json, sys\njson.dump({"result": {"count": 0}}, sys.stdout)\n' > extensions/decisions/operations/count.py
flowkit call trial count '{}' --request-id try
```

<!-- output -->
```
count: 0
```

Потом попробуйте неверный ввод, один и тот же `--request-id` дважды и отказы, которых вы ждёте. Если расширение объявляет секреты, вызовите операцию без секрета и с выдуманным; все потребности перечисляет `flowkit secrets trial`.

## Что ещё попробовать

- Состояние: создайте, измените и удалите запись через `flowkit set`, попробуйте значение, которое должно быть отклонено.
- Заметки: напишите по заметке каждого типа по шаблону, зарегистрируйте и свяжите каждой связью.
- Программы: запустите каждую через `flowkit run`, остановите Ctrl-C и посмотрите, что тем временем показывает [`flowkit programs`](write-program.md).
- Правила на изменение срабатывают только на настоящее изменение. [Измените заметку](run-operation-on-change.md) и проверьте, что правило сработало.
- Маршруты в чужие расширения: откройте каждый по разу, потому что `validate` их не проверяет.
- Вероятный неверный ход: постановка без необязательных полей и просьба, которая на деле для соседнего навыка.

## Что увидит владелец, если правка сломает манифест

Негодное расширение отключает свои экземпляры, а не весь проект:

<!-- run -->
```sh
sed -i 's/instructions:/instuctions:/' extensions/decisions/extension.yaml
flowkit status
sed -i 's/instuctions:/instructions:/' extensions/decisions/extension.yaml
```

<!-- output -->
```
...
broken:
- address: trial
  path: trial
  extension: decisions
  reason:
    code: invalid_fields
    message: 'Invalid fields in skill decide: unknown instuctions; missing instructions.'
...
```

Коды `validate` и их смысл перечислены в [списке отказов для `extension.yaml`](../contracts/extension-validation.md).
