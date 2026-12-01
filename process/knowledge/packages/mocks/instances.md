---
id: 6676172a-bc44-5711-b935-1fcbc27a79c6
version: 4
type: core.note@0.1.5
relations:
- relation: core.part_of@0.1.5
  target:
    kind: note
    id: 75944aaa-014d-5f76-8ac6-ec7b20d1b49a
    version: 4
---

# Какие экземпляры владеют источниками и состояниями?

*Спецификация целевой поставки.*

Пять экземпляров образуют дерево с двумя предками у каждого проектного листа. Корень и ветвь используют пакет beta и экспортируют одинаковый alias `rules`. Их представления `shared` включают собственный файл правил. Обязательная выдача предков и квалифицированные имена экспортов проверяются независимо. Для `alpha` связь `verifier` выбирает ровно `beta-local`. Только тот объявляет следующий hop `mirror` к `beta-mirror`.

## Манифесты предков

`instances/mock-root/instance.yaml`

```yaml
id: mock-root                                      # Регистрирует верхний узел.
extension: mock-beta@0.2.0                         # Выбирает точные определения пакета.
space:                                             # Публикует контекст потомкам.
  shared: shared                                   # Выбирает местное представление правил.
  skills: {rules: repeat-policy}                   # Экспортирует mock-root::rules.
context:                                           # Объединяет представления контекста.
  views:                                           # Хранит именованные сборки для выбора.
    entry: {include: 'pkg:mock-beta@0.2.0/extension.yaml#/context/views/entry'} # Подключает вход с core.
    baseline:                                      # Проектные сведения данного владельца.
      assembly: [project, style]                   # Сначала цель, затем стиль.
      project: {file: project/project.md}           # Относительный путь от манифеста.
      style: {file: project/style.md}               # Редакторская политика корня.
    shared:                                        # Это представление получает каждый лист.
      assembly: [rules]                            # Единственный фрагмент правил.
      rules: {file: project/shared.md}              # Читает текст в корневом экземпляре.
```

`instances/mock-branch/instance.yaml`

```yaml
id: mock-branch                                    # Регистрирует промежуточный узел.
extension: mock-beta@0.2.0                         # Переиспользует тот же установленный пакет.
parent: mock-root                                  # Наследует явные общие правила корня.
space:                                             # Объявляет метаданные пространства.
  shared: shared                                   # Выбирает собственный блок правил ветви.
  skills: {rules: repeat-policy}                   # Экспортирует mock-branch::rules.
context:                                           # Объединяет представления контекста.
  views:                                           # Хранит именованные сборки для выбора.
    entry: {include: 'pkg:mock-beta@0.2.0/extension.yaml#/context/views/entry'} # Собирает базовый вход.
    baseline:                                      # Выделяет общие сведения и стиль этого владельца.
      assembly: [project, style]                   # Собственный проект и его стиль идут вместе.
      project: {file: project/project.md}           # Файл ветви.
      style: {file: project/style.md}               # Политика оформления ветви.
    shared:                                        # Передаёт выбранные правила потомкам.
      assembly: [rules]                            # Публикует только выбранное правило.
      rules: {file: project/shared.md}              # Читает общий текст ветви.
```

## Манифесты проектных листьев

`instances/alpha/instance.yaml`

```yaml
id: alpha                                          # Идентифицирует проект записи меток.
extension: mock-alpha@0.2.0                        # Выбирает реестр записи и повторной записи.
dependencies: [mock-beta@0.2.0]                   # Импортирует точный тип отчёта в область экземпляра.
parent: mock-branch                                # Создаёт путь mock-root → mock-branch → alpha.
connections:                                       # Привязывает именованный маршрут к экземплярам.
  verifier: beta-local                             # Выбирает владельца внешнего навыка.
resources:                                         # Регистрирует роли, состояния и планы владельца.
  material_map: map.yaml                           # Индексирует помещённые результаты alpha.
  roles:                                           # Ограничивает доступные каталоги опубликованных материалов.
    evidence:                                      # Разрешает публикацию свидетельства записи.
      directory: materials                        # Выбирает корень разрешённого назначения.
      types:                                       # Перечисляет точные типы, разрешённые в этой роли.
        mock-alpha.evidence@0.2.0:                 # Даёт явное разрешение на собственный тип.
          template: 'pkg:mock-alpha@0.2.0/templates/evidence.md' # Показывает шаблон свидетельства.
    incoming:                                      # Выделяет каталог входящих отчётов.
      directory: incoming                         # Даёт собственный корень размещения.
      types:                                       # Ограничивает разрешение импортированной онтологией.
        mock-beta.audit@0.2.0: {}                  # Разрешает точный импортированный тип без шаблона.
    records: {directory: records}                 # Показывает каталог для навигации.
  states:                                          # Соотносит ID ресурсов с типами и файлами.
    mark-blue:                                    # Первый независимый слот состояния marker.
      type: marker                                 # Группирует по предметной схеме.
      path: work/mark-blue.yaml                    # Привязывает слот к конкретному документу.
      schema: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/marker_state' # Проверяет форму документа.
      workflows: [create-marker]                   # Делает слот управляемым заданным workflow.
      roadmap: release                             # Связывает работу с внешним планом.
    mark-green:                                   # Второй слот того же типа.
      type: marker                                 # Использует ту же форму.
      path: work/mark-green.yaml                   # Хранит собственный снимок и ревизию.
      schema: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/marker_state' # Проверяет его отдельно.
      workflows: [create-marker]                   # Разрешает только автомат новой записи.
      roadmap: release                             # Делит план с первым слотом.
    revise-red:                                   # Слот другого типа для повторной записи.
      type: revision                               # Имеет отдельную предметную схему.
      path: work/revise-red.yaml                   # Владеет своим документом.
      schema: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/revision_state' # Требует причину изменения.
      workflows: [revise-marker]                   # Разрешает только автомат повторной записи.
      roadmap: revisions                           # Относится к другому плану.
    verification-checkpoint:                       # Контрольная точка сверки без отдельной работы.
      type: verification-checkpoint                 # Хранит предметный прогресс проверки.
      path: work/verification-checkpoint.yaml       # Обновляется через state replace.
      schema: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/verification_checkpoint' # Проверяет последнюю сверенную метку.
  state_index: work/index.yaml                      # При первой динамической записи получает дополнительный индекс.
  state_types:                                     # Объявляет доступные для создания типы.
    marker:                                       # Разрешает создавать новые работы той же формы.
      directory: work/generated-markers            # Ограничивает путь создаваемых документов.
      workflows: [create-marker]                   # Допускает динамическое состояние только для этого workflow.
      schema: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/marker_state' # Проверяет динамический документ.
  roadmaps:                                        # Связывает имена планов с файлами.
    release: {path: plans/release.yaml}            # Регистрирует план создания двух меток.
    revisions: {path: plans/revisions.yaml}        # Регистрирует план повторной записи.
context:                                           # Объединяет представления контекста.
  views:                                           # Хранит именованные сборки для выбора.
    entry: {include: 'pkg:mock-alpha@0.2.0/extension.yaml#/context/views/entry'} # Входит через манифест пакета.
    baseline:                                      # Выбирается и при запросе из внешнего навыка.
      assembly: [project, style]                   # Выдаёт общие правила проекта в этом порядке.
      project: {file: project/project.md}           # Сведения проекта вызова.
      style: {file: project/style.md}               # Правила оформления проекта вызова.
    ontology: {include: 'pkg:mock-alpha@0.2.0/extension.yaml#/context/views/ontology'} # Точечный запрос онтологии.
    dashboard:                                     # Отдельный обзор выбранных проектных ресурсов.
      assembly: [slots, plan, verifier, mirror]    # Сначала собственные данные, затем связанные стили.
      slots:                                       # Показывает два явно названных состояния.
        render:                                    # Собирает фрагмент из выбранных данных и шаблона.
          data:                                     # Передаёт состояние и ревизию каждого слота.
            blue: 'resource:states/mark-blue#/work' # Читает работу синей метки или null.
            blue_revision: 'resource:states/mark-blue#/revision' # Показывает ревизию синего слота.
            green: 'resource:states/mark-green#/work' # Читает работу зелёной метки или null.
            green_revision: 'resource:states/mark-green#/revision' # Показывает ревизию зелёного слота.
          template: 'pkg:mock-alpha@0.2.0/templates/slots.md' # Форматирует две позиции.
      plan:                                        # Читает статус пунктов одного плана.
        render:                                    # Собирает фрагмент из выбранных данных и шаблона.
          data:                                     # Выбирает проект, ревизию и статусы пунктов.
            project: '$project.id'                   # Подставляет ID в команду чтения плана.
            revision: 'resource:roadmaps/release#/revision' # Показывает текущую ревизию плана.
            blue: 'resource:roadmaps/release#/items/blue/status' # Выбирает статус синего пункта.
            green: 'resource:roadmaps/release#/items/green/status' # Выбирает статус зелёного пункта.
            gate: 'resource:roadmaps/release#/items/release-gate/status' # Выбирает статус общей проверки.
          template: 'pkg:mock-alpha@0.2.0/templates/plan.md' # Форматирует снимок плана.
      verifier: {file: 'connection:verifier/project/style.md'} # Читает первый hop из alpha.
      mirror: {file: 'connection:verifier>mirror/project/style.md'} # Читает второй alias из beta-local.
```

`instances/beta-local/instance.yaml`

```yaml
id: beta-local                                     # Идентифицирует экземпляр исполнителя проверки.
extension: mock-beta@0.2.0                         # Выбирает реестр проверки.
parent: mock-branch                                # Наследует тот же маршрут общих правил.
connections:                                       # Привязывает именованный маршрут к экземплярам.
  mirror: beta-mirror                              # Задаёт второй hop и партнёра для сравнения форматов.
resources:                                         # Регистрирует роли, состояния и планы владельца.
  material_map: map.yaml                           # Индексирует размещённые отчёты проверки.
  roles:                                           # Ограничивает доступные каталоги опубликованных материалов.
    audits:                                        # Разрешает сохранять отчёты о проверках.
      directory: materials                        # Выбирает корень разрешённого назначения.
      types:                                       # Ограничивает тип публикуемых отчётов.
        mock-beta.audit@0.2.0:                     # Разрешает только точный тип beta.
          template: 'pkg:mock-beta@0.2.0/templates/audit.md' # Показывает шаблон отчёта.
  states:                                          # Соотносит ID ресурсов с типами и файлами.
    verify-blue:                                  # Первый независимый слот типа audit.
      type: audit                                  # Использует схему проверочного состояния.
      path: work/verify-blue.yaml                   # Привязывает работу к собственному файлу.
      schema: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/audit_state' # Проверяет его форму.
      workflows: [verify-marker]                   # Разрешает автомат одного чтения.
      roadmap: checks                              # Связывает слот с планом проверок.
    verify-green:                                 # Второй слот проверок.
      type: audit                                  # Переиспользует тот же тип.
      path: work/verify-green.yaml                  # Имеет отдельную ревизию.
      schema: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/audit_state' # Проверяет его независимо.
      workflows: [verify-copy]                     # Разрешает автомат двух чтений.
      roadmap: checks                              # Выбирает тот же план.
    verify-red:                                   # Отдельный слот проверки изменения.
      type: audit                                  # Переиспользует тот же тип.
      path: work/verify-red.yaml                     # Сохраняет собственное назначение.
      schema: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/audit_state' # Проверяет общий конверт beta.
      workflows: [verify-marker]                   # Сверяет новое значение одним чтением.
      roadmap: checks                              # Выбирает план проверок.
    queue:                                        # Данные для ручных наблюдений в beta.
      type: queue                                  # Состояние очереди не является рабочим слотом.
      path: work/queue.yaml                        # Хранит отдельную ревизию.
      schema: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/queue' # Проверяет структуру очереди.
  roadmaps:                                        # Связывает имена планов с файлами.
    checks: {path: plans/checks.yaml}              # Регистрирует план двух проверок.
context:                                           # Объединяет представления контекста.
  views:                                           # Хранит именованные сборки для выбора.
    entry: {include: 'pkg:mock-beta@0.2.0/extension.yaml#/context/views/entry'} # Подключает общий вход beta.
    baseline:                                      # Выделяет общие сведения и стиль этого владельца.
      assembly: [project, style]                   # Сведения beta-local в локальной выдаче.
      project: {file: project/project.md}           # Объясняет роль исполнителя.
      style: {file: project/style.md}               # Показывает буквальную политику локального владельца.
    ontology: {include: 'pkg:mock-beta@0.2.0/extension.yaml#/context/views/ontology'} # Выдаёт онтологию проверки.
```

`instances/beta-mirror/instance.yaml`

```yaml
id: beta-mirror                                    # Идентифицирует второго владельца той же версии пакета.
extension: mock-beta@0.2.0                         # Использует те же исходники навыков.
parent: mock-branch                                # Живёт рядом с beta-local.
resources:                                         # Регистрирует роли, состояния и планы владельца.
  states:                                          # Соотносит ID ресурсов с типами и файлами.
    queue:                                        # Позволяет сравнить локальные ресурсы одинакового типа.
      type: queue                                  # Использует ту же объявленную форму.
      path: work/queue.yaml                        # Читает другой физический документ.
      schema: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/queue' # Проверяет данные зеркала.
context:                                           # Объединяет представления контекста.
  views:                                           # Хранит именованные сборки для выбора.
    entry: {include: 'pkg:mock-beta@0.2.0/extension.yaml#/context/views/entry'} # Выбирает вход с прежним пакетом.
    baseline:                                      # Выделяет общие сведения и стиль этого владельца.
      assembly: [project, style]                   # Сохраняет порядок при других байтах ресурсов.
      project: {file: project/project.md}           # Объясняет роль зеркала.
      style: {file: project/style.md}               # Даёт ожидаемый второй локальный стиль.
```

## Проектные источники

Каждая строка задаёт полное текстовое содержимое указанного Markdown-файла с одним завершающим переводом строки. Тексты фиксируют различимые маркеры происхождения. Дашборд alpha выводит оба стиля по именованной цепочке. Внешний навык подключает baseline alpha и стиль только своего владельца.

| Файл | Текст |
|---|---|
| `instances/mock-root/project/project.md` | Корень проверочного пространства. |
| `instances/mock-root/project/style.md` | ROOT-STYLE. Пиши названия экземпляров буквально. |
| `instances/mock-root/project/shared.md` | ROOT-SHARED. Указывай точный идентификатор работы при передаче результата. |
| `instances/mock-branch/project/project.md` | Ветвь упражнений по локальной записи и проверке. |
| `instances/mock-branch/project/style.md` | BRANCH-STYLE. Указывай имя ветви в коротком отчёте. |
| `instances/mock-branch/project/shared.md` | BRANCH-SHARED. Передавай путь файла и ожидаемые байты явно. |
| `instances/alpha/project/project.md` | ALPHA-PROJECT. Проект фиксирует запись двух независимых меток и поддерживает повторную запись. |
| `instances/alpha/project/style.md` | ALPHA-STYLE. Приводи проверенные байты в кодовом выделении. |
| `instances/alpha/layout.md` | Работы хранятся в work, планы в plans, опубликованные свидетельства в materials. Метку создавай только по пути назначения. |
| `instances/beta-local/project/project.md` | BETA-LOCAL-PROJECT. Владелец выполняет проверку на переданном пути. Для публикации отчёта запроси `flowkit placement context beta-local --role audits --type mock-beta.audit@0.2.0`. |
| `instances/beta-local/project/style.md` | BETA-LOCAL-STYLE. Передавай факт совпадения отдельным полем matches. |
| `instances/beta-local/layout.md` | Состояния лежат в work, план в plans, размещённые отчёты в materials. |
| `instances/beta-mirror/project/project.md` | BETA-MIRROR-PROJECT. Экземпляр показывает независимый набор правил и собственную очередь. |
| `instances/beta-mirror/project/style.md` | BETA-MIRROR-STYLE. Указывай режим MIRROR при сравнении локальных политик. |

`instances/alpha/map.yaml` и `instances/beta-local/map.yaml` получают одинаковое исходное содержимое. Каталог `materials` каждого из двух экземпляров доступен для первой публикации. В alpha также есть каталоги `incoming` и `records`. Импорт beta даёт возможность объявить роль `incoming` с точным типом отчёта. Роль `records` даёт только навигацию: в ней отсутствует список разрешённых типов.

```yaml
format_version: 1                                 # Определяет формат индекса файлов.
revision: 1                                        # Исходная ревизия карты до первой публикации.
files: []                                          # До размещения точных версий карта пуста.
```

`instances/beta-mirror/work/queue.yaml`

```yaml
revision: 7                                        # Даёт видимую независимую ревизию зеркала.
pending: [mirror-only]                             # Отличает данные от очереди beta-local.
```

Присутствие списка `workflows` делает слот управляемой записью даже при `work: null`. Его читают через `state` или `work show`, а назначают и изменяют командами работы. Операция `state replace` применяется к обычным состояниям `verification-checkpoint` и `queue`, которые не объявляют workflows.

Остальные исходные состояния, планы и схемы заданы в [работе alpha](alpha-work.md) и [работе beta](beta-work.md). `instances/alpha/work/index.yaml` появляется при первом динамическом создании. `work/generated-markers` служит выделенным каталогом новых состояний. Правила разрешения маршрутов описаны в [контракте регистрации](../../contracts/technical/02-space.md) и [контракте адресации](../../contracts/technical/03-address.md).
