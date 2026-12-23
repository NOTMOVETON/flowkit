---
id: 519a73e2-9ce8-41d2-a06a-f48d3d886367
type: core.note@0.3.9
version: 4
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: f9841e0f-836d-4c14-b75c-d31ad82b986a
    version: 7
---
# Как агент проверяет входы и результат навыка?

В [рабочем примере](configuration.md) агент поручает исследование координатору. Оба должны заранее знать, что передать и как отличить готовый результат от запроса на уточнение. Это предложение для новой версии FlowKit. Проверить структуры данных уже можно независимо от движка.

## Что определяет автор

В [описании навыка](../../../../examples/redesign/packages.yaml) у входа и выхода есть схема для проверки значений и сборка для пояснений агенту. Для маленького контракта схему можно записать прямо в YAML. Для большого — вынести в файл. В примере используем JSON Schema в YAML.

```yaml
assemblies:
  scope_format: {file: research/scope-format.md}
  scope_meaning: {file: research/scope-meaning.md}
  collect: {file: research/collect.md}
  workers: {file: research/workers.md}
  check_request: {file: research/check-request.md}
  check_records: {file: research/check-records.md}
  check_result: {file: research/check-result.md}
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
      assemble: [scope_format, scope_meaning]
    instructions:
      assemble: [collect, check_input, investigate, workers]
    use: [check]
    outputs:
      schema: contracts/research-output.yaml
      assemble: [answer, sources, limits]
  check:
    description: Check one subquestion against the assigned records.
    inputs:
      schema: contracts/check-input.yaml
    instructions:
      assemble: [check_records]
    outputs:
      schema: contracts/check-output.yaml
```

Схема задаёт имена полей, типы, обязательность и ограничения. `additionalProperties: false` исключает неизвестные поля в каждом объекте, включая вложенные. FlowKit показывает эту же схему в блоке `yaml`. При ссылке на файл вставляет всё его содержимое, сохраняя порядок полей, форматирование и комментарии. Затем идут тексты `assemble` целиком в указанном порядке.

У `check` в `inputs` и `outputs` указаны только схемы. Объявленные в пакете пояснения `check_request` и `check_result` остаются доступными для отдельного подключения через `assemble`. Само объявление файла в `assemblies` не добавляет его в контекст.

[В примере](context.md) координатор видит обе схемы `check`, а получатель поручения дополнительно видит `check_records` и конкретные значения задания. Порог для итогового исследования задан один раз в `research-output.yaml`. [Пояснение к источникам](../../../../examples/redesign/research/sources.md) описывает, как учитывать две ссылки на один материал.

| Что собираем | Что объясняют файлы |
|---|---|
| Вход | [Способы передачи](../../../../examples/redesign/research/scope-format.md) и [смысл ограничений](../../../../examples/redesign/research/scope-meaning.md). |
| Работа | [Сбор недостающего](../../../../examples/redesign/research/collect.md), [проверка входа](../../../../examples/redesign/research/check-input.md), [этапы исследования](../../../../examples/redesign/research/method.md) и [привлечение помощников](../../../../examples/redesign/research/workers.md). |
| Выход | [Как сформулировать вывод](../../../../examples/redesign/research/answer.md), [что считать источником](../../../../examples/redesign/research/sources.md) и [как объяснить ограничения](../../../../examples/redesign/research/limits.md). |

## Какие значения передать

По [схеме входа](../../../../examples/redesign/contracts/research-input.yaml) для проведения исследования обязательны `question` и `scope`. При открытии навыка координатор помогает их собрать. Текущая сессия использует модель, которую выбрал пользователь. В обычном обращении достаточно указать вопрос и область проверки.

Для совместимости с разовыми пожеланиями в примере оставлен необязательный `workers` с `model` и `effort` только для помощников. Оба поля нужны, если передан `workers`. Постоянные правила работы остаются в Markdown. Конкретный подвопрос создаёт координатор во время исследования.

| Вариант `scope` | Что получает координатор |
|---|---|
| `scope: Только материалы D7` | Строку. Даже строка, похожая на имя файла, остаётся текстом. |
| `scope: {path: inputs/d7.md}` | Ссылку относительно корня отправителя. Нужно проверить доступ получателя. Файл может измениться. |
| `scope: {file: inputs/d7.md}` | Копию [документа](../../../../examples/redesign/inputs/d7.md) на момент передачи. Получателю доступно вложение, даже если исходник изменился. |

Большое вложение можно читать частями. В самом поручении достаточно указать файл. Одновременно передать `path` и `file` для одного значения нельзя. Вопрос о хранении и сроке жизни копий остаётся открытым.

## Как зарегистрировать поручение

При открытии навыка FlowKit показывает порядок работы и контракты. На этом этапе координатор уже может помогать со сбором данных. Для самостоятельного исследования получателем уточнения будет пользователь, для делегированного — родительский агент.

После сбора обязательных значений агент сообщает FlowKit [связь сессий и заполненные входы](../../../../examples/redesign/contracts/call.yaml). Среда агента отвечает за запуск и выбор модели по настройкам пользователя. В [примере регистрации](../../../../examples/redesign/research.yaml) уже запущенному координатору передано готовое поручение.

```yaml
parent_session: root
session: research
use: research
inputs:
  question: Is the sender timestamp always present?
  scope: {file: inputs/d7.md}
```

При прямом входе агент использует текущую сессию и полный адрес `home.research.investigate`, опуская `parent_session`. Оба пути ведут к одной проверке входа и [одному контракту результата](../../../../examples/redesign/contracts/research-output.yaml).

Если координатор выбирает помощника, он формирует для него [подвопрос и список записей](../../../../examples/redesign/contracts/check-input.yaml). В [ответе помощника](../../../../examples/redesign/contracts/check-output.yaml) достаточно наблюдения, ссылок на проверенные записи и ограничений. Собрать общее доказательство по всем источникам должен координатор.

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
