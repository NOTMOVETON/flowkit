---
type: core.note@0.1.5
id: 1ddd7bb5-28aa-40f5-8404-d45c0e3a682c
relations: []
version: 5
---

# Сценарий 1. Основной агент выполняет работу в mock-alpha

Статус: предложение для последовательного ревью. Команды, имена полей и синтаксис сборки ниже — целевая модель, а не возможности действующего CLI. Файлы фикстуры пока не созданы. Здесь полностью описаны файлы пакетов и готового экземпляра, необходимые объявленным возможностям этого сценария; mock-beta и подагент относятся к следующим сценариям. Пакеты, онтология, обвязка и состояния настоящие по структуре целевой модели; mock — только простое полезное действие с меткой. Наличие каталога не означает, что весь каталог обязан исполняться в одном прогоне.

## Запрос и исходная ситуация

Человек: «В экземпляре alpha (mock-alpha) выполни следующий пункт плана: запиши метку ALPHA в /tmp/flowkit-alpha-marker.md, прочитай файл и проверь точное совпадение. Сохрани результат работы. Затем создай диагностический отчёт этой сессии».

Агент выбирает `s-main` ключом сессии этого прогона и входит в уже существующий экземпляр `alpha`, установленный из `mock-alpha@0.1.0`. Истории чтения у агента нет. Состояние проекта уже есть: пункт `mark` ожидает выполнения. Агент выполняет всю работу сам средствами своей среды; FlowKit выдаёт инструкции и фиксирует сообщённый результат, но не создаёт агентов и не наблюдает shell.

До первой команды среда загрузила `fixture/AGENTS.md`. Его точный текст для этого сценария:

```text
FlowKit выдаёт инструкции и сохраняет состояние работы. Вход: flowkit context INSTANCE --session SESSION. Точечный контекст: flowkit context INSTANCE --part PART; карточка вызова навыка: flowkit skill describe INSTANCE SKILL; объявленная сборка: flowkit instructions INSTANCE ASSEMBLY. Повторный явный запрос возвращает инструкции целиком.
Подробности операции: flowkit operation NAME. Для чтения состояния и подсостояний используй state.read, для их согласованного изменения — state.update; work.begin и work.finish применяют объявленные переходы процесса. Перед изменением используй revision из последнего ответа; если операция требует digest, передай его из прочитанного источника. При конфликте перечитай данные и согласуй изменение, не подменяй revision/digest вслепую. Предметные действия выполняй средствами своей среды.
Публикация материала — material.publish: запроси описание, используй объявленные тип и отношения, укажи точные версии целей и следуй layout/map экземпляра. Обычный временный файл автоматически материалом не становится. Пакеты устанавливай по package.install, экземпляры настраивай по instance.configure; после правки конфигурации проверяй через instance.validate. Сначала прочитай описание соответствующей операции.
Диагностический Markdown создавай явной командой; автоматически его не обновляй. Имена операций в этой инструкции относятся к проектной целевой модели; их поддержка текущим CLI здесь не заявлена.
```

Сборка `entry` явно не включает этот bootstrap; отсутствие повтора не зависит от истории чтения. Полную фундаментальную инструкцию всегда можно запросить командой `flowkit instructions pkg:foundation@0.1.0 tool`. Полный текст `packages/foundation/instructions/tool.md` совпадает с приведённым bootstrap из `fixture/AGENTS.md`: источники разные, содержимое одинаковое. В реальной проверке текст загрузки и источник фиксируются отдельно от команд FlowKit.

## Предлагаемая фикстура

Установка пакетов и регистрация экземпляра выполнены до начала сессии; здесь задан их полный результат. mock-alpha — устанавливаемый пакет, а готовый экземпляр описан полностью. Автогенератор экземпляров и создание новой работы в этом сценарии не используются и не обещаны; дерево ниже — точные исходные файлы готовой установки. Ключ в `processes` — авторский ID процесса, значение — путь к его описанию. `roadmap.current=mark` — пункт плана, а `work.process=create-marker` — процесс его выполнения. Теперь пакет содержит четыре доступных навыка и два процесса; ниже показан один полный прогон `create-marker` через `marker`. Доступные навыки не задают автоматически выполняемую последовательность; `revise-marker` в этой работе не запускается. Для инструкций, шаблонов и текстовых результатов используется `.md`, для системных описаний и структурированных данных — `.yaml`.

Исходная регистрация установки задана целиком: `foundation@0.1.0 → fixture/packages/foundation/extension.yaml`, `mock-alpha@0.1.0 → fixture/packages/mock-alpha/extension.yaml`, `alpha → fixture/alpha/instance.yaml`. Это готовые записи реестра установки до сессии, а не результат команд основного прогона.

Все пути ниже буквальные, без ссылок на ещё несуществующие файлы. `pkg:foundation@0.1.0/` адресует точную установленную версию пакета; `instance:/` — экземпляр, выбранный командой, без его имени в переиспользуемом пакете. Относительные ссылки разрешаются относительно содержащего YAML. Папки группируют процессы, сборки инструкций, навыки и шаблоны этого примера; в экземпляре отдельно лежат проектные тексты и состояние. Это удобная внутренняя структура фикстуры, а не обязательный layout: расположение задаётся явными ссылками.

```text
fixture/
├── AGENTS.md
├── packages/
│   ├── foundation/
│   │   ├── extension.yaml
│   │   ├── instructions/
│   │   │   ├── tool.md
│   │   │   ├── ontology.md
│   │   │   └── material.md
│   │   └── ontology/definitions.yaml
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
<summary>Системные описания пакетов и экземпляра</summary>

```yaml
# packages/foundation/extension.yaml
id: foundation
version: 0.1.0
description: Базовые материалы, их связи и инструкции работы с FlowKit.
ontology: ontology/definitions.yaml
instructions:
  tool:
    - file: instructions/tool.md
  material:
    - file: instructions/material.md
  ontology:
    - file: instructions/ontology.md
    - include: extension.yaml#/instructions/material
# packages/mock-alpha/extension.yaml
id: mock-alpha
version: 0.1.0
dependencies: [foundation@0.1.0]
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
    - include: pkg:foundation@0.1.0/extension.yaml#/instructions/ontology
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
# packages/mock-alpha/skills/assemblies.yaml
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
# packages/mock-alpha/instructions/context.yaml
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
# packages/mock-alpha/processes/create-marker.yaml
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
# packages/mock-alpha/processes/revise-marker.yaml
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
# packages/foundation/ontology/definitions.yaml
schemas:
  material_ref:
    type: object
    additionalProperties: false
    required: [id, version]
    properties:
      id: {type: string, minLength: 1}
      version: {type: integer, minimum: 1}
  relation:
    type: object
    additionalProperties: false
    required: [type, target]
    properties:
      type: {type: string, minLength: 1}
      target: {$ref: '#/schemas/material_ref'}
types:
  foundation.note@0.1.0:
    description: Самостоятельный текстовый материал с ID и версией.
    format: markdown-frontmatter
    instructions:
      - include: pkg:foundation@0.1.0/extension.yaml#/instructions/material
    schema:
      type: object
      additionalProperties: false
      required: [type, id, version, relations]
      properties:
        type: {const: 'foundation.note@0.1.0'}
        id: {type: string, minLength: 1}
        version: {type: integer, minimum: 1}
        relations:
          type: array
          uniqueItems: true
          items: {$ref: '#/schemas/relation'}
relations:
  foundation.based_on@0.1.0:
    description: Новая версия материала основана на прочитанной предыдущей.
    source_types: any_registered
    target_types: any_registered
    constraints: {same_type: true, same_id: true, version_order: target_lt_source}
    instructions:
      - include: pkg:foundation@0.1.0/extension.yaml#/instructions/material
  foundation.references@0.1.0:
    description: Материал ссылается на конкретную версию другого материала.
    source_types: any_registered
    target_types: any_registered
    constraints: {same_id: false}
    instructions:
      - include: pkg:foundation@0.1.0/extension.yaml#/instructions/material
# packages/mock-alpha/ontology/definitions.yaml
schemas:
  material_ref:
    type: object
    additionalProperties: false
    required: [id, version]
    properties:
      id: {type: string, minLength: 1}
      version: {type: integer, minimum: 1}
  relation:
    type: object
    additionalProperties: false
    required: [type, target]
    properties:
      type: {type: string, minLength: 1}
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
            properties: {type: {const: 'mock-alpha.checks@0.1.0'}}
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
# alpha/instance.yaml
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
# alpha/map.yaml
materials: []
```

</details>

Точные короткие тексты остальных источников:

| Источник | Полный текст |
|---|---|
| `packages/foundation/instructions/tool.md` | Полный текст bootstrap из `fixture/AGENTS.md`, приведённый выше. |
| `packages/foundation/instructions/ontology.md` | `Основа: foundation.note@0.1.0 — текстовый материал с постоянным ID, целочисленной версией и явными связями. Машиночитаемые определения загружаются из pkg:foundation@0.1.0/ontology/definitions.yaml: реестр types задаёт тип материала, relations — допустимые отношения. foundation.based_on@0.1.0 связывает новую версию с предыдущей; foundation.references@0.1.0 связывает разные материалы. Указывай точную версию определения и точную версию каждой цели.` |
| `packages/foundation/instructions/material.md` | `Материал foundation.note@0.1.0 хранится как Markdown с YAML-frontmatter type, id, version, relations; тело содержит сам текст. ID сохраняется между версиями; version — положительное целое число. Пустой список relations допустим для нового материала.`<br>`Для новой версии сохрани ID, увеличь version и добавь отношение foundation.based_on@0.1.0 к точной прочитанной предыдущей версии этого ID. Для ссылки на другой материал используй foundation.references@0.1.0 и его точные id/version. Формат элемента relations: {type: ID_ОТНОШЕНИЯ_С_ВЕРСИЕЙ, target: {id: ID_МАТЕРИАЛА, version: ЧИСЛО}}.`<br>`Валидация подтверждает поля, типы значений, допустимые отношения и разрешимость точных целей; она не доказывает, что агент прочитал цель или что текст результата истинен.` |
| `packages/mock-alpha/instructions/ontology.md` | `Онтология alpha: mock-alpha.marker-record@0.1.0 хранит path и назначенную marker; mock-alpha.check-record@0.1.0 хранит actual, expected и matches. Оба — Markdown с frontmatter type, id, version, relations и указанными полями. Связь mock-alpha.checks@0.1.0 идёт от проверки к точной версии записи метки; expected совпадает с её marker, matches равен результату точного сравнения actual и expected. Это самостоятельные типы без наследования foundation.note. Новая запись получает новый ID и version=1; для новой версии сохрани ID, увеличь version и укажи foundation.based_on@0.1.0 на прочитанную предыдущую версию. У check-record ровно одна связь alpha.checks; другие зарегистрированные связи допустимы при выполнении их ограничений. Рабочий result в состоянии и обычный временный Markdown не публикуются автоматически.` |
| `alpha/layout.md` | `Проектные постоянные тексты: project/. Рабочее состояние и встроенный план: state/state.yaml. Опубликованные материалы: materials/, регистрация точных ID/версий/путей: map.yaml. Временные предметные и диагностические файлы из задания остаются по заданным абсолютным путям и не попадают в карту автоматически. Для явной публикации сначала запроси операцию material.publish; она проверяет тип, отношения и карту. В этом прогоне публикации нет: результат хранится в work.result.` |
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

Обе онтологии полностью машиночитаемы. `schema` использует JSON Schema 2020-12; локальные `$ref` разрешаются внутри содержащего YAML. `types` и `relations` — объединённые реестры точных ID определений всех установленных зависимостей и самого пакета; неизвестный ID или конфликт двух различных определений одного точного ID — ошибка. Строка `relation.type` обязательно разрешается в этом реестре, даже если её структурная схема допускает любую непустую строку. `any_registered` допускает любой зарегистрированный тип материала, `same_type: true` требует равенства точных ID типов концов; `source_types`/`target_types` ограничивают типы концов отношения, `same_id` требует равных или разных ID по значению boolean, `version_order: target_lt_source` — меньшей версии цели. Каждая цель разрешается по паре `(id, version)`; подстановка последней версии запрещена. Foundation — библиотечный пакет: процессы, навыки и экземпляр ему не нужны. Схемы alpha проверяют frontmatter, инструкции объясняют применение; данные из текущего временного файла не превращаются в материал только от совпадения полей. `boolean_equals` проверяет, что boolean-поле равно результату точного сравнения двух полей того же frontmatter; `equal_fields` сравнивает названные поля концов отношения. Ссылки разрешаются по точным ID/версиям карты; отсутствующая цель или неверный тип — ошибка. Это проектные декларации универсальной проверки; смысл `marker`/`expected` дан пакетом, в движке таких имён нет. В этом прогоне каталог доступен, но новые материалы не публикуются.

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

## Основная сессия: команды и полные ожидаемые ответы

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

У команд 1–4 нет текстовых входов или входных файлов помимо аргументов выше; фактическое задание взято из `S0.work.input`. Вход команды 5 — точный `result` из её вызова. Ниже заданы все ответы; ссылки на блоки означают подстановку полного текста, а не сокращённый ответ инструмента.

1. Полный текст ответа первой команды; строки разделены переводом строки, соответствуют порядку сборки `entry`:

```text
Основа: foundation.note@0.1.0 — текстовый материал с постоянным ID, целочисленной версией и явными связями. Машиночитаемые определения загружаются из pkg:foundation@0.1.0/ontology/definitions.yaml: реестр types задаёт тип материала, relations — допустимые отношения. foundation.based_on@0.1.0 связывает новую версию с предыдущей; foundation.references@0.1.0 связывает разные материалы. Указывай точную версию определения и точную версию каждой цели.
Материал foundation.note@0.1.0 хранится как Markdown с YAML-frontmatter type, id, version, relations; тело содержит сам текст. ID сохраняется между версиями; version — положительное целое число. Пустой список relations допустим для нового материала.
Для новой версии сохрани ID, увеличь version и добавь отношение foundation.based_on@0.1.0 к точной прочитанной предыдущей версии этого ID. Для ссылки на другой материал используй foundation.references@0.1.0 и его точные id/version. Формат элемента relations: {type: ID_ОТНОШЕНИЯ_С_ВЕРСИЕЙ, target: {id: ID_МАТЕРИАЛА, version: ЧИСЛО}}.
Валидация подтверждает поля, типы значений, допустимые отношения и разрешимость точных целей; она не доказывает, что агент прочитал цель или что текст результата истинен.
Онтология alpha: mock-alpha.marker-record@0.1.0 хранит path и назначенную marker; mock-alpha.check-record@0.1.0 хранит actual, expected и matches. Оба — Markdown с frontmatter type, id, version, relations и указанными полями. Связь mock-alpha.checks@0.1.0 идёт от проверки к точной версии записи метки; expected совпадает с её marker, matches равен результату точного сравнения actual и expected. Это самостоятельные типы без наследования foundation.note. Новая запись получает новый ID и version=1; для новой версии сохрани ID, увеличь version и укажи foundation.based_on@0.1.0 на прочитанную предыдущую версию. У check-record ровно одна связь alpha.checks; другие зарегистрированные связи допустимы при выполнении их ограничений. Рабочий result в состоянии и обычный временный Markdown не публикуются автоматически.
Расширение: mock-alpha проверяет доставку инструкций на записи метки.
Проект alpha: нейтральная проверка FlowKit. Работай только с назначенным временным файлом.
Стиль alpha: короткий русский ответ; результат, затем проверка.
Навык marker: записать и проверить метку; вход {path, marker}; выход {path, actual, verified}. Доступны prepare — подготовить вход, inspect — проверить файл, summarize — кратко описать результат; процессы create-marker — создать метку и revise-marker — изменить метку.
Процесс create-marker: ready → executing → done. В ready разрешён work.begin, в executing — work.finish после проверки; в done переходов нет.
План: mark — записать ALPHA; следующий пункт stop.
Навигация: flowkit context alpha --part local; flowkit context alpha --part ontology; flowkit skill describe alpha marker; flowkit operation work.begin; flowkit operation work.finish. Полная сборка входа: flowkit context alpha --session s-main.
Состояние: mark-1, ready; шаг write; план mark; результат отсутствует.
```

2. Четыре строки, полученные сборкой `card` (исполнительское тело `SKILL.md` не включено):

```text
Навык marker.
Вход: path — абсолютный путь временного файла; marker — точный текст.
Выход: path — проверенный путь; actual — прочитанный текст; verified — точное совпадение, boolean.
Назначение mark-1: path=/tmp/flowkit-alpha-marker.md, marker=ALPHA. Исполнение: flowkit instructions alpha execute --session s-main. Начало: flowkit work begin alpha mark-1 --revision 1 --session s-main.
```

3. Четыре строки: точный `text` из `execute`, полный текст `contract_input`, полный текст `contract_output`, затем весь `packages/mock-alpha/skills/marker/SKILL.md` из таблицы. Все четыре строки приведены дословно в источниках выше. Контракт задаёт обвязка, а тело навыка описывает предметное действие. После чтения агент знает исполнительскую инструкцию и вход, но работа ещё не начата.
4. `Работа mark-1 начата. revision=2. Вход: path=/tmp/flowkit-alpha-marker.md, marker=ALPHA. После проверки: flowkit work finish alpha mark-1 --revision 2 --result RESULT --session s-main.`
5. `Работа mark-1 завершена. revision=3. Результат: path=/tmp/flowkit-alpha-marker.md, actual=ALPHA, verified=true. План: stop.`
6. `Отчёт сохранён: /tmp/flowkit-alpha-session.md.`

Итоговый ответ агента человеку: `Метка ALPHA записана в /tmp/flowkit-alpha-marker.md. Проверка: точное совпадение. Работа mark-1 завершена. Отчёт: /tmp/flowkit-alpha-session.md.`

## Диагностический отчёт и проверка

Markdown создаётся только командой 6, во временном файле. Он покрывает команды 1–5 до генерации, без рекурсивного включения своего Markdown. Полные требования источников заданы в [рабочем задании](../../../work/proposals/instruction-model/task.md), раздел «Отчёт по явному запросу и исторические данные».

Ожидается дерево одной сессии и пяти команд с буквальными TAB-отступами, все входы/выходы выше, дерево `entry → ontology (foundation ontology/material, alpha ontology)/identity/local (process/plan/navigation)/state-render`, `card → contract_input/contract_output/assignment` и `execute → contract_input/contract_output/SKILL.md`. У каждой команды размещён полный снимок ПОСЛЕ неё: 1–3 — S0, 4 — S1, 5 — S2; в настоящем отчёте содержимое YAML подставляется целиком, без ссылок S0/S1/S2, без «до» и diff. Для каждого источника приводятся сохранённый фактический текст, прямая кликабельная ссылка на реально существующий источник и отдельная буквальная строка пути; здесь таких ссылок нет, поскольку фикстура ещё не создана. Рендер сохраняет шаблон и полный снимок данных. Внешнее действие агента отражается только как переданный результат команды 5, без вымышленного журнала shell.

Проверка сценария: порядок и тексты инструкций совпадают; вход/выход карточки и исполнительской сборки согласованы; базовый контекст не пропущен скрыто; процесс проходит ready → executing → done, план переходит к stop; содержимое временного файла точно ALPHA; итоговое состояние целиком S2. Сессия одна, подагентов нет; предметный результат и диагностический отчёт находятся в разных временных файлах. Повторный полный вход и точечная навигация доступны явно; их исполнение проверяется отдельным сценарием.
