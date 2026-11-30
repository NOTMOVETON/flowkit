---
type: core.note@0.1.5
id: 1ddd7bb5-28aa-40f5-8404-d45c0e3a682c
relations: []
version: 8
---

# Сценарий 1. Основной агент выполняет работу в mock-alpha

Статус: предложение для последовательного ревью. Оба пакета — core и mock-alpha — показаны в целевом устройстве общей новой модели; пакеты, их подключение и команды ещё не реализованы. Сначала согласовываются сценарии, затем готовятся концепции, документация и реализация. YAML приведены целиком, Markdown-инструкции — кратко с источниками. mock-beta и подагент относятся к следующим сценариям; здесь проверяется запись метки.

`core@0.2.0` — выбранный номер целевой, ещё не выпущенной версии существующего core; текущий `core@0.1.5` служит источником переноса и переработки. Сохраняем состав, стабильные имена и смысл существующих core.note и шести отношений core (based_on, part_of, requires, refines, illustrates, about), без расширения или сокращения этой онтологии; структуру, файлы, декларации и сборки самого core можно переработать, а новый суффикс версии пакета не означает новый тип по смыслу. Это развитие того же core, без отдельного foundation.

## Запрос и исходная ситуация

Человек: «В экземпляре alpha (mock-alpha) выполни следующий пункт плана: запиши метку ALPHA в /tmp/flowkit-alpha-marker.md, прочитай файл и проверь точное совпадение. Сохрани результат работы. Затем создай диагностический отчёт этой сессии».

Агент выбирает `s-main` ключом сессии этого прогона и входит в уже существующий экземпляр `alpha`, установленный из `mock-alpha@0.1.0`. Истории чтения у агента нет. Состояние проекта уже есть: пункт `mark` ожидает выполнения. Агент выполняет всю работу сам средствами своей среды; FlowKit выдаёт инструкции и фиксирует сообщённый результат, но не создаёт агентов и не наблюдает shell.

До первой команды среда должна полностью загрузить явно выбранную исполнительскую сборку `pkg:core@0.2.0/extension.yaml#/instructions/bootstrap`, объявленную для навыка `flowkit`. Она включает целевой `skills/flowkit/SKILL.md`, переработанный из существующего [core/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/SKILL.md). В сценарии даём только содержание: выбор экземпляра и навыка, передача задания, run и делегирование, revision/digest, состояние и планы, чтение и публикация материалов, установка и диагностика. В рабочей сессии и диагностической записи сохраняется полный фактически загруженный текст и его исходный путь, а не это резюме.

Сборка `entry` явно не включает bootstrap; отсутствие повтора не зависит от истории чтения.

## Целевой пакет core

Core предоставляет базовую онтологию и рабочий навык FlowKit. Предметный процесс и экземпляр ему не нужны: навык объявлен в manifest напрямую. Автор пакета явно выбирает `context.entry`, точечные `context.parts`, каталог и сборки навыка; инструмент не ищет SKILL или онтологические инструкции по соглашению об именах.

```text
core/
├── extension.yaml
├── ontology/
│   └── definitions.yaml
├── instructions/
│   ├── ontology.md
│   └── relations/
│       ├── based_on.md
│       ├── part_of.md
│       ├── requires.md
│       ├── refines.md
│       ├── illustrates.md
│       └── about.md
└── skills/
    └── flowkit/
        ├── SKILL.md
        └── references/
            ├── materials.md
            ├── runs.md
            └── workspaces.md
```

Существующие файлы ниже — источники переработки, а не целевая конфигурация. Все ссылки в таблице ведут на реальные оригиналы.

| Существующий источник | Целевое расположение / изменение |
|---|---|
| [core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml) | `core/extension.yaml`: единая регистрация онтологии, навыка и явно выбранных сборок контекста. |
| [core/process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/process.yaml) | Объявление `flowkit` переносится в `extension.yaml`; отдельный пустой предметный процесс не сохраняется. |
| [core/ontology.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology.yaml) | `core/ontology/definitions.yaml`: core.note и те же шесть отношений в общей модели реестра; добавлена схема конверта материала. |
| [core/relations/based_on.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/based_on.md), [part_of.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/part_of.md), [requires.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/requires.md), [refines.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/refines.md), [illustrates.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/illustrates.md), [about.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/about.md) | `core/instructions/relations/*.md`: перенос с сохранением смысла, подключение через общие сборки `file/include`. |
| [core/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/SKILL.md) | `core/skills/flowkit/SKILL.md`: обновлённая базовая инструкция рабочих команд и конфигурации новой модели. |
| [materials.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/materials.md), [runs.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/runs.md), [workspaces.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/workspaces.md) | Те же целевые пути `core/skills/flowkit/references/`: переработка инструкций материалов, работ и экземпляров под новую модель; `instructions/ontology.md` даёт общий ввод к онтологии. |

<details>
<summary>Все целевые YAML core целиком</summary>

`core/extension.yaml`

```yaml
id: core
version: 0.2.0
ontology: ontology/definitions.yaml
context:
  entry: '#/instructions/entry'
  parts:
    ontology: '#/instructions/ontology'
    catalog: '#/instructions/catalog'
skills:
  flowkit:
    caller: {include: extension.yaml#/instructions/catalog}
    executor: {include: extension.yaml#/instructions/bootstrap}
instructions:
  bootstrap:
    - file: skills/flowkit/SKILL.md
  catalog:
    - text: 'Навык flowkit: пользоваться FlowKit. Вход — запрос человека и явно выбранные пакет, экземпляр и сессия, когда они нужны операции; выход — полученный контекст или результат объявленной операции. Исполнительская инструкция доступна через skills.flowkit.executor; подробности материалов, работ и экземпляров читаются по ссылкам SKILL.md.'
  ontology:
    - file: instructions/ontology.md
    - file: skills/flowkit/references/materials.md
    - include: ontology/definitions.yaml#/types/core.note@0.2.0/instructions
    - include: ontology/definitions.yaml#/relations/core.based_on@0.2.0/instructions
    - include: ontology/definitions.yaml#/relations/core.part_of@0.2.0/instructions
    - include: ontology/definitions.yaml#/relations/core.requires@0.2.0/instructions
    - include: ontology/definitions.yaml#/relations/core.refines@0.2.0/instructions
    - include: ontology/definitions.yaml#/relations/core.illustrates@0.2.0/instructions
    - include: ontology/definitions.yaml#/relations/core.about@0.2.0/instructions
  entry:
    - include: extension.yaml#/instructions/ontology
    - include: extension.yaml#/instructions/catalog
```

`core/ontology/definitions.yaml`

```yaml
schemas:
  material_ref:
    type: object
    additionalProperties: false
    required: [kind, id, version]
    properties:
      kind: {const: note}
      id: {type: string, minLength: 1}
      version: {type: integer, minimum: 1}
  instance_ref:
    type: object
    additionalProperties: false
    required: [kind, id]
    properties:
      kind: {const: instance}
      id: {type: string, minLength: 1}
  target_ref:
    oneOf:
      - {$ref: '#/schemas/material_ref'}
      - {$ref: '#/schemas/instance_ref'}
  relation:
    type: object
    additionalProperties: false
    required: [relation, target]
    properties:
      relation: {type: string, minLength: 1}
      target: {$ref: '#/schemas/target_ref'}
types:
  core.note@0.2.0:
    description: A general-purpose note with content and links to related materials.
    format: markdown-frontmatter
    instructions:
      - text: 'core.note — общая заметка с Markdown-содержимым и ссылками на связанные материалы; специальные предметные поля не требуются.'
    schema:
      type: object
      additionalProperties: false
      required: [type, id, version, relations]
      properties:
        type: {const: 'core.note@0.2.0'}
        id: {type: string, minLength: 1}
        version: {type: integer, minimum: 1}
        relations:
          type: array
          uniqueItems: true
          items: {$ref: '#/schemas/relation'}
relations:
  core.based_on@0.2.0:
    description: Использованный источник информации или решения, повлиявший на материал.
    instructions: [{file: '../instructions/relations/based_on.md'}]
  core.part_of@0.2.0:
    description: Материал является составной частью цели.
    instructions: [{file: '../instructions/relations/part_of.md'}]
  core.requires@0.2.0:
    description: Цель необходима для применения, завершения или понимания материала.
    instructions: [{file: '../instructions/relations/requires.md'}]
  core.refines@0.2.0:
    description: Материал уточняет положение цели, сохраняя его смысл.
    instructions: [{file: '../instructions/relations/refines.md'}]
  core.illustrates@0.2.0:
    description: Материал показывает конкретный пример идеи, образца или поведения из цели.
    instructions: [{file: '../instructions/relations/illustrates.md'}]
  core.about@0.2.0:
    description: Цель является основным предметом материала.
    instructions: [{file: '../instructions/relations/about.md'}]
```

</details>

Реестр типов и отношений core строится тем же способом, что реестр mock-alpha ниже. Точные ID `core.note@0.2.0` и `core.*@0.2.0` принадлежат будущему каталогу. `schemas.material_ref` адресует точную версию материала (`kind: note`, `id`, `version`), `schemas.instance_ref` — идентичность зарегистрированного экземпляра (`kind: instance`, `id`), а `schemas.target_ref` допускает обе формы. Это формы адресации целей, а не новые типы или отношения онтологии. Отношения не объявляют `source_types`, `target_types` или `same_id`: например, about сохраняет смысл основного предмета, включая экземпляр из исходной инструкции. Поле `relations[].relation` открыто для любого отношения подключённого реестра, включая mock-alpha.checks. Здесь не вводится закрытый enum базовых имён.

## Предлагаемая фикстура

Целевое предусловие прогона: после реализации core и mock-alpha установлены, экземпляр alpha зарегистрирован с готовым состоянием. Дерево ниже задаёт файлы mock-alpha и экземпляра. Ключ в `processes` — авторский ID процесса, значение — путь к его описанию. `roadmap.current=mark` — пункт плана, `work.process=create-marker` — процесс его выполнения. Пакет содержит четыре доступных навыка и два процесса; в этом прогоне используется `create-marker` через `marker`. Для инструкций, шаблонов и текстовых результатов используется `.md`, для системных описаний и структурированных данных — `.yaml`.

Зависимость mock-alpha — `core@0.2.0`. Целевая регистрация: `core@0.2.0 → installed core (source: переработанный пакет core из дерева выше)`, `mock-alpha@0.1.0 → fixture/packages/mock-alpha/extension.yaml`, `alpha → fixture/alpha/instance.yaml`.

`pkg:core@0.2.0/` адресует точный целевой снимок core, `instance:/` — выбранный экземпляр. Относительные ссылки разрешаются относительно содержащего YAML. Markdown-ссылки на core ведут на существующие оригиналы. Расположение файлов задаётся явными ссылками.

```text
fixture/
├── packages/
│   └── mock-alpha/
│       ├── extension.yaml
│       ├── ontology/definitions.yaml
│       ├── processes/
│       │   ├── create-marker.yaml
│       │   └── revise-marker.yaml
│       ├── instructions/
│       │   ├── context.yaml
│       │   └── ontology.md
│       ├── skills/
│       │   ├── assemblies.yaml
│       │   ├── marker/SKILL.md
│       │   ├── prepare/SKILL.md
│       │   ├── inspect/SKILL.md
│       │   └── summarize/SKILL.md
│       └── templates/
│           ├── assignment.md
│           ├── navigation.md
│           ├── plan.md
│           └── state.md
└── alpha/
    ├── instance.yaml
    ├── layout.md
    ├── map.yaml
    ├── project/
    │   ├── project.md
    │   └── style.md
    ├── materials/                 # здесь пока нет файлов
    └── state/
        └── state.yaml
```

Полное содержимое системных YAML; `text`, `file`, `include` и `render` — один универсальный механизм упорядоченной сборки. Названия `entry`, `execute`, `local` авторские. Системных типов «стиль» или «вход» здесь нет.

<details>
<summary>Системные описания mock-alpha и экземпляра alpha</summary>

`packages/mock-alpha/extension.yaml`

```yaml
id: mock-alpha
version: 0.1.0
dependencies: [core@0.2.0]
ontology: ontology/definitions.yaml
context: {entry: '#/instructions/entry', parts: {ontology: '#/instructions/ontology', local: '#/instructions/local'}}
processes: {create-marker: processes/create-marker.yaml, revise-marker: processes/revise-marker.yaml}
skills:
  marker:
    caller: {include: instructions/context.yaml#/card}
    executor: {include: extension.yaml#/instructions/execute}
  prepare:
    caller: {include: skills/assemblies.yaml#/prepare/caller}
    executor: {include: skills/assemblies.yaml#/prepare/executor}
  inspect:
    caller: {include: skills/assemblies.yaml#/inspect/caller}
    executor: {include: skills/assemblies.yaml#/inspect/executor}
  summarize:
    caller: {include: skills/assemblies.yaml#/summarize/caller}
    executor: {include: skills/assemblies.yaml#/summarize/executor}
instructions:
  ontology:
    - text: 'Базовая онтология: core.note@0.2.0 и шесть отношений core. Далее — явно подключённая сборка core и инструкции mock-alpha.'
    - include: pkg:core@0.2.0/extension.yaml#/instructions/ontology
    - file: instructions/ontology.md
  local:
    - include: instructions/context.yaml#/local
  entry:
    - include: extension.yaml#/instructions/ontology
    - text: 'Расширение: mock-alpha проверяет доставку инструкций на записи метки.'
    - include: instance:/instance.yaml#/instructions/identity
    - include: extension.yaml#/instructions/local
    - render: {data: 'instance:/state/state.yaml', template: templates/state.md}
  execute:
    - text: 'Выполни назначенную работу по следующей инструкции.'
    - include: instructions/context.yaml#/contract_input
    - include: instructions/context.yaml#/contract_output
    - file: skills/marker/SKILL.md
```

`packages/mock-alpha/skills/assemblies.yaml`

```yaml
prepare:
  input:
  - text: 'Вход: path — абсолютный путь временного файла; marker — назначенная метка.'
  output:
  - text: 'Выход: prepared — подготовленные входные данные {path, marker}.'
  caller:
  - include: '#/prepare/input'
  - include: '#/prepare/output'
  executor:
  - include: '#/prepare/input'
  - include: '#/prepare/output'
  - file: prepare/SKILL.md
inspect:
  input:
  - text: 'Вход: path — абсолютный путь временного файла; expected — ожидаемый текст.'
  output:
  - text: 'Выход: actual — прочитанный текст; matches — точное совпадение, boolean.'
  caller:
  - include: '#/inspect/input'
  - include: '#/inspect/output'
  executor:
  - include: '#/inspect/input'
  - include: '#/inspect/output'
  - file: inspect/SKILL.md
summarize:
  input:
  - text: 'Вход: result — сохранённый результат работы.'
  output:
  - text: 'Выход: summary — краткое резюме результата.'
  caller:
  - include: '#/summarize/input'
  - include: '#/summarize/output'
  executor:
  - include: '#/summarize/input'
  - include: '#/summarize/output'
  - file: summarize/SKILL.md
```

`packages/mock-alpha/instructions/context.yaml`

```yaml
contract_input:
  - text: 'Вход: path — абсолютный путь временного файла; marker — точный текст.'
contract_output:
  - text: 'Выход: path — проверенный путь; actual — прочитанный текст; verified — точное совпадение, boolean.'
card:
  - text: 'Навык marker.'
  - include: '#/contract_input'
  - include: '#/contract_output'
  - render:
      data: {work: 'instance:/state/state.yaml#/work', revision: 'instance:/state/state.yaml#/revision', instance: '$instance.id', session: '$session.id'}
      template: ../templates/assignment.md
local:
  - text: 'Навык marker: записать и проверить метку; вход {path, marker}; выход {path, actual, verified}. Доступны prepare — подготовить вход, inspect — проверить файл, summarize — кратко описать результат; процессы create-marker — создать метку и revise-marker — изменить метку.'
  - include: ../processes/create-marker.yaml#/instructions
  - render: {data: 'instance:/state/state.yaml', template: ../templates/plan.md}
  - render: {data: {instance: '$instance.id', session: '$session.id'}, template: ../templates/navigation.md}
```

`packages/mock-alpha/processes/create-marker.yaml`

```yaml
id: create-marker
binding: {work: 'instance:/state/state.yaml#/work', status: status}
skills: [marker, prepare, inspect, summarize]
instructions:
  - text: 'Процесс create-marker: ready → executing → done. В ready разрешён work.begin, в executing — work.finish после проверки; в done переходов нет.'
transitions:
  begin:
    from: ready
    to: executing
    operation: work.begin
    effects: {work.status: executing, revision: increment}
  finish:
    from: executing
    to: done
    operation: work.finish
    requires: 'argument.result.verified == true'
    effects:
      work.status: done
      work.step: checked
      work.result: argument.result
      roadmap.current: state.roadmap.next
      roadmap.next: null
      revision: increment
```

`packages/mock-alpha/processes/revise-marker.yaml`

```yaml
id: revise-marker
binding: {work: 'instance:/state/state.yaml#/work', status: status}
skills: [marker, prepare, inspect, summarize]
instructions:
  - text: 'Процесс revise-marker (изменение метки): ready → executing → done. В ready разрешён work.begin, в executing — work.finish после проверки; в done переходов нет.'
transitions:
  begin:
    from: ready
    to: executing
    operation: work.begin
    effects: {work.status: executing, revision: increment}
  finish:
    from: executing
    to: done
    operation: work.finish
    requires: 'argument.result.verified == true'
    effects:
      work.status: done
      work.step: checked
      work.result: argument.result
      roadmap.current: state.roadmap.next
      roadmap.next: null
      revision: increment
```

`packages/mock-alpha/ontology/definitions.yaml`

```yaml
types:
  mock-alpha.marker-record@0.1.0:
    description: Самостоятельная опубликованная запись назначенной метки.
    format: markdown-frontmatter
    instructions: [{file: '../instructions/ontology.md'}]
    schema:
      type: object
      additionalProperties: false
      required: [type, id, version, relations, path, marker]
      properties:
        type: {const: 'mock-alpha.marker-record@0.1.0'}
        id: {type: string, minLength: 1}
        version: {type: integer, minimum: 1}
        relations: {type: array, uniqueItems: true, items: {$ref: 'pkg:core@0.2.0/ontology/definitions.yaml#/schemas/relation'}}
        path: {type: string, pattern: '^/'}
        marker: {type: string, minLength: 1}
  mock-alpha.check-record@0.1.0:
    description: Самостоятельная опубликованная запись результата сравнения.
    format: markdown-frontmatter
    instructions: [{file: '../instructions/ontology.md'}]
    schema:
      type: object
      additionalProperties: false
      required: [type, id, version, relations, actual, expected, matches]
      properties:
        type: {const: 'mock-alpha.check-record@0.1.0'}
        id: {type: string, minLength: 1}
        version: {type: integer, minimum: 1}
        actual: {type: string}
        expected: {type: string, minLength: 1}
        matches: {type: boolean}
        relations:
          type: array
          uniqueItems: true
          items: {$ref: 'pkg:core@0.2.0/ontology/definitions.yaml#/schemas/relation'}
          contains:
            required: [relation]
            properties: {relation: {const: 'mock-alpha.checks@0.1.0'}}
          minContains: 1
          maxContains: 1
    constraints:
      boolean_equals: {field: matches, left: actual, right: expected}
relations:
  mock-alpha.checks@0.1.0:
    description: Проверка сравнивает содержимое с меткой конкретной записи.
    source_types: [mock-alpha.check-record@0.1.0]
    target_types: [mock-alpha.marker-record@0.1.0]
    constraints:
      same_id: false
      equal_fields: [{source: expected, target: marker}]
    instructions: [{file: '../instructions/ontology.md'}]
```

`alpha/instance.yaml`

```yaml
id: alpha
extension: mock-alpha@0.1.0
resources:
  state: state/state.yaml
  material_map: map.yaml
  layout: layout.md
  roadmap: state/state.yaml#/roadmap
context: {entry: 'pkg:mock-alpha@0.1.0/extension.yaml#/instructions/entry'}
instructions:
  identity:
    - file: project/project.md
    - file: project/style.md
```

`alpha/map.yaml`

```yaml
materials: []
```

</details>

Markdown-инструкции показаны кратко: в реальных ответах и отчёте подставляются полные тексты в порядке сборки. Каждый YAML-блок выше содержит отдельный файл целиком.

| Целевой Markdown / источник переработки | Смысл / выдержка |
|---|---|
| `core/instructions/ontology.md`; источник — [текущая онтология core](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology.yaml) и [materials.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/materials.md) | Общая заметка core.note, точные версии целей и шесть базовых отношений. Выбирай отношение по его смыслу; graph based_on — использованный источник, draft.based_on — контроль редакции. Предметные типы подключённых пакетов самостоятельны. |
| [core/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/SKILL.md) | Полная базовая инструкция bootstrap; содержание перечислено выше. |
| [core/skills/flowkit/references/materials.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/materials.md) | Точные версии материалов, направление отношений, публикация и служебный draft.based_on. |
| [core/skills/flowkit/references/runs.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/runs.md) | Задание, поиск инструкций, run, делегирование, revision и завершение. |
| [core/skills/flowkit/references/workspaces.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/workspaces.md) | Установка, экземпляры, состояние и планы, digest, диагностика. |
| `core/instructions/relations/based_on.md`; источник — [based_on.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/based_on.md) | Источник информации или решения, повлиявший на материал; указывается использованная версия. |
| `core/instructions/relations/part_of.md`; источник — [part_of.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/part_of.md) | Материал является составной частью цели. |
| `core/instructions/relations/requires.md`; источник — [requires.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/requires.md) | Цель необходима для применения, завершения или понимания материала. |
| `core/instructions/relations/refines.md`; источник — [refines.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/refines.md) | Уточнение положения цели с сохранением его смысла. |
| `core/instructions/relations/illustrates.md`; источник — [illustrates.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/illustrates.md) | Конкретный пример идеи, образца или поведения из цели. |
| `core/instructions/relations/about.md`; источник — [about.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/about.md) | Цель — основной предмет материала. |
| `packages/mock-alpha/instructions/ontology.md` | Два самостоятельных типа: marker-record с path/marker, check-record с actual/expected/matches; checks идёт от проверки к записи метки. expected равен marker цели, matches отражает точное сравнение; у проверки ровно один checks. Публикация явная. |
| `alpha/layout.md` | Постоянные тексты — project/, состояние и план — state/state.yaml, публикации — materials/ и map.yaml. Временные файлы автоматически материалами не становятся. |
| `alpha/project/project.md` | `Проект alpha: нейтральная проверка FlowKit. Работай только с назначенным временным файлом.` |
| `alpha/project/style.md` | `Стиль alpha: короткий русский ответ; результат, затем проверка.` |
| `packages/mock-alpha/skills/marker/SKILL.md` | `Запиши назначенный текст в назначенный файл без перевода строки, прочитай файл и сравни точное содержимое. При несовпадении не объявляй успех.` |
| `packages/mock-alpha/skills/prepare/SKILL.md` | `Проверь абсолютный путь и назначенную метку, подготовь их для записи. Не изменяй файл.` |
| `packages/mock-alpha/skills/inspect/SKILL.md` | `Прочитай назначенный файл и сравни его точное содержимое с ожидаемым текстом.` |
| `packages/mock-alpha/skills/summarize/SKILL.md` | `Кратко опиши сохранённый результат работы и выполненную проверку.` |
| `packages/mock-alpha/templates/assignment.md` | `Назначение {{work.id}}: path={{work.input.path}}, marker={{work.input.marker}}. Исполнение: flowkit instructions {{instance}} execute --session {{session}}. Начало: flowkit work begin {{instance}} {{work.id}} --revision {{revision}} --session {{session}}.` |
| `packages/mock-alpha/templates/navigation.md` | `Навигация: flowkit context {{instance}} --part local; flowkit context {{instance}} --part ontology; flowkit skill describe {{instance}} marker; flowkit operation work.begin; flowkit operation work.finish. Полная сборка входа: flowkit context {{instance}} --session {{session}}.` |
| `packages/mock-alpha/templates/plan.md` | `План: {{roadmap.current}} — записать {{work.input.marker}}; следующий пункт {{roadmap.next}}.` |
| `packages/mock-alpha/templates/state.md` | `Состояние: {{work.id}}, {{work.status}}; шаг {{work.step}}; план {{roadmap.current}}; результат {{work.result или «отсутствует»}}.` |

Все определения core и mock-alpha используют общий реестр, точные версии и механизм инструкций `text/file/include/render`. Core явно регистрирует навык flowkit в manifest и выбирает собственные вход и каталог; mock-alpha явно подключает только его онтологическую сборку. Отдельный пустой process core для регистрации навыка не нужен.

Схемы core.note, двух типов mock-alpha и отношения checks — проект общей новой модели. `schema` использует JSON Schema 2020-12; локальные `$ref` разрешаются внутри YAML, пакетные `$ref` — в явно подключённом точном снимке зависимости. Alpha повторно использует схему отношения core через такую ссылку. `relations[].relation` разрешается по точному runtime-ID отношения; неизвестный ID и конфликт определений — ошибка. Цель `{kind: note, id, version}` разрешается по точной версии в карте материалов, последняя версия не подставляется. Цель `{kind: instance, id}` разрешается через реестр экземпляров; версия заметки ей не приписывается. После разрешения цели проверяются `target_types` выбранного отношения: mock-alpha.checks допускает только note типа mock-alpha.marker-record@0.1.0, поэтому ссылка на экземпляр этот фильтр не проходит. `source_types`/`target_types`, `same_id`, `boolean_equals` и `equal_fields` относятся только к проектной декларации alpha. `boolean_equals` сравнивает actual и expected, `equal_fields` — expected проверки и marker её цели. Имена полей принадлежат пакету, не движку.

`core.based_on` означает использованный источник, который повлиял на материал; он не ограничен предыдущей версией того же ID. Служебное поле draft `based_on: N` для публикации новой версии — отдельный механизм контроля редакции, не графовое отношение. Пример целевого envelope: `{relation: core.based_on@0.2.0, target: {kind: note, id: source-note, version: 1}}`. Типы alpha не наследуются от core.note. В этом прогоне онтология доступна, но материалы не публикуются: временный файл и work.result остаются результатом работы.

`context.entry` явно выбирает авторскую сборку `entry`; `context.parts` адресует её доступные точечные части. Экземпляр ссылается на вход пакета, а `resources` связывает роли состояния, карты материалов, layout и дорожной карты с реальными файлами. Встроенный `roadmap` не требует отдельного файла. В `map.yaml` пока нет опубликованных материалов; `materials/` — объявленное место будущих публикаций, без несуществующего содержимого. Карта не индексирует служебные проектные тексты или временные файлы.

`binding.work` явно выбирает единственную работу этого примера, `binding.status` задаёт относительный путь `work.status`. Проверяется совпадение `work.process` с ID выбранного процесса, `work.id` с аргументом команды, revision со всем файлом состояния. `from/to` сравнивают/меняют объявленный status; пути эффектов разрешаются от корня состояния, `state` — снимок до перехода, `argument.result` — явно переданный аргумент, `increment` — увеличить revision на один. Переход атомарен; невыполненная предпосылка оставляет файл неизменным. Это декларации пакета, а не предметные имена, встроенные в движок.

`render.data` разрешает указанные ссылки в данные; `$instance.id` и `$session.id` обозначают выбранные аргументами экземпляр и сессию. Поэтому в `packages/mock-alpha/templates/assignment.md` нет имени `alpha`: оно появляется только в результате рендера. `--part ontology` и `--part local` разрешаются через явный `context.parts` пакета. `flowkit instructions alpha execute` адресует объявленную исполнительскую сборку; для остальных навыков исполнитель адресуется через `flowkit instructions pkg:mock-alpha@0.1.0 skills/assemblies.yaml#/ИМЯ/executor`, а caller — через `flowkit skill describe alpha ИМЯ`. Точечно доступны и инструкции второго процесса: `flowkit instructions pkg:mock-alpha@0.1.0 processes/revise-marker.yaml#/instructions`. Это проектные адреса целевой модели; имена файлов и ключей заданы пакетом. Вызов карточки разрешён при `ready` и получает полный снимок S0 для рендера. `packages/mock-alpha/processes/create-marker.yaml` задаёт состояния и эффекты именно пакета: названия `ready/executing/done` не являются встроенным процессом FlowKit. Строка плана рендерится из текущего `alpha/state/state.yaml` по шаблону `packages/mock-alpha/templates/plan.md`.

`alpha/project/project.md` и стиль статичны и не содержат текущей работы. Стиль обязателен, поскольку явно включён в `identity`; агент не решает, читать ли его. `execute` явно повторно включает общие авторские части `contract_input` и `contract_output` и добавляет тело навыка; фундаментальные и проектные части в неё не включены: ранее полученные инструкции остаются действующими. Это явный выбор сборки, а не скрытый кеш или дедупликация. Повторный запрос `entry` всегда вернёт её целиком.

## Полное состояние

`roadmap.items.mark` явно связывает пункт `mark` с работой `mark-1` и процессом `create-marker`; `next` соответствует ссылке следующего пункта. Пункт `stop` терминальный: при нём нет следующей работы и дальнейшая работа автоматически не создаётся. `work.step` — подсостояние предметной работы: `write` до проверки и `checked` после успешного finish. Сессия не хранится внутри этой предметной работы.

`S0` — всё исходное `alpha/state/state.yaml`:

```yaml
revision: 1
work:
  id: mark-1
  process: create-marker
  status: ready
  step: write
  input: {path: /tmp/flowkit-alpha-marker.md, marker: ALPHA}
  result: null
roadmap:
  current: mark
  next: stop
  items:
    mark: {kind: work, work: mark-1, process: create-marker, next: stop}
    stop: {kind: terminal}
```

`S1` — всё состояние после начала:

```yaml
revision: 2
work:
  id: mark-1
  process: create-marker
  status: executing
  step: write
  input: {path: /tmp/flowkit-alpha-marker.md, marker: ALPHA}
  result: null
roadmap:
  current: mark
  next: stop
  items:
    mark: {kind: work, work: mark-1, process: create-marker, next: stop}
    stop: {kind: terminal}
```

`S2` — всё итоговое состояние:

```yaml
revision: 3
work:
  id: mark-1
  process: create-marker
  status: done
  step: checked
  input: {path: /tmp/flowkit-alpha-marker.md, marker: ALPHA}
  result: {path: /tmp/flowkit-alpha-marker.md, actual: ALPHA, verified: true}
roadmap:
  current: stop
  next: null
  items:
    mark: {kind: work, work: mark-1, process: create-marker, next: stop}
    stop: {kind: terminal}
```

## Основная сессия: предлагаемые команды и состав ответов

```text
Агент s-main
	1. flowkit context alpha --session s-main
	2. flowkit skill describe alpha marker --session s-main
	3. flowkit instructions alpha execute --session s-main
	4. flowkit work begin alpha mark-1 --revision 1 --session s-main
	   Агент записывает и читает файл средствами среды; это не команда FlowKit.
	5. flowkit work finish alpha mark-1 --revision 2 --result '{path: /tmp/flowkit-alpha-marker.md, actual: ALPHA, verified: true}' --session s-main
	6. flowkit diagnostic report s-main --output /tmp/flowkit-alpha-session.md
```

У команд 1–4 нет дополнительных входных файлов; задание взято из полного S0.work.input. Вход команды 5 — result из её вызова. Ниже сокращено только представление ответов в сценарии. Инструмент должен вернуть полные тексты выбранных сборок, а диагностический отчёт — сохранить их целиком.

1. `context`: блоки в порядке `entry`: авторский ввод mock-alpha → общий ввод онтологии core → полный materials.md core → инструкция типа core.note → шесть полных relation-файлов core (based_on, part_of, requires, refines, illustrates, about) → инструкция онтологии alpha → описание расширения → project/style → local (каталог навыков, процесс, план, навигация) → рендер состояния. Ключевые данные: `mark-1`, `ready`, шаг `write`, план `mark`, результат отсутствует. Bootstrap не повторяется по явному составу сборки.
2. `skill describe`: карточка `marker` → contract_input → contract_output → рендер assignment. Вход `{path: /tmp/flowkit-alpha-marker.md, marker: ALPHA}`, выход `{path, actual, verified}`; начало с revision=1. Исполнительского тела навыка здесь нет.
3. `instructions execute`: авторский ввод → contract_input → contract_output → полный marker/SKILL.md. Агент знает вход и правило записи/проверки; работа ещё не начата.
4. `Работа mark-1 начата. revision=2.` Ответ включает вход и следующий вызов `work finish` с revision=2.
5. `Работа mark-1 завершена. revision=3.` Результат `{path: /tmp/flowkit-alpha-marker.md, actual: ALPHA, verified: true}`, план `stop`.
6. `Отчёт сохранён: /tmp/flowkit-alpha-session.md.`

Итоговый ответ агента человеку: `Метка ALPHA записана в /tmp/flowkit-alpha-marker.md. Проверка: точное совпадение. Работа mark-1 завершена. Отчёт: /tmp/flowkit-alpha-session.md.`

## Диагностический отчёт и проверка

Markdown создаётся только командой 6, во временном файле. Он покрывает команды 1–5 до генерации, без рекурсивного включения своего Markdown. Полные требования источников заданы в [рабочем задании](../../../work/proposals/instruction-model/task.md), раздел «Отчёт по явному запросу и исторические данные».

Ожидается дерево одной сессии и пяти команд с буквальными TAB-отступами, все входы/выходы выше, дерево `entry → ontology (авторский ввод mock-alpha → core ontology (общий ввод, materials, core.note, шесть relations) → alpha ontology)/identity/local (process/plan/navigation)/state-render`, `card → contract_input/contract_output/assignment` и `execute → contract_input/contract_output/SKILL.md`. У каждой команды размещён полный снимок ПОСЛЕ неё: 1–3 — S0, 4 — S1, 5 — S2; в настоящем отчёте содержимое YAML подставляется целиком, без ссылок S0/S1/S2, без «до» и diff. Для каждого источника приводятся сохранённый фактический текст, прямая кликабельная ссылка на реально существующий источник и отдельная буквальная строка пути; настоящие оригиналы core уже связаны выше; для будущих файлов обоих пакетов такие ссылки появятся после создания целевой фикстуры, вымышленные ссылки запрещены. Bootstrap хранится отдельной записью с полной цепочкой явно выбранной сборки core, полным загруженным текстом и фактическим путём целевого установленного SKILL; существующий SKILL связан выше как источник переработки. Рендер сохраняет шаблон и полный снимок данных. Внешнее действие агента отражается только как переданный результат команды 5, без вымышленного журнала shell.

Проверка сценария: порядок и тексты инструкций совпадают; вход/выход карточки и исполнительской сборки согласованы; базовый контекст не пропущен скрыто; процесс проходит ready → executing → done, план переходит к stop; содержимое временного файла точно ALPHA; итоговое состояние целиком S2. Сессия одна, подагентов нет; предметный результат и диагностический отчёт находятся в разных временных файлах. Повторный полный вход и точечная навигация доступны явно; их исполнение проверяется отдельным сценарием.
