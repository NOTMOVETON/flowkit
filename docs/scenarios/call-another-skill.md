# Как из одного навыка вызвать другой?

Объявите маршрут в `use` вызывающего навыка: имя и `target` — навык вашего расширения или `ext:<extension>.<skill>`. Агент, выполняющий вызывающий навык, увидит под этим именем контракты цели и откроет её по адресу `<instance>.<skill>.<name>`. Маршрут — это предложение. Сам FlowKit ничего не вызывает: когда идти по маршруту, говорят ваши инструкции.

Пример: метод `decisions` не должен сам читать длинные источники. В расширении-примере `reading-list` есть навык `read`, который читает один источник ради вопроса, и `decide` его предлагает.

## С чего начинаем

В расширении есть навык `decide`. Расширение `reading-list` не установлено, экземпляра его в проекте нет.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions
printf '# Decide\n\n1. Name the options.\n2. Compare them with evidence.\n3. Recommend one.\n' > extensions/decisions/instructions/decide.md
-->

## Объявить маршрут

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
entry: order

assemblies:
  order: {text: "Collect questions first, then decide them one by one with the skill `decide`."}
  method: {file: instructions/decide.md}
  evidence: {text: "When a claim needs a source, hand the reading to `use.check`. Then decide."}
  before_reading: {text: "Write down the exact question before you hand over the reading."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: [method, evidence, core.write_note]
    use:
      check:
        target: ext:reading-list.read
        required_inputs: [question]
        instructions: {text: "Read only what bears on the decision."}
        assemble: [before_reading]
    delegation: {context: [core.flowkit, core.behaviour, order]}
```

| Поле маршрута | Кому достаётся |
|---|---|
| `target` | Вызываемый навык. Маршрут, записанный одной строкой, — это его `target`; список имён предлагает свои навыки под их именами |
| `instructions` | Вызываемому навыку: слой инструкций от вызывающего |
| `assemble` | Вызывающему: именованные части рядом с маршрутом |
| `required_inputs` | Вызывающему: поля, обязательные на этом маршруте сверх контракта цели |

Ни один из этих текстов не может показывать состояние. Подстановки в них следуют контракту, из которого заполняются ([заменяемые тексты](let-instances-replace-text.md)).

Подключите расширение и откройте `decide`. Маршрут ведёт в расширение, которое ещё не установлено:

<!-- run -->
```sh
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
cat >> choices/instance.yaml <<'YAML'
rules: Называй единицы измерения.
skills:
  decide:
    replace:
      core.write_note: {text: Записывай основания решений по одному на заметку.}
YAML
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}'
```

<!-- output -->
```
...
## use.check · `choices.decide.check`

Not available: reading-list is not installed. A person can run: flowkit install <source>, where the source is its folder or git+<url>.
```

Навык всё равно открывается: недоступный маршрут помечен, остальные инструкции на месте. Поэтому пишите их так, чтобы метод не ломался без помощника. Человек устанавливает расширение:

<!-- run -->
```sh
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}' --full
```

<!-- output -->
```
...
## use.check · `choices.decide.check`

Read one source for a question and keep a summary of it

### Inputs

```yaml
# What to read and what for.
required: [source]
...
```

Вызывающий получает контракты и ваш текст из `assemble`, но не метод навыка `read`: метод остаётся у того, кто его выполняет.

## Пойти по маршруту

Агент открывает адрес маршрута с постановкой цели:

<!-- run -->
```sh
flowkit --session reading open choices.decide.check --inputs '{source: "https://example.org/dds", question: "Что там про задержку?"}'
```

<!-- output -->
```
...
## The project of the caller

Instance: `choices`
...
# choices.decide.check

Read one source for a question and keep a summary of it
...
### From the extension `reading-list`
...
# Read a source
...
### From the calling skill

Read only what bears on the decision.

### Rules of the calling instance `choices`

Называй единицы измерения.

### Writing notes for `choices.decide`

Записывай основания решений по одному на заметку.
...
```

```mermaid
sequenceDiagram
    participant a as Агент
    participant f as FlowKit
    a->>f: open choices.decide
    f-->>a: метод decide и контракты use.check
    a->>f: open choices.decide.check с постановкой
    f-->>a: метод read и правила вызывающего
```

Метод `read` приходит только вторым ответом. Цель здесь взята без экземпляра `reading-list`, разовым вызовом: без состояния, с настройками по умолчанию и без значений `instance.*`, поэтому `folder` не заполнен. Агент берёт источник из постановки, пропускает очередь и возвращает `summary_text` и `answer` ([метод на один раз](use-method-once.md)). Контекст и местные правила для работы даёт `choices`. Правило о записи заметок приходит отдельно от метода `read`, потому что его задал вызывающий навык `choices.decide`. Берётся версия `reading-list`, объявленная в проекте, а если такой нет — самая новая из установленных, поэтому не полагайтесь на мелочи одной версии. Маршрут может вести и в подключённый экземпляр, если владелец привяжет его в `instance.yaml` ([настроить экземпляр](adjust-instance.md)).

Цель достигнута: `decide` предлагает чтение с его контрактом, а читают по методу `reading-list` с вашим ограничением. Без обязательного на маршруте поля ничего не выдаётся:

<!-- run: fails -->
```sh
flowkit open choices.decide.check --inputs '{source: "https://example.org/dds"}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'choices.decide.check inputs: this route also requires question.'
...
```

Если `decide` отдают другой сессии, ей может не хватить порядка работы: смотрите, [как передать его исполнителю](give-executor-context.md).

## Когда маршрут недоступен

Экземпляр может ограничить, какими чужими расширениями он пользуется. Тогда маршрут помечен как недоступный, а открыть его нельзя:

<!-- run -->
```sh
printf 'extensions: none\n' >> choices/instance.yaml
```

<!-- run: fails -->
```sh
flowkit open choices.decide.check --inputs '{source: x, question: y}'
```

<!-- output -->
```
error:
  code: not_visible
  message: 'ext:reading-list.read cannot be used from choices: its instance file does not make reading-list visible.'
...
```

## Что проверяет `validate`

Для маршрутов в свои навыки `validate` находит неизвестную цель и обязательное поле, которого цель не объявляет:

<!-- run: fails -->
```sh
sed -i 's/target: ext:reading-list.read/target: reed/' extensions/decisions/extension.yaml
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: invalid_use
  message: skill decide use check targets unknown skill 'reed'.
...
```

Маршрут в чужое расширение (`ext:...`) проверяется только при открытии, потому что расширение могут установить позже. Поэтому перед публикацией откройте каждый такой маршрут хотя бы раз. Маршруты, которые замыкаются в круг, дают `route_cycle` ([что получает агент, открыв навык](../contracts/skill-text.md)).
