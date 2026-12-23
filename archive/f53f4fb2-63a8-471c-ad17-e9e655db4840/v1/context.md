---
id: f53f4fb2-63a8-471c-ad17-e9e655db4840
type: core.note@0.3.9
version: 1
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: f9841e0f-836d-4c14-b75c-d31ad82b986a
    version: 7
---
# Что дословно получает каждый агент?

В этой пробе один вопрос про DDS проходит от CodeProcess к исследователю и двум помощникам. Реплики ниже собраны из реальных файлов. Подписи над цитатами показывают происхождение текста и остаются за пределами контекста. По ссылкам «Чистый текст» можно открыть каждый результат без подписей.

**Выбранная сборка вставляется целиком.** Шаблон не пересказывает и не обрезает текст. Если размер превышает доступный контекст, предлагается сообщить, какой фрагмент не помещается. Скрытое сокращение нарушило бы контракт.

В [описании навыков](../../../../examples/redesign/packages.yaml) автор выбирает место каждой вставки. Здесь два примера.

- [Правило вызова](../../../../examples/redesign/rules/suborchestrator.md) содержит `{{ use.research.outputs }}`. В этом месте разворачиваются [`answer`](../../../../examples/redesign/research/answer.md) → [`sources`](../../../../examples/redesign/research/sources.md) → [`limits`](../../../../examples/redesign/research/limits.md). Их же получает сам исследователь, поскольку в его `instructions.assemble` явно указано `outputs`.
- В [`research/sources.md`](../../../../examples/redesign/research/sources.md) выражение `{{ outputs.schema.properties.sources.minItems }}` подставляет только значение `10`. Всё предложение вокруг числа написал автор файла. Внутренние ссылки разрешаются в том навыке, которому принадлежит шаблон.

Если на входе нужен только короткий текст, автор может написать в подсказке одну строку «Исследование требует хотя бы `{{ use.research.outputs.schema.properties.sources.minItems }}` подтверждающих источников» и убрать вставку всей сборки. Оба варианта используют один порог из схемы. Сама по себе таблица полей в схеме не добавляет в ответ ни заголовков, ни списков.

`task` обозначает заполненные входы именно этого запуска. Значения из задания подставляются как данные. Список и ссылка на файл показаны в однострочной записи YAML. Вложение [`inputs/d7.md`](../../../../examples/redesign/inputs/d7.md) доступно по указанному имени, его содержимое не вклеено в инструкцию. Порядок абзацев определяют [настройки проекта](../../../../examples/redesign/wiki.yaml) и [описания навыков](../../../../examples/redesign/packages.yaml). Между фрагментами оставлена пустая строка.

Это статическая проверка предложенного формата. Показан текст инструкций FlowKit для выбранного действия. Уже открытый контекст проекта, собственные сообщения среды и история чата в него не входят.

Исходные файлы пакетов написаны на английском. Цитаты сохраняют язык оригинала. Данные D7 вымышлены.

## Основная сессия CodeProcess

`work.code.discuss.architecture` · [Чистый текст](../../../../examples/redesign/rendered/architecture.md)

К основной инструкции добавляются `use.research` и `evidence`. Оба фрагмента про входы и все три фрагмента про результат подставляет [`rules/suborchestrator.md`](../../../../examples/redesign/rules/suborchestrator.md).

[`instructions/behavior.md`](../../../../examples/redesign/instructions/behavior.md)

> Use the agreed project boundaries and report what you verified.

[`instructions/architecture.md`](../../../../examples/redesign/instructions/architecture.md) + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.root.inputs.question` + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.root.inputs.constraints`

> Can we calculate delay for every frame? Use the existing D7 capture. No changes to the sender.

[`instructions/architecture.md`](../../../../examples/redesign/instructions/architecture.md)

> Compare the options and identify the assumptions that could change the choice. Describe your recommendation in `design`, cite its supporting records in the `evidence` list and explain in `limits` where the recommendation stops applying.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `code-process@1.0.0.assemblies.writing.text`

> Distinguish the proposed design from observed behavior.

[`rules/research.md`](../../../../examples/redesign/rules/research.md)

> If a missing fact could change the design, use `research` to check it. Delegate the investigation to a subagent using the settings chosen by the user.

[`rules/suborchestrator.md`](../../../../examples/redesign/rules/suborchestrator.md)

> Base the question on the decision at hand. The investigator can help narrow the scope.

[`research/scope-format.md`](../../../../examples/redesign/research/scope-format.md)

> The `question` field holds the question in plain text. The `scope` field sets the search boundaries as text, a reference such as `{path: notes.md}` or an attached copy such as `{file: notes.md}`.

[`research/scope-meaning.md`](../../../../examples/redesign/research/scope-meaning.md)

> The scope identifies the version, allowed sources and exclusions. Optional `workers.model` and `workers.effort` apply only to helpers and must be specified together.

[`research/answer.md`](../../../../examples/redesign/research/answer.md)

> The investigation returns a text answer in `finding` that distinguishes the specification's guarantees from observations in a sample.

[`research/sources.md`](../../../../examples/redesign/research/sources.md) + [`contracts/research-output.yaml`](../../../../examples/redesign/contracts/research-output.yaml) · `properties.sources.minItems`

> The `sources` list must contain at least 10 distinct supporting records. Two links to one record count once. When evidence falls short, the investigation stays open.

[`research/limits.md`](../../../../examples/redesign/research/limits.md)

> The text in `limits` explains which cases remain unverified and how that affects the decision.

[`wiki.yaml`](../../../../examples/redesign/wiki.yaml) · `spaces.work.code.assemblies.evidence.text`

> Record the DDS version next to each observation.

## Координатор Research

`home.research.investigate` · [Чистый текст](../../../../examples/redesign/rendered/investigate.md)

В середине инструкции два абзаца из `check` вставлены через `{{ use.check.inputs }}` и `{{ use.check.outputs }}` в [`research/workers.md`](../../../../examples/redesign/research/workers.md). При прямом запуске с теми же входами после их сбора получится тот же текст.

[`research/collect.md`](../../../../examples/redesign/research/collect.md)

> Use the request and available context to establish what needs checking. Ask only for details you cannot recover from the supplied material.

[`research/scope-format.md`](../../../../examples/redesign/research/scope-format.md)

> The `question` field holds the question in plain text. The `scope` field sets the search boundaries as text, a reference such as `{path: notes.md}` or an attached copy such as `{file: notes.md}`.

[`research/scope-meaning.md`](../../../../examples/redesign/research/scope-meaning.md)

> The scope identifies the version, allowed sources and exclusions. Optional `workers.model` and `workers.effort` apply only to helpers and must be specified together.

[`research/check-input.md`](../../../../examples/redesign/research/check-input.md) + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.research.registration.inputs.question` + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.research.registration.inputs.scope`

> Is the sender timestamp always present? The supplied scope is `{file: inputs/d7.md}`.

[`research/check-input.md`](../../../../examples/redesign/research/check-input.md)

> Check that the material is readable and covers the requested version. If it does not, identify the mismatch and ask for the smallest correction that lets you continue.

[`research/method.md`](../../../../examples/redesign/research/method.md)

> Identify the claims that need evidence. Compare the records and resolve conflicting observations where possible. If you lack evidence, explain what is missing before returning a result.

[`research/workers.md`](../../../../examples/redesign/research/workers.md)

> If independent checks would help, delegate each one through `check` using the user's settings. Review the evidence yourself before combining the results.

[`research/check-request.md`](../../../../examples/redesign/research/check-request.md)

> Each check covers one question in `question` and a list of record references in `sources`. Restrict the check to those records.

[`research/check-result.md`](../../../../examples/redesign/research/check-result.md)

> The check returns an `observation` in plain text, the list of supporting references in `sources` and a sentence in `limits` explaining what those records leave open.

[`research/answer.md`](../../../../examples/redesign/research/answer.md)

> The investigation returns a text answer in `finding` that distinguishes the specification's guarantees from observations in a sample.

[`research/sources.md`](../../../../examples/redesign/research/sources.md) + [`contracts/research-output.yaml`](../../../../examples/redesign/contracts/research-output.yaml) · `properties.sources.minItems`

> The `sources` list must contain at least 10 distinct supporting records. Two links to one record count once. When evidence falls short, the investigation stays open.

[`research/limits.md`](../../../../examples/redesign/research/limits.md)

> The text in `limits` explains which cases remain unverified and how that affects the decision.

## Помощник по спецификации

`home.research.check` · [Чистый текст](../../../../examples/redesign/rendered/check-manual.md)

[`research/check-records.md`](../../../../examples/redesign/research/check-records.md) + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.manual.registration.inputs.question` + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.manual.registration.inputs.sources`

> What do the specifications and implementation allow? Use only `[manual@2, format@1, sender@4, receiver@3, decoder@1]`.

[`research/check-records.md`](../../../../examples/redesign/research/check-records.md)

> Check the records directly. If evidence is missing, tell the investigator which record you need.

[`research/check-result.md`](../../../../examples/redesign/research/check-result.md)

> The check returns an `observation` in plain text, the list of supporting references in `sources` and a sentence in `limits` explaining what those records leave open.

## Помощник по записи

`home.research.check` · [Чистый текст](../../../../examples/redesign/rendered/check-capture.md)

[`research/check-records.md`](../../../../examples/redesign/research/check-records.md) + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.capture.registration.inputs.question` + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.capture.registration.inputs.sources`

> Is the timestamp absent in any supplied sample? Use only `[startup@2, capture@1, replay@3, test@5, checklist@2]`.

[`research/check-records.md`](../../../../examples/redesign/research/check-records.md)

> Check the records directly. If evidence is missing, tell the investigator which record you need.

[`research/check-result.md`](../../../../examples/redesign/research/check-result.md)

> The check returns an `observation` in plain text, the list of supporting references in `sources` and a sentence in `limits` explaining what those records leave open.

[Настройка проекта](configuration.md) · [Контракты](contracts.md) · [Карта обсуждения](README.md)
