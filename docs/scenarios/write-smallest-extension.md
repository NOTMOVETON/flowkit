# Как написать самое маленькое расширение?

Расширение — это папка с `extension.yaml` и файлами, которые называет этот манифест. Самому маленькому хватает манифеста с пятью полями и одного навыка с описанием и текстом инструкции. Папку проверяют командой `flowkit validate` и подключают к проекту как есть: FlowKit читает её там, где она лежит, поэтому каждая правка действует сразу. Расширение хранит метод, но не данные пользователя; то, что метод производит, живёт в экземплярах ([расширение и экземпляр](../concepts/extension-and-instance.md)).

Пример: вы хотите, чтобы агенты всегда готовили решения одинаково: называли варианты, сравнивали их и советовали один. Расширение называется `decisions`.

## Проект для пробы

Пишите расширение внутри проекта, чтобы сразу пробовать каждый шаг:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions
```

`flowkit init` просит подтверждения: это команда для человека ([как начать проект](start-project.md)). `extensions/decisions` — обычная папка проекта. Место для неё любое, но не внутри папок экземпляров: там файлы считаются заметками.

## Манифест

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
```

Всё это обязательно, а больше ничего.

| Поле | Правило |
|---|---|
| `format` | Число `2` |
| `id` | Начинается со строчной латинской буквы, дальше строчные буквы, цифры, `_` и `-`. `core` занято |
| `version` | Ровно `X.Y.Z` |
| `description` | Непустой текст |
| `skills` | Хотя бы один. Имя каждого по тому же правилу, что и `id` |
| `skills.<name>.description` | Непустой текст |
| `skills.<name>.instructions` | Файл этой папки с окончанием `.md`, сам текст в виде `{text: ...}` или имена текстов, объявленных в манифесте ([заменяемые тексты](let-instances-replace-text.md)) |

Незнакомые поля FlowKit отвергает, поэтому опечатка не пройдёт молча. Остальные поля перечислены в [описании `extension.yaml`](../contracts/extension-yaml.md).

**По описанию выбирают навык.** Агент видит список навыков экземпляра и выбирает только по `description`, ещё не читая инструкций. Назовите результат, который даёт навык («Compare the options for one question and recommend one»), а не пишите, что он «помогает с решениями». В списках описание занимает одну строку и обрезается после 200 знаков.

`flowkit validate` читает папку, не запускает код и останавливается на первой ошибке. Запустите проверку сейчас, пока файла инструкции нет:

<!-- run: fails -->
```sh
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: missing_file
  message: 'Missing file or directory: instructions/decide.md'
  details:
    path: instructions/decide.md
```

## Инструкция

<!-- file: extensions/decisions/instructions/decide.md -->
```markdown
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
```

Этот текст обращён к агенту, который делает работу. Шапка ему не нужна: имя и описание навыка стоят в манифесте.

## Проверить и подключить

<!-- run -->
```sh
flowkit validate extensions/decisions
```

<!-- output -->
```
valid: true
extension: decisions@1.0.0
description: Prepare decisions and record them with their reasons
skills:
- decide
operations: []
programs: []
secrets: []
types: []
relations: []
state: []
```

В ответе перечислено всё, что FlowKit нашёл, поэтому сразу видно, если группа, которую вы хотели заполнить, пуста. Теперь подключите саму папку, а не установленную версию. Первый аргумент — путь к ней от проекта. С `./` это всегда путь: одно слово вроде `decisions` приняли бы за `id` установленного расширения. Второй аргумент — папка нового экземпляра.

<!-- run -->
```sh
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
```

<!-- output -->
```
address: choices
path: choices
extension: decisions@1.0.0
reconnected: false
working: true
initialize: ext:core.initialize
initialize_from: choices
```

`working: true` означает [рабочий режим](../concepts/working-mode.md): FlowKit читает папку напрямую. `initialize` называет навык, который знакомится с новым экземпляром; пробному он не нужен. В `flowkit.yaml` проекта теперь названы папка и экземпляр:

<!-- run -->
```sh
cat flowkit.yaml
```

<!-- output -->
```
format: 2
description: Личная вики
extensions:
  decisions:
    path: extensions/decisions
instances:
  - choices
```

## Что получит агент

`flowkit brief` показывает то, что видит заказчик до вызова, а `flowkit open` — то, что получает агент, который выполняет работу:

<!-- run -->
```sh
flowkit brief choices.decide
```

<!-- output -->
```
# choices.decide

Compare the options for one question and recommend one

## Inputs

```yaml
# The common brief: used by every skill that does not declare its own inputs.
required: [task]
properties:
  task: What must be done or found out
...
## Outputs

```yaml
# The common result: used by every skill that does not declare its own outputs.
required: [result]
properties:
  result: What was done or found out
```

Своих контрактов навык не объявил, поэтому берёт постановку Core (`task`, `context`, `scope`, `criteria`) и возвращает `result`. Для первой версии этого хватает. Когда заказчику нужно знать больше, [опишите вход и результат навыка](define-brief-and-result.md).

<!-- run -->
```sh
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}'
```

<!-- output -->
```
# Working with FlowKit
...
# choices

Extension: decisions@1.0.0, working folder
Folder: `/home/you/wiki/choices`

Решения по роботу

## Skills

- `choices.decide` — Compare the options for one question and recommend one

# choices.decide
...
## Brief

From the caller:

```yaml
task: Какой DDS взять?
```

Прочтите ответ глазами этого агента и один раз выполните работу на настоящем вопросе. Где пришлось гадать, там инструкции чего-то не хватает. Цель достигнута: агент, открывший `choices.decide`, получает ваш метод.

## Что дальше

Дальше расширение [правят прямо в подключённой папке](edit-connected-extension.md). Писать его можно и [вместе с агентом](write-extension-with-agent.md). Добавляйте только то, без чего метод не работает: [свою постановку и результат](define-brief-and-result.md), [тексты, которые может заменить владелец](let-instances-replace-text.md), [типы заметок](define-note-types.md), [состояние](remember-state.md), [операции](write-operation.md). Перед тем как отдать расширение другим, [проверьте его](test-extension.md). Расширение ровно такого размера лежит в репозитории FlowKit, в `examples/extensions/minimal`.
