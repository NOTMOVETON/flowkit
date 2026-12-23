---
id: f53f4fb2-63a8-471c-ad17-e9e655db4840
type: core.note@0.3.9
version: 2
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: f9841e0f-836d-4c14-b75c-d31ad82b986a
    version: 7
---
# Что дословно получает каждый агент?

Один вопрос про DDS проходит от CodeProcess к исследователю и двум помощникам. Подписи над цитатами показывают происхождение текста. По ссылкам «Чистый текст» можно открыть каждый результат без подписей.

Порядок секций задан в [описании навыков](../../../../examples/redesign/packages.yaml). Для своего навыка агент видит все секции. Для навыка из `use` он видит описание, вход и выход. Собственные инструкции подключённого навыка и его дальнейшие вызовы получает исполнитель. [Настройки проекта](../../../../examples/redesign/wiki.yaml) добавляют к месту вызова местные правила.

В `inputs` и `outputs` первым идёт блок `yaml` с исходной схемой. Файл попадает в блок целиком, включая комментарии. Для встроенной схемы примера снимаем общий отступ. Следом идут все файлы `assemble` по порядку. Если `assemble` отсутствует, достаточно схемы. Имена разделов в примере повторяют ключи YAML. Дополнительные подстановки контрактов в Markdown не нужны.

Значения `task` относятся к конкретному поручению. Вложение [`inputs/d7.md`](../../../../examples/redesign/inputs/d7.md) доступно по указанному имени. Если сборка превышает доступный контекст, предлагается указать, какой фрагмент не помещается, и оставить исходный текст без сокращений.

Это статический пример нового формата. Здесь показана часть контекста, которую собирает FlowKit для выбранного действия. История чата и уже открытый контекст проекта остаются за пределами примера.

Исходные файлы пакетов написаны на английском. Цитаты сохраняют язык оригинала. Данные D7 вымышлены.

## Основная сессия CodeProcess

`work.code.discuss.architecture` · [Чистый текст](../../../../examples/redesign/rendered/architecture.md)

В `use.research` попадают контракты `investigate` и два местных правила вызова. Координатор сам выберет способ проверки.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `code-process@1.0.0.skills.architecture`

> # architecture

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `code-process@1.0.0.skills.architecture.description`

> Choose a design for a specific scenario.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `code-process@1.0.0.skills.architecture.inputs`

> ## inputs

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `code-process@1.0.0.skills.architecture.inputs.schema`

> ```yaml
> type: object
> additionalProperties: false
> required: [question, constraints]
> properties:
>   question: {type: string, pattern: '\S', description: 'Which design choice will change the outcome?'}
>   constraints: {type: string, pattern: '\S', description: 'What limits the choice and what evidence is available?'}
> ```

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `code-process@1.0.0.skills.architecture.instructions`

> ## instructions

[`instructions/behavior.md`](../../../../examples/redesign/instructions/behavior.md)

> Use the agreed project boundaries and report what you verified.

[`instructions/architecture.md`](../../../../examples/redesign/instructions/architecture.md) + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.root.inputs.question` + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.root.inputs.constraints`

> Can we calculate delay for every frame? Use the existing D7 capture. No changes to the sender.

[`instructions/architecture.md`](../../../../examples/redesign/instructions/architecture.md)

> Compare the options and identify the assumptions that could change the choice. Describe your recommendation in `design`, cite its supporting records in the `evidence` list and explain in `limits` where the recommendation stops applying.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `code-process@1.0.0.assemblies.writing.text`

> Distinguish the proposed design from observed behavior.

[`wiki.yaml`](../../../../examples/redesign/wiki.yaml) · `spaces.work.code.use.research.target`

> ## use.research

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.investigate.description`

> Investigate an open question against available evidence.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.investigate.inputs`

> ### inputs

[`contracts/research-input.yaml`](../../../../examples/redesign/contracts/research-input.yaml)

> ```yaml
> type: object
> additionalProperties: false
> required: [question, scope]
> properties:
>   question:
>     type: string
>     pattern: '\S'
>     description: One uncertainty that could change the decision.
>   scope:
>     description: Allowed versions, sources and exclusions. Supply text, a live path or an attached file.
>     oneOf:
>       - {type: string, pattern: '\S'}
>       - type: object
>         additionalProperties: false
>         required: [path]
>         properties:
>           path: {type: string, pattern: '\S', description: Reference relative to the caller's root.}
>       - type: object
>         additionalProperties: false
>         required: [file]
>         properties:
>           file: {type: string, pattern: '\S', description: Attach a copy of this file to the assignment.}
>   workers:
>     type: object
>     description: Settings for helpers that the investigator may launch.
>     additionalProperties: false
>     required: [model, effort]
>     properties:
>       model: {type: string, pattern: '\S', description: Model for each helper.}
>       effort: {enum: [low, medium, high], description: Reasoning effort for each helper.}
> ```

[`research/scope-format.md`](../../../../examples/redesign/research/scope-format.md)

> The `question` field holds the question in plain text. The `scope` field sets the search boundaries as text, a reference such as `{path: notes.md}` or an attached copy such as `{file: notes.md}`.

[`research/scope-meaning.md`](../../../../examples/redesign/research/scope-meaning.md)

> The scope identifies the version, allowed sources and exclusions. Optional `workers.model` and `workers.effort` apply only to helpers and must be specified together.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.investigate.outputs`

> ### outputs

[`contracts/research-output.yaml`](../../../../examples/redesign/contracts/research-output.yaml)

> ```yaml
> # This example contract asks for ten sources. The threshold belongs to this skill.
> type: object
> additionalProperties: false
> required: [finding, sources, limits]
> properties:
>   finding: {type: string, pattern: '\S', description: A supported answer to the assigned question.}
>   sources:
>     type: array
>     description: Distinct source references that support the finding.
>     minItems: 10
>     uniqueItems: true
>     items: {type: string, pattern: '\S'}
>   limits: {type: string, pattern: '\S', description: What remains unknown and why.}
> ```

[`research/answer.md`](../../../../examples/redesign/research/answer.md)

> The investigation returns a text answer in `finding` that distinguishes the specification's guarantees from observations in a sample.

[`research/sources.md`](../../../../examples/redesign/research/sources.md)

> Count two links to the same record as one source. Keep the investigation open until `sources` meets the minimum in the output schema.

[`research/limits.md`](../../../../examples/redesign/research/limits.md)

> The text in `limits` explains which cases remain unverified and how that affects the decision.

[`wiki.yaml`](../../../../examples/redesign/wiki.yaml) · `spaces.work.code.use.research.assemble`

> ### use.research.assemble

[`rules/research.md`](../../../../examples/redesign/rules/research.md)

> If a missing fact could change the design, use `research` to check it. Delegate the investigation to a subagent using the settings chosen by the user.

[`rules/suborchestrator.md`](../../../../examples/redesign/rules/suborchestrator.md)

> Base the question on the decision at hand. The investigator can help narrow the scope.

[`wiki.yaml`](../../../../examples/redesign/wiki.yaml) · `spaces.work.code.instructions.discuss.architecture.append`

> ## evidence

[`wiki.yaml`](../../../../examples/redesign/wiki.yaml) · `spaces.work.code.assemblies.evidence.text`

> Record the DDS version next to each observation.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `code-process@1.0.0.skills.architecture.outputs`

> ## outputs

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `code-process@1.0.0.skills.architecture.outputs.schema`

> ```yaml
> type: object
> additionalProperties: false
> required: [design, evidence, limits]
> properties:
>   design: {type: string, pattern: '\S', description: 'Recommended design, responsibilities and guarantees.'}
>   evidence: {type: array, items: {type: string, pattern: '\S'}, minItems: 1, uniqueItems: true, description: 'Sources and observations supporting the choice.'}
>   limits: {type: string, pattern: '\S', description: 'Cases that the design cannot cover.'}
> ```

## Координатор Research

`home.research.investigate` · [Чистый текст](../../../../examples/redesign/rendered/investigate.md)

У `use.check` есть описание и две схемы. Собственная инструкция `check` появляется только у помощников. После `use.check` идёт результат самого `investigate`.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.investigate`

> # investigate

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.investigate.description`

> Investigate an open question against available evidence.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.investigate.inputs`

> ## inputs

[`contracts/research-input.yaml`](../../../../examples/redesign/contracts/research-input.yaml)

> ```yaml
> type: object
> additionalProperties: false
> required: [question, scope]
> properties:
>   question:
>     type: string
>     pattern: '\S'
>     description: One uncertainty that could change the decision.
>   scope:
>     description: Allowed versions, sources and exclusions. Supply text, a live path or an attached file.
>     oneOf:
>       - {type: string, pattern: '\S'}
>       - type: object
>         additionalProperties: false
>         required: [path]
>         properties:
>           path: {type: string, pattern: '\S', description: Reference relative to the caller's root.}
>       - type: object
>         additionalProperties: false
>         required: [file]
>         properties:
>           file: {type: string, pattern: '\S', description: Attach a copy of this file to the assignment.}
>   workers:
>     type: object
>     description: Settings for helpers that the investigator may launch.
>     additionalProperties: false
>     required: [model, effort]
>     properties:
>       model: {type: string, pattern: '\S', description: Model for each helper.}
>       effort: {enum: [low, medium, high], description: Reasoning effort for each helper.}
> ```

[`research/scope-format.md`](../../../../examples/redesign/research/scope-format.md)

> The `question` field holds the question in plain text. The `scope` field sets the search boundaries as text, a reference such as `{path: notes.md}` or an attached copy such as `{file: notes.md}`.

[`research/scope-meaning.md`](../../../../examples/redesign/research/scope-meaning.md)

> The scope identifies the version, allowed sources and exclusions. Optional `workers.model` and `workers.effort` apply only to helpers and must be specified together.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.investigate.instructions`

> ## instructions

[`research/collect.md`](../../../../examples/redesign/research/collect.md)

> Use the request and available context to establish what needs checking. Ask only for details you cannot recover from the supplied material.

[`research/check-input.md`](../../../../examples/redesign/research/check-input.md) + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.research.registration.inputs.question` + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.research.registration.inputs.scope`

> Is the sender timestamp always present? The supplied scope is `{file: inputs/d7.md}`.

[`research/check-input.md`](../../../../examples/redesign/research/check-input.md)

> Check that the material is readable and covers the requested version. If it does not, identify the mismatch and ask for the smallest correction that lets you continue.

[`research/method.md`](../../../../examples/redesign/research/method.md)

> Identify the claims that need evidence. Compare the records and resolve conflicting observations where possible. If you lack evidence, explain what is missing before returning a result.

[`research/workers.md`](../../../../examples/redesign/research/workers.md)

> If independent checks would help, delegate each one through `check` using the user's settings. Review the evidence yourself before combining the results.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.investigate.use`

> ## use.check

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.description`

> Check one subquestion against the assigned records.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.inputs`

> ### inputs

[`contracts/check-input.yaml`](../../../../examples/redesign/contracts/check-input.yaml)

> ```yaml
> type: object
> additionalProperties: false
> required: [question, sources]
> properties:
>   question: {type: string, pattern: '\S', description: Specific subquestion for this helper.}
>   sources:
>     type: array
>     description: References to the records supplied with this subquestion.
>     items: {type: string, pattern: '\S'}
>     minItems: 1
>     uniqueItems: true
> ```

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.outputs`

> ### outputs

[`contracts/check-output.yaml`](../../../../examples/redesign/contracts/check-output.yaml)

> ```yaml
> type: object
> additionalProperties: false
> required: [observation, sources, limits]
> properties:
>   observation: {type: string, pattern: '\S', description: What the assigned records establish.}
>   sources:
>     type: array
>     description: Exact references supporting this observation.
>     items: {type: string, pattern: '\S'}
>     minItems: 1
>     uniqueItems: true
>   limits: {type: string, pattern: '\S', description: What remains unknown in this subset.}
> ```

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.investigate.outputs`

> ## outputs

[`contracts/research-output.yaml`](../../../../examples/redesign/contracts/research-output.yaml)

> ```yaml
> # This example contract asks for ten sources. The threshold belongs to this skill.
> type: object
> additionalProperties: false
> required: [finding, sources, limits]
> properties:
>   finding: {type: string, pattern: '\S', description: A supported answer to the assigned question.}
>   sources:
>     type: array
>     description: Distinct source references that support the finding.
>     minItems: 10
>     uniqueItems: true
>     items: {type: string, pattern: '\S'}
>   limits: {type: string, pattern: '\S', description: What remains unknown and why.}
> ```

[`research/answer.md`](../../../../examples/redesign/research/answer.md)

> The investigation returns a text answer in `finding` that distinguishes the specification's guarantees from observations in a sample.

[`research/sources.md`](../../../../examples/redesign/research/sources.md)

> Count two links to the same record as one source. Keep the investigation open until `sources` meets the minimum in the output schema.

[`research/limits.md`](../../../../examples/redesign/research/limits.md)

> The text in `limits` explains which cases remain unverified and how that affects the decision.

## Помощник по спецификации

`home.research.check` · [Чистый текст](../../../../examples/redesign/rendered/check-manual.md)

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check`

> # check

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.description`

> Check one subquestion against the assigned records.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.inputs`

> ## inputs

[`contracts/check-input.yaml`](../../../../examples/redesign/contracts/check-input.yaml)

> ```yaml
> type: object
> additionalProperties: false
> required: [question, sources]
> properties:
>   question: {type: string, pattern: '\S', description: Specific subquestion for this helper.}
>   sources:
>     type: array
>     description: References to the records supplied with this subquestion.
>     items: {type: string, pattern: '\S'}
>     minItems: 1
>     uniqueItems: true
> ```

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.instructions`

> ## instructions

[`research/check-records.md`](../../../../examples/redesign/research/check-records.md) + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.manual.registration.inputs.question` + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.manual.registration.inputs.sources`

> What do the specifications and implementation allow? Use only `[manual@2, format@1, sender@4, receiver@3, decoder@1]`.

[`research/check-records.md`](../../../../examples/redesign/research/check-records.md)

> Check the records directly. If evidence is missing, tell the investigator which record you need.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.outputs`

> ## outputs

[`contracts/check-output.yaml`](../../../../examples/redesign/contracts/check-output.yaml)

> ```yaml
> type: object
> additionalProperties: false
> required: [observation, sources, limits]
> properties:
>   observation: {type: string, pattern: '\S', description: What the assigned records establish.}
>   sources:
>     type: array
>     description: Exact references supporting this observation.
>     items: {type: string, pattern: '\S'}
>     minItems: 1
>     uniqueItems: true
>   limits: {type: string, pattern: '\S', description: What remains unknown in this subset.}
> ```

## Помощник по записи

`home.research.check` · [Чистый текст](../../../../examples/redesign/rendered/check-capture.md)

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check`

> # check

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.description`

> Check one subquestion against the assigned records.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.inputs`

> ## inputs

[`contracts/check-input.yaml`](../../../../examples/redesign/contracts/check-input.yaml)

> ```yaml
> type: object
> additionalProperties: false
> required: [question, sources]
> properties:
>   question: {type: string, pattern: '\S', description: Specific subquestion for this helper.}
>   sources:
>     type: array
>     description: References to the records supplied with this subquestion.
>     items: {type: string, pattern: '\S'}
>     minItems: 1
>     uniqueItems: true
> ```

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.instructions`

> ## instructions

[`research/check-records.md`](../../../../examples/redesign/research/check-records.md) + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.capture.registration.inputs.question` + [`research.yaml`](../../../../examples/redesign/research.yaml) · `sessions.capture.registration.inputs.sources`

> Is the timestamp absent in any supplied sample? Use only `[startup@2, capture@1, replay@3, test@5, checklist@2]`.

[`research/check-records.md`](../../../../examples/redesign/research/check-records.md)

> Check the records directly. If evidence is missing, tell the investigator which record you need.

[`packages.yaml`](../../../../examples/redesign/packages.yaml) · `research@1.0.0.skills.check.outputs`

> ## outputs

[`contracts/check-output.yaml`](../../../../examples/redesign/contracts/check-output.yaml)

> ```yaml
> type: object
> additionalProperties: false
> required: [observation, sources, limits]
> properties:
>   observation: {type: string, pattern: '\S', description: What the assigned records establish.}
>   sources:
>     type: array
>     description: Exact references supporting this observation.
>     items: {type: string, pattern: '\S'}
>     minItems: 1
>     uniqueItems: true
>   limits: {type: string, pattern: '\S', description: What remains unknown in this subset.}
> ```

[Настройка проекта](configuration.md) · [Контракты](contracts.md) · [Карта обсуждения](README.md)
