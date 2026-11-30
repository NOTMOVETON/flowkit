---
type: core.note@0.1.5
id: 1ddd7bb5-28aa-40f5-8404-d45c0e3a682c
relations: []
version: 7
---

# Сценарий 1. Основной агент выполняет работу в mock-alpha

Статус: предложение для последовательного ревью. core@0.1.5 показан как настоящий существующий пакет; mock-alpha, его обвязка и команды — проект новой модели, реализация ещё не начата. YAML приведены целиком, Markdown-инструкции — кратко с источниками. mock-beta и подагент относятся к следующим сценариям; здесь проверяется запись метки.

При реализации потребуется адаптировать базовые инструкции и конфигурацию существующего core к новой модели и выпустить новую версию.

## Запрос и исходная ситуация

Человек: «В экземпляре alpha (mock-alpha) выполни следующий пункт плана: запиши метку ALPHA в /tmp/flowkit-alpha-marker.md, прочитай файл и проверь точное совпадение. Сохрани результат работы. Затем создай диагностический отчёт этой сессии».

Агент выбирает `s-main` ключом сессии этого прогона и входит в уже существующий экземпляр `alpha`, установленный из `mock-alpha@0.1.0`. Истории чтения у агента нет. Состояние проекта уже есть: пункт `mark` ожидает выполнения. Агент выполняет всю работу сам средствами своей среды; FlowKit выдаёт инструкции и фиксирует сообщённый результат, но не создаёт агентов и не наблюдает shell.

До первой команды среда должна полностью загрузить базовую инструкцию из существующего [core/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/SKILL.md). В сценарии даём только содержание: выбор экземпляра и навыка, передача задания, run и делегирование, revision/digest, состояние и планы, чтение и публикация материалов, установка и диагностика. В рабочей сессии и диагностической записи сохраняется полный фактически загруженный текст и его исходный путь, а не это резюме.

Сборка `entry` явно не включает bootstrap; отсутствие повтора не зависит от истории чтения.

## Существующий пакет core@0.1.5

Прямой источник: `/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/`; корневой manifest — [core/extension.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/extension.yaml). Ниже — все текущие файлы существующего пакета; установленная копия сохраняет provenance этой папки.

```text
core/
├── extension.yaml
├── ontology.yaml
├── process.yaml
├── relations/
│   ├── about.md
│   ├── based_on.md
│   ├── illustrates.md
│   ├── part_of.md
│   ├── refines.md
│   └── requires.md
└── skills/
    └── flowkit/
        ├── SKILL.md
        └── references/
            ├── materials.md
            ├── runs.md
            └── workspaces.md
```

- Manifest `extension.yaml` задаёт ID и версию пакета, пути к процессу и онтологии.
- [process.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/process.yaml) объявляет навык `flowkit` и путь к его инструкции.
- [ontology.yaml](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/ontology.yaml) объявляет `core.note` и шесть отношений.
- `relations/` содержит Markdown-инструкции шести отношений; краткое содержание и ссылки на каждый оригинал приведены в таблице инструкций ниже.
- `skills/` содержит базовую инструкцию [flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/SKILL.md).
- `skills/flowkit/references/` содержит подробные инструкции по материалам, прогонам и рабочим пространствам; краткое содержание и прямые ссылки приведены в той же таблице.

<details>
<summary>Системные описания существующего core@0.1.5 целиком</summary>

`flowkit/bundled/core/extension.yaml (оригинал core@0.1.5)`

```yaml
format_version: 1
id: core
version: 0.1.5
process: process.yaml
material_types: ontology.yaml
```

`flowkit/bundled/core/process.yaml (оригинал core@0.1.5)`

```yaml
skills: [flowkit]
flowkit:
  instructions: skills/flowkit/SKILL.md
```

`flowkit/bundled/core/ontology.yaml (оригинал core@0.1.5)`

```yaml
types:
  core.note:
    description: A general-purpose note with content and links to related materials.

relations:
  core.based_on:
    description: relations/based_on.md
  core.part_of:
    description: relations/part_of.md
  core.requires:
    description: relations/requires.md
  core.refines:
    description: relations/refines.md
  core.illustrates:
    description: relations/illustrates.md
  core.about:
    description: relations/about.md
```

</details>

## Предлагаемая фикстура

Предусловие прогона: core и mock-alpha установлены, экземпляр alpha зарегистрирован с готовым состоянием. Дерево ниже задаёт файлы mock-alpha и экземпляра. Ключ в `processes` — авторский ID процесса, значение — путь к его описанию. `roadmap.current=mark` — пункт плана, `work.process=create-marker` — процесс его выполнения. Пакет содержит четыре доступных навыка и два процесса; в этом прогоне используется `create-marker` через `marker`. Для инструкций, шаблонов и текстовых результатов используется `.md`, для системных описаний и структурированных данных — `.yaml`.

Зависимость mock-alpha — `core@0.1.5`. Исходная регистрация: `core@0.1.5 → installed core (source: flowkit/bundled/core/extension.yaml)`, `mock-alpha@0.1.0 → fixture/packages/mock-alpha/extension.yaml`, `alpha → fixture/alpha/instance.yaml`.

`pkg:core@0.1.5/` адресует точный снимок core, `instance:/` — выбранный экземпляр. Относительные ссылки разрешаются относительно содержащего YAML. Markdown-ссылки на core ведут на существующие оригиналы. Расположение файлов задаётся явными ссылками.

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
dependencies: [core@0.1.5]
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
    - text: 'Базовая онтология: core.note@0.1.5 и шесть отношений существующего core. Ниже — их реальные инструкции; этот ввод принадлежит mock-alpha.'
    - file: pkg:core@0.1.5/skills/flowkit/references/materials.md
    - file: pkg:core@0.1.5/relations/based_on.md
    - file: pkg:core@0.1.5/relations/part_of.md
    - file: pkg:core@0.1.5/relations/requires.md
    - file: pkg:core@0.1.5/relations/refines.md
    - file: pkg:core@0.1.5/relations/illustrates.md
    - file: pkg:core@0.1.5/relations/about.md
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
schemas:
  material_ref:
    type: object
    additionalProperties: false
    required: [kind, id, version]
    properties:
      kind: {const: note}
      id: {type: string, minLength: 1}
      version: {type: integer, minimum: 1}
  relation:
    type: object
    additionalProperties: false
    required: [relation, target]
    properties:
      relation: {type: string, minLength: 1}
      target: {$ref: '#/schemas/material_ref'}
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
        relations: {type: array, uniqueItems: true, items: {$ref: '#/schemas/relation'}}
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
          items: {$ref: '#/schemas/relation'}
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

| Источник | Смысл / выдержка |
|---|---|
| [core/skills/flowkit/SKILL.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/SKILL.md) | Полная базовая инструкция bootstrap; содержание перечислено выше. |
| [core/skills/flowkit/references/materials.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/materials.md) | Точные версии материалов, направление отношений, публикация и служебный draft.based_on. |
| [core/skills/flowkit/references/runs.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/runs.md) | Задание, поиск инструкций, run, делегирование, revision и завершение. |
| [core/skills/flowkit/references/workspaces.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/skills/flowkit/references/workspaces.md) | Установка, экземпляры, состояние и планы, digest, диагностика. |
| [core/relations/based_on.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/based_on.md) | Источник информации или решения, повлиявший на материал; указывается использованная версия. |
| [core/relations/part_of.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/part_of.md) | Материал является составной частью цели. |
| [core/relations/requires.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/requires.md) | Цель необходима для применения, завершения или понимания материала. |
| [core/relations/refines.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/refines.md) | Уточнение положения цели с сохранением его смысла. |
| [core/relations/illustrates.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/illustrates.md) | Конкретный пример идеи, образца или поведения из цели. |
| [core/relations/about.md](/home/dmitriy/study/experimental/flowkit/flowkit/bundled/core/relations/about.md) | Цель — основной предмет материала. |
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

В реальном `core/ontology.yaml` ID определений не содержат версию; установленный пакет даёт runtime-ID `core.note@0.1.5` и отношения `core.NAME@0.1.5`. core.note — общий тип без специальных attributes или схемы из этого примера. Core не объявляет ограничений типов концов своих шести отношений. Его `process.yaml` объявляет навык `flowkit`, а не вымышленный каталог инструкций онтологии. Проектная сборка mock-alpha читает существующие Markdown-файлы core явно; новых полей в manifest/process/ontology текущего core здесь нет.

Схемы двух типов mock-alpha и отношения checks — проект новой модели, не описание core. `schema` использует JSON Schema 2020-12; локальные `$ref` разрешаются внутри YAML. `relations[].relation` разрешается по точному runtime-ID отношения, `target` содержит `{kind: note, id, version}`; неизвестный ID и конфликт определений — ошибка. Точная цель разрешается по `(kind, id, version)`, последняя версия не подставляется. `source_types`/`target_types`, `same_id`, `boolean_equals` и `equal_fields` относятся только к проектной декларации alpha. `boolean_equals` сравнивает actual и expected, `equal_fields` — expected проверки и marker её цели. Имена полей принадлежат пакету, не движку.

`core.based_on` означает использованный источник, который повлиял на материал; он не ограничен предыдущей версией того же ID. Служебное поле draft `based_on: N` для публикации новой версии — отдельный механизм контроля редакции, не графовое отношение. Пример существующего envelope: `{relation: core.based_on@0.1.5, target: {kind: note, id: source-note, version: 1}}`. Типы alpha не наследуются от core.note. В этом прогоне онтология доступна, но материалы не публикуются: временный файл и work.result остаются результатом работы.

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

1. `context`: блоки в порядке `entry`: авторский ввод mock-alpha → полный materials.md core → шесть полных relation-файлов core (based_on, part_of, requires, refines, illustrates, about) → инструкция онтологии alpha → описание расширения → project/style → local (каталог навыков, процесс, план, навигация) → рендер состояния. Ключевые данные: `mark-1`, `ready`, шаг `write`, план `mark`, результат отсутствует. Bootstrap не повторяется по явному составу сборки.
2. `skill describe`: карточка `marker` → contract_input → contract_output → рендер assignment. Вход `{path: /tmp/flowkit-alpha-marker.md, marker: ALPHA}`, выход `{path, actual, verified}`; начало с revision=1. Исполнительского тела навыка здесь нет.
3. `instructions execute`: авторский ввод → contract_input → contract_output → полный marker/SKILL.md. Агент знает вход и правило записи/проверки; работа ещё не начата.
4. `Работа mark-1 начата. revision=2.` Ответ включает вход и следующий вызов `work finish` с revision=2.
5. `Работа mark-1 завершена. revision=3.` Результат `{path: /tmp/flowkit-alpha-marker.md, actual: ALPHA, verified: true}`, план `stop`.
6. `Отчёт сохранён: /tmp/flowkit-alpha-session.md.`

Итоговый ответ агента человеку: `Метка ALPHA записана в /tmp/flowkit-alpha-marker.md. Проверка: точное совпадение. Работа mark-1 завершена. Отчёт: /tmp/flowkit-alpha-session.md.`

## Диагностический отчёт и проверка

Markdown создаётся только командой 6, во временном файле. Он покрывает команды 1–5 до генерации, без рекурсивного включения своего Markdown. Полные требования источников заданы в [рабочем задании](../../../work/proposals/instruction-model/task.md), раздел «Отчёт по явному запросу и исторические данные».

Ожидается дерево одной сессии и пяти команд с буквальными TAB-отступами, все входы/выходы выше, дерево `entry → ontology (авторский ввод mock-alpha, core materials, шесть core relations, alpha ontology)/identity/local (process/plan/navigation)/state-render`, `card → contract_input/contract_output/assignment` и `execute → contract_input/contract_output/SKILL.md`. У каждой команды размещён полный снимок ПОСЛЕ неё: 1–3 — S0, 4 — S1, 5 — S2; в настоящем отчёте содержимое YAML подставляется целиком, без ссылок S0/S1/S2, без «до» и diff. Для каждого источника приводятся сохранённый фактический текст, прямая кликабельная ссылка на реально существующий источник и отдельная буквальная строка пути; настоящие оригиналы core уже связаны выше; для будущих mock-файлов такие ссылки появятся после создания фикстуры, вымышленные ссылки запрещены. Bootstrap хранится отдельной записью с полным загруженным текстом и путём существующего core SKILL. Рендер сохраняет шаблон и полный снимок данных. Внешнее действие агента отражается только как переданный результат команды 5, без вымышленного журнала shell.

Проверка сценария: порядок и тексты инструкций совпадают; вход/выход карточки и исполнительской сборки согласованы; базовый контекст не пропущен скрыто; процесс проходит ready → executing → done, план переходит к stop; содержимое временного файла точно ALPHA; итоговое состояние целиком S2. Сессия одна, подагентов нет; предметный результат и диагностический отчёт находятся в разных временных файлах. Повторный полный вход и точечная навигация доступны явно; их исполнение проверяется отдельным сценарием.
