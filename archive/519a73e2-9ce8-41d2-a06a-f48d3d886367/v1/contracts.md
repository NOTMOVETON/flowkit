---
id: 519a73e2-9ce8-41d2-a06a-f48d3d886367
type: core.note@0.3.9
version: 1
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: f9841e0f-836d-4c14-b75c-d31ad82b986a
    version: 6
---
# Как агент проверяет входы и результат навыка?

В [рабочем примере](configuration.md) агент поручает исследование координатору. Оба должны заранее знать, что передать и как отличить готовый результат от запроса на уточнение. Это предложение для новой версии FlowKit. Проверить структуры данных уже можно независимо от движка.

## Что определяет автор

В [описании навыка](../../../../examples/redesign/packages.yaml) у входа и выхода есть схема для проверки значений и сборка для пояснений агенту. Для маленького контракта схему можно записать прямо в YAML. Для большого — вынести в файл. В примере используем JSON Schema в YAML.

```yaml
assemblies:
  scope_format: {file: research/scope-format.md}
  scope_meaning: {file: research/scope-meaning.md}
  worker_options: {file: research/workers.md}
  check_input: {file: research/check-input.md}
  investigate: {file: research/method.md}
  answer: {file: research/answer.md}
  sources: {file: research/sources.md}
  limits: {file: research/limits.md}

skills:
  investigate:
    description: Investigate an open question against available evidence.
    inputs:
      schema: contracts/research-input.yaml
      assembly: [scope_format, scope_meaning, worker_options]
    instructions:
      assembly: [check_input, investigate]
    outputs:
      schema: contracts/research-output.yaml
      assembly: [answer, sources, limits]
```

Схема определяет имена полей, типы, обязательность, допустимые варианты и численные ограничения. `additionalProperties: false` закрывает каждый объект от неизвестных полей, включая вложенные. Если модель записана строкой, схема проверяет форму значения. Поддержку конкретной модели и возможность запуска проверяет среда агента.

`assembly` везде читает перечисленные части по порядку. Участник получает описания полей из схемы и пояснения для своей задачи. Число обязательных источников достаточно задать в схеме один раз.

| Что собираем | Что объясняют файлы |
|---|---|
| Вход | [Способы передачи](../../../../examples/redesign/research/scope-format.md), [смысл ограничений](../../../../examples/redesign/research/scope-meaning.md) и [настройки помощников](../../../../examples/redesign/research/workers.md). |
| Работа | [Как вернуть неподходящие данные](../../../../examples/redesign/research/check-input.md) и [как провести исследование](../../../../examples/redesign/research/method.md). |
| Выход | [Как сформулировать вывод](../../../../examples/redesign/research/answer.md), [что считать источником](../../../../examples/redesign/research/sources.md) и [как объяснить ограничения](../../../../examples/redesign/research/limits.md). |

## Какие значения передать

По [схеме входа](../../../../examples/redesign/contracts/research-input.yaml) обязательны `question` и `scope`. Параметр `workers` можно опустить. Если его передали, требуются `model` и `effort`, а `instructions` можно добавить по необходимости. Пояснения в `assembly` описывают работу с этими данными. Файлы в значениях входа содержат сами материалы поручения.

| Вариант `scope` | Что получает координатор |
|---|---|
| `scope: Только материалы D7` | Строку. Даже строка, похожая на имя файла, остаётся текстом. |
| `scope: {path: inputs/d7.md}` | Ссылку относительно корня отправителя. Нужно проверить доступ получателя. Файл может измениться. |
| `scope: {file: inputs/d7.md}` | Копию [документа](../../../../examples/redesign/inputs/d7.md) на момент передачи. Получателю доступно вложение, даже если исходник изменился. |

Большое вложение можно читать частями. В самом поручении достаточно указать файл. Одновременно передать `path` и `file` для одного значения нельзя. Вопрос о хранении и сроке жизни копий остаётся открытым.

## Как зарегистрировать поручение

1. Вызывающий агент выбирает `use: research` и заполняет вопрос и область проверки. FlowKit соединяет их с [настройками проекта](../../../../examples/redesign/wiki.yaml). При конфликте с закреплёнными параметрами показывает конкретное поле до запуска.
2. Среда запускает координатора. Получив идентификатор, вызывающий агент сообщает FlowKit, кому и с какими значениями поручена работа. Пример полной записи приведён ниже. Идентификаторы условны.
3. FlowKit проверяет [запись запуска](../../../../examples/redesign/contracts/call.yaml) и отдельно `inputs` по схеме выбранного навыка. Сопоставляет фактического исполнителя с согласованным. При несоответствии сообщает об этом вызывающему агенту.
4. Координатор проверяет смысл задания и доступность файлов. Его помощники при наличии получают свои вопросы и настройки `workers`. Их ответы возвращаются координатору. Итоговый ответ координатора проверяют по [схеме выхода](../../../../examples/redesign/contracts/research-output.yaml) и по смыслу.

```yaml
parent_session: root
session: research
use: research
executor:
  kind: subagent
  model: gpt-6.2-sol
  effort: medium
  instructions: Reconcile conflicting observations before reporting.
inputs:
  question: Is the sender timestamp always present?
  scope: {file: inputs/d7.md}
  workers:
    model: gpt-6.2-sol
    effort: low
    instructions: Cite the exact record behind each observation.
```

Вход `workers` принадлежит Research. Вызывающий может задать его заранее в проекте или заполнить при конкретном обращении, если значение свободно. Координатор получает собственные указания для этого запуска один раз. Они автоматически не переходят к его помощникам.

## Что делать с ошибкой

Для примера взяли порог в десять различных источников. Его задаёт автор конкретного навыка. [Проверочные случаи](../../../../examples/redesign/contracts/cases.yaml) разделяют автоматические проверки и оценку агентом.

| Что пришло | Кто обнаружит проблему |
|---|---|
| `workers.efort` или `inputs.executor` | FlowKit укажет на неизвестное поле. |
| Вопрос про D8, вложение про D7 | Координатор увидит расхождение при чтении входа. |
| Обычный абзац вместо `finding`, `sources` и `limits` | FlowKit ожидает объект с полями. |
| Девять источников или повтор одной ссылки | Условия `minItems: 10` и `uniqueItems: true` проверит FlowKit. |
| Работа и её резюме даны как два разных источника | Получатель проверит сами материалы и запросит исправление. |

Координатор может вернуть [запрос на исправление](../../../../examples/redesign/contracts/problem.yaml) по тому же поручению.

```yaml
field: inputs.scope
expected: Материалы для D8.
actual: Во вложении описана только D7.
request: Передайте материалы D8 или подтвердите, что вопрос касается D7.
```

Запрос на исправление оставляет работу открытой. При нехватке подтверждений исследователь сообщает, сколько удалось проверить и чего не хватает. Получатель может расширить разрешённый набор источников в пределах своих полномочий или уточнить задачу у пользователя. Объявлять проверку завершённой на прежних условиях пока нельзя.

[Сквозной пример](configuration.md) · [Решения](decisions.md) · [Карта обсуждения](README.md)
