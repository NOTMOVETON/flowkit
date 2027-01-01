# Как проверить расширение перед тем, как отдать его другим?

Проверьте форму командой `flowkit validate`, подключите папку пробным экземпляром и прочтите, что из него получают заказчик и агент: `brief`, `open --full`, разовый вызов через `ext:`, исполнитель в другой сессии, экземпляр с местными правилами. [Запустите каждую операцию](test-operations.md) с верным и неверным вводом. Потом один раз выполните работу на настоящем случае в роли агента, который должен следовать вашим текстам. `validate` смотрит только на форму: тексты он не оценивает и код не запускает.

## С чего начинаем

Есть папка `extensions/decisions` с навыком `decide`: в постановке поля `question` и `depth`, есть две именованные части, `method` и `criteria`, и операция `count`. В обработчике операции ошибка, которую пока никто не видел.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
cat > extensions/decisions/contracts/question.yaml <<'Y'
required: [question]
properties:
  question: What has to be decided
  depth: {type: string, enum: [quick, normal, deep], description: How far to compare}
system:
  folder: instance.folder
  mode: call.mode
settings:
  depth: normal
Y
printf 'properties: {}\n' > extensions/decisions/contracts/nothing.yaml
printf 'required: [count]\nproperties: {count: {type: integer, description: Open questions}}\n' > extensions/decisions/contracts/count.yaml
printf 'import json, sys\njson.dump({"result": {"count": 0}}, sys.stdout\n' > extensions/decisions/operations/count.py
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

assemblies:
  method: {file: instructions/decide.md}
  criteria: {text: "Compare by effort, risk and how hard it is to go back."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    inputs: contracts/question.yaml
    instructions: [core.framing, method, criteria]
    operations: [count]

operations:
  count:
    description: Count the open questions
    inputs: contracts/nothing.yaml
    outputs: contracts/count.yaml
    handler: operations/count.py
Y
-->

## 1. Форма

<!-- run -->
```sh
flowkit validate extensions/decisions
```

<!-- output -->
```
valid: true
extension: decisions@1.0.0
...
```

`validate` проверяет поля, файлы, контракты, подстановки, имена текстов, маршруты в свои навыки и наличие файлов обработчиков. Он также проверяет, что `migrate` и операции правил на изменение принимают [входы, которые им передаёт FlowKit](../contracts/extension-types-and-state.md). Команда останавливается на первой ошибке и называет место. Всё, чего он не видит, — это следующие шаги.

## 2. Пробный экземпляр

Подключите папку экземпляром, который потом выбросите. Это [рабочая папка](try-extension-folder.md), поэтому правки действуют сразу. Лучше всего взять черновой проект; в проекте, где уже работают, сначала договоритесь с владельцем.

<!-- run -->
```sh
flowkit connect ./extensions/decisions trial --description "Проба"
flowkit brief trial.decide
```

<!-- output -->
```
...
# trial.decide

Compare the options for one question and recommend one

## Inputs
...
Filled by FlowKit, do not pass: `folder`, `mode`.
...
```

`brief` — это всё, что видит заказчик до вызова. Спросите себя: поймёт ли человек, который видит только это, что передать и что вернётся? Потом возьмите настоящий вопрос и откройте навык:

<!-- run -->
```sh
flowkit open trial.decide --inputs '{question: "Какой DDS взять?"}' --full
```

<!-- output -->
```
# Working with FlowKit
...
## Brief

From the caller:

```yaml
question: Какой DDS взять?
```

С `--full` видно всё, что получает агент; без него тексты, которые сессия уже видела, опущены. Читайте глазами этого агента: нет ли того, что знаете вы, а текст не говорит?

## 3. Без экземпляра и в другой сессии

Навык можно вызвать один раз через `ext:`, без экземпляра. Тогда нет состояния, настройки стоят по умолчанию и нет значений `instance.*`; `--from <instance>` добавляет значения `caller.*`. Навык должен и тогда иметь смысл или говорить, чего ему не хватает:

<!-- run -->
```sh
flowkit open ext:decisions.decide --inputs '{question: "Какой DDS взять?"}' --full
```

<!-- output -->
```
...
# ext:decisions.decide
...
mode: human
...
## operation.count · `call ext:decisions count`
...
```

`folder` пропал, потому что экземпляра нет. Исполнитель, получивший навык [поручением](../concepts/assignment.md), в ваш экземпляр не входил:

<!-- run -->
```sh
id=$(flowkit assignments.create trial.decide --inputs '{question: "Какой DDS взять?"}' --request-id t1 --delegate --json | sed -E 's/.*"id": *"([0-9a-f]+)".*/\1/')
flowkit open --assignment $id --session executor
```

<!-- output -->
```
# trial.decide

Compare the options for one question and recommend one
...
```

Ответ начинается сразу с вашего навыка, без руководства по FlowKit: у этого навыка нет `delegation.context` ([как его добавить](give-executor-context.md)). Всё ли там есть, на что навык рассчитывает?

## 4. Местные правила владельца

Впишите в пробный экземпляр то, что вписал бы владелец, и проверьте, что это подходит:

<!-- run -->
```sh
printf 'rules: Отвечай по-русски.\nsettings: {depth: quick}\nskills:\n  decide:\n    add: Назови цену ошибки.\n    replace:\n      criteria: {text: "Сравнивай по задержке."}\n' >> trial/instance.yaml
flowkit rules trial --check
flowkit open trial.decide --inputs '{question: "Какой DDS взять?"}' --full
```

<!-- output -->
```
instance: trial
file: /home/you/wiki/trial/instance.yaml
valid: true
problems: []
...
Settings of the instance:

```yaml
depth: quick
```

Если команда захочет изменить часть, а заменить её нельзя, [дайте ей имя](let-instances-replace-text.md).

## 5. То, что надо запустить

Операции, состояние, заметки, программы и маршруты из текстов не проверить. Что с ними делать, описано в [проверке операций и остального](test-operations.md).

## Убрать и отчитаться

Уберите пробный экземпляр. Если расширением больше никто не пользуется, из проекта уйдёт и оно:

<!-- run -->
```sh
flowkit disconnect trial
rm -r trial
```

<!-- output -->
```
address: trial
path: trial
connected: false
extension_removed: decisions
```

Скажите, что запускали, что увидели и что не пробовали. Цель достигнута, когда человек, не писавший расширение, справится с ним по одним `brief` и `open`, каждая операция отработала, а местные правила владельца подходят. Новой версии установленного расширения нужен ещё один шаг: если изменилось состояние, [проверьте переход на копии](test-migration.md).
