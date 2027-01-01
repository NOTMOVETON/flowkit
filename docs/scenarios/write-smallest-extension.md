# Как написать самое маленькое расширение?

Создайте заготовку командой `flowkit new-extension`, опишите в ней один навык и напишите инструкцию. Проверьте папку командой `flowkit validate` и подключите её к проекту. FlowKit читает её там, где она лежит, поэтому каждая правка действует со следующей команды.

Пример: вы хотите, чтобы агенты всегда готовили решения одинаково: называли варианты, сравнивали их и советовали один. Расширение называется `decisions`.

## Проект для пробы

Пишите расширение внутри проекта, чтобы сразу пробовать каждый шаг:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
```

`flowkit init` просит подтверждения в терминале ([как начать проект](start-project.md)). В готовом проекте сначала можно проверить, свободен ли путь:

<!-- run -->
```sh
flowkit new-extension decisions --description "Prepare decisions and record them with their reasons" --check
```

<!-- output -->
```
extension: decisions@0.1.0
folder: extensions/decisions
valid: true
changed: false
```

Уберите `--check`, чтобы создать папку:

<!-- run -->
```sh
flowkit new-extension decisions --description "Prepare decisions and record them with their reasons"
```

<!-- output -->
```
extension: decisions@0.1.0
folder: extensions/decisions
valid: true
changed: true
next:
  validate: flowkit validate ./extensions/decisions
  install: flowkit install ./extensions/decisions
```

В `extensions/decisions` появились манифест `extension.yaml` и инструкция `instructions/main.md`. Если папка уже существует, команда откажет с `already_exists`. Укажите другой путь через `--folder` или продолжайте работать с той папкой, которая уже есть. Все условия перечислены в [контракте команд автора](../contracts/extension-authoring.md).

## Манифест

В манифесте уже стоят имя, описание и первая версия. Переименуйте навык `main` в `decide`, опишите его результат и назовите новый путь к инструкции:

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 0.1.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
```

Это все обязательные поля. Их правила и остальные поля перечислены в [описании `extension.yaml`](../contracts/extension-yaml.md).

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

Переименуйте файл заготовки:

<!-- run -->
```sh
mv extensions/decisions/instructions/main.md extensions/decisions/instructions/decide.md
```

Замените его текст:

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
extension: decisions@0.1.0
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
extension: decisions@0.1.0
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

Extension: decisions@0.1.0, working folder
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
