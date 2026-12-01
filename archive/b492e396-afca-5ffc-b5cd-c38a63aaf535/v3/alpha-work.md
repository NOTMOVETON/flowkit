---
id: b492e396-afca-5ffc-b5cd-c38a63aaf535
type: core.note@0.1.5
relations:
- relation: core.part_of@0.1.5
  target:
    kind: note
    id: 75944aaa-014d-5f76-8ac6-ec7b20d1b49a
    version: 4
version: 3
---

# Как alpha хранит две записи, повторную запись и контрольную точку сверки?

*Спецификация целевой поставки.*

`mark-blue` и `mark-green` — два слота типа `marker` с раздельными ревизиями и общим внешним планом `release`. `revise-red` хранит другой тип с отдельным входом и планом `revisions`. `verification-checkpoint` хранит цвет последней сверенной метки по собственной ревизии. После загрузки этих исходников действительных работ ещё нет. Работа появляется только из явного `work create` с конкретными данными.

## Онтология и схемы

`packages/mock-alpha/ontology/definitions.yaml`

```yaml
schemas:                                           # Хранит адресуемые JSON Schema пакета.
  create_input:                                    # Объявляет вход новой записи.
    type: object                                    # Принимает явные данные первой записи.
    required: [path, marker]                         # Оба значения нужны до создания.
    additionalProperties: false                     # Выявляет неизвестное поле.
    properties:                                    # Ограничивает значения именованных полей.
      path: {type: string, minLength: 1}            # Принимает путь назначения как строку.
      marker: {type: string, minLength: 1}          # Принимает точные ожидаемые байты UTF-8.
  revise_input:                                    # Объявляет вход повторной записи.
    type: object                                    # Проверяет отличающийся вход второй работы.
    required: [path, previous, marker, reason]     # Требует старое значение и причину.
    additionalProperties: false                     # Отклоняет незадекларированные поля.
    properties:                                    # Ограничивает значения именованных полей.
      path: {type: string, minLength: 1}            # Выбирает существующую метку.
      previous: {type: string}                      # Может содержать пустой исходный текст.
      marker: {type: string, minLength: 1}          # Ожидаемые байты после записи.
      reason: {type: string, minLength: 1}          # Сохраняет основание в назначении.
  create_result:                                   # Объявляет результат новой записи.
    type: object                                    # Проверяет ответ об обычной записи.
    required: [path, actual, verified]              # Факт проверки обязателен.
    additionalProperties: false                     # Сохраняет согласованную форму результата.
    properties:                                    # Ограничивает значения именованных полей.
      path: {type: string, minLength: 1}            # Должен совпасть с path назначения.
      actual: {type: string}                        # Фактически прочитанный текст.
      verified: {type: boolean}                     # Boolean, включая корректный вход false для guard.
  revise_result:                                   # Объявляет результат повторной записи.
    type: object                                    # Проверяет результат повторной записи.
    required: [path, actual, verified, previous]   # Требует подтвердить прежнее значение.
    additionalProperties: false                     # Выявляет опечатки в форме.
    properties:                                    # Ограничивает значения именованных полей.
      path: {type: string, minLength: 1}            # Проверенный адрес файла.
      actual: {type: string}                        # Фактически прочитанная новая метка.
      verified: {type: boolean}                     # Сообщённый факт совпадения.
      previous: {type: string}                      # Прочитанное перед записью значение.
  skill_selection:                                 # Проверяет сохранённый выбор навыка.
    type: object                                    # Хранит квалифицированный выбор исполнения.
    required: [project, occurrence, owner, package, definition, bindings] # Требует поля сохранённой привязки.
    properties:                                     # Проверяет компоненты выбора по отдельности.
      project: {type: string, minLength: 1}        # Идентифицирует исходный проект вызова.
      occurrence: {type: string, minLength: 1}     # Фиксирует путь выбранного применения.
      owner: {type: string, minLength: 1}          # Идентифицирует владельца фактического навыка.
      package: {const: mock-alpha@0.2.0}          # Фиксирует установленную версию определения.
      definition: {type: string, minLength: 1}     # Именует определение в точном реестре.
      bindings: {type: array}                      # Сохраняет цепочку разрешённых подключений.
  marker_state:                                    # Объявляет схему слота новой записи.
    type: object                                    # Проверяет контейнер работ первого типа.
    required: [revision, work]                      # Свободный слот содержит work: null.
    additionalProperties: false                     # Корень содержит только объявленные поля.
    properties:                                    # Ограничивает значения именованных полей.
      revision: {type: integer, minimum: 1}        # Ревизия слота для CAS.
      work:                                        # Проверяет существующую работу или свободный слот.
        oneOf:                                     # Принимает ровно одну из перечисленных форм.
          - {type: 'null'}                          # Разрешает свободный статический слот.
          - type: object                            # Проверяет предметные данные рабочей записи.
            required: [id, process, process_definition, status, input, skill]  # Остальные поля задаёт общий конверт runtime.
            properties:                            # Ограничивает значения именованных полей.
              id: {type: string, minLength: 1}     # Идентифицирует сохранённую работу.
              process: {const: create-marker}      # Проверяет совместимость слота и workflow.
              process_definition: {const: 'pkg:mock-alpha@0.2.0/workflows/create-marker.yaml'} # Закрепляет источник переходов.
              status: {enum: [ready, executing, done]} # Описывает допустимые стадии.
              skill: {$ref: '#/schemas/skill_selection'} # Закрепляет выбор реального определения.
              input: {$ref: '#/schemas/create_input'} # Проверяет сохранённое назначение.
              result: {oneOf: [{type: 'null'}, {$ref: '#/schemas/create_result'}]} # Проверяет результат, когда он записан.
  revision_state:                                  # Объявляет схему слота повторной записи.
    type: object                                    # Проверяет контейнер повторной записи.
    required: [revision, work]                      # Требует общую ревизию и содержимое слота.
    additionalProperties: false                     # Отклоняет ошибочные корневые поля.
    properties:                                    # Ограничивает значения именованных полей.
      revision: {type: integer, minimum: 1}        # Сохраняет независимую ревизию.
      work:                                        # Проверяет существующую работу или свободный слот.
        oneOf:                                     # Принимает ровно одну из перечисленных форм.
          - {type: 'null'}                          # Свободный слот до назначения.
          - type: object                            # Проверяет предметную часть работы.
            required: [id, process, process_definition, status, input, skill]  # Требует рабочий ID, workflow, стадию и вход.
            properties:                            # Ограничивает значения именованных полей.
              id: {type: string, minLength: 1}     # Сохраняет точный work ID.
              process: {const: revise-marker}      # Разрешает автомат повторной записи.
              process_definition: {const: 'pkg:mock-alpha@0.2.0/workflows/revise-marker.yaml'} # Закрепляет источник переходов.
              status: {enum: [ready, executing, done]} # Проверяет стадию.
              skill: {$ref: '#/schemas/skill_selection'} # Закрепляет выбор реального определения.
              input: {$ref: '#/schemas/revise_input'} # Проверяет полный вход.
              result: {oneOf: [{type: 'null'}, {$ref: '#/schemas/revise_result'}]} # Проверяет результат этого процесса.
  verification_checkpoint:                         # Объявляет контрольную точку сверки.
    type: object                                    # Документ прогресса без отдельной работы.
    required: [revision, last_verified]             # Сохраняет независимую ревизию и последнее наблюдение.
    additionalProperties: false                     # Проверяет полную замену.
    properties:                                     # Ограничивает значения именованных полей.
      revision: {type: integer, minimum: 1}         # CAS только контрольной точки.
      last_verified: {enum: [null, blue, green, red]} # null сохраняется до первой сверки.
types:                                             # Регистрирует точные типы материалов.
  mock-alpha.evidence@0.2.0:                       # Объявляет тип свидетельства записи.
    description: Свидетельство успешной записи метки # Объясняет смысл заметки.
    format: markdown-frontmatter                    # Хранит атрибуты и пояснение в одном Markdown.
    instructions: {file: ../instructions/ontology.md} # Даёт автору правила заполнения.
    schema:                                        # Проверяет весь конверт опубликованного материала.
      type: object                                  # Проверяет шапку опубликованного материала.
      required: [id, version, type, attributes, relations] # Фиксирует идентичность и предметные поля.
      additionalProperties: false                   # Отклоняет неизвестные свойства шапки.
      properties:                                  # Ограничивает значения именованных полей.
        id: {type: string, minLength: 1}            # Выдаётся при публикации.
        version: {type: integer, minimum: 1}       # Закрепляет редакцию.
        type: {const: mock-alpha.evidence@0.2.0}    # Требует точный тип.
        attributes: {$ref: '#/schemas/create_result'} # Фиксирует path, actual, verified.
        relations:                                 # Проверяет форму связей в шапке.
          type: array                               # Хранит список точных связей.
          uniqueItems: true                         # Отвергает буквальный дубликат.
          items: {$ref: 'pkg:core@0.2.0/ontology/definitions.yaml#/schemas/relation'} # Использует базовую форму отношения.
relations:                                         # Описывает точные ссылки и их семантику.
  mock-alpha.checked_by@0.2.0:                     # Объявляет связь свидетельства с проверкой.
    description: Свидетельство использует конкретную проверку beta # Объясняет направление.
    source_types: [mock-alpha.evidence@0.2.0]       # Начало — опубликованное свидетельство alpha.
    target_types: [mock-beta.audit@0.2.0]           # Конец — точная версия отчёта beta.
    instructions: {text: 'Сошлись на редакцию отчёта, которую действительно принял исполнитель alpha.'} # Правило автора связи.
```

При создании работы проверяется вход workflow и сохраняется выбранное вхождение. При переходе схема `argument_schema` проверяет наличие и содержимое поля `result`, затем workflow проверяет результат и условия. Эффекты читают исходный снимок. Обычная запись и повторная запись обе проверяют совпадение `path`, ожидаемой и фактической меток, а также `verified`. Повторная проверяет прежнее значение и перемещает именно свой маршрут в terminal. Обычная запись оставляет курсор независимым от завершения каждой метки.

## Автоматы записи

`packages/mock-alpha/workflows/create-marker.yaml`

```yaml
id: create-marker                                   # Точный ключ в реестре workflows.
initial: ready                                      # Стадия после work create.
binding: {status: status}                           # Читает статус внутри выбранной work.
input_schema: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/create_input' # Проверяет вход назначения.
output_schema: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/create_result' # Проверяет выдачу завершения.
transitions:                                       # Соотносит действия со стадиями и эффектами.
  begin:                                           # Объявляет переход начала работы.
    operation: work.begin                           # Выбирается командой начала.
    from: ready                                     # Требует начальной стадии.
    to: executing                                   # Отмечает работу начатой.
    effects:                                       # Указывает изменения одной транзакции.
      work.step: write                              # Формирует следующий предметный шаг.
      revision: increment                          # Фиксирует новую ревизию состояния.
  finish:                                          # Объявляет запись принятого результата.
    operation: work.finish                          # Выбирается явным завершением.
    from: executing                                 # Требует начатой работы.
    to: done                                        # Сохраняет конечный статус.
    argument_schema:                               # Валидирует предметный аргумент перехода.
      type: object                                 # Проверяет конверт аргумента команды.
      required: [result]                      # Требует явно переданное предметное значение.
      additionalProperties: false                  # Ограничивает конверт объявленным полем.
      properties:                                  # Выбирает схему соответствующего значения.
        result: {$ref: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/create_result'} # Проверяет полное содержимое перехода.
    requires:                                      # Проверяет все условия перед фиксацией.
      - 'argument.result.path == state.work.input.path' # Проверяет точный путь назначения.
      - 'argument.result.actual == state.work.input.marker' # Сверяет прочитанное с ожидаемым.
      - 'argument.result.verified == true'           # Требует заявленную положительную проверку.
    effects:                                       # Указывает изменения одной транзакции.
      work.result: argument.result                  # Сохраняет принятый ответ целиком.
      work.step: checked                            # Отмечает предметную проверку.
      plan_item.status: done                        # Завершает только свой пункт плана.
      plan_item.result: argument.result             # Фиксирует принятые данные этого пункта.
      revision: increment                          # Увеличивает ревизии затронутых документов.
```

`packages/mock-alpha/workflows/revise-marker.yaml`

```yaml
id: revise-marker                                   # Выбирается для повторной записи.
initial: ready                                      # Стадия регистрации задания.
binding: {status: status}                           # Указывает поле стадии.
input_schema: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/revise_input' # Проверяет предыдущую метку и причину.
output_schema: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/revise_result' # Проверяет акт повторной записи.
transitions:                                       # Соотносит действия со стадиями и эффектами.
  begin:                                           # Объявляет переход начала работы.
    operation: work.begin                           # Начинает выбранное исполнение.
    from: ready                                     # Требует свободную стадию после создания.
    to: executing                                   # Открывает сверку старого текста.
    effects:                                       # Указывает изменения одной транзакции.
      work.step: check-previous                     # Указывает обязанность до записи.
      revision: increment                          # Фиксирует отдельный CAS состояния.
  finish:                                          # Объявляет запись принятого результата.
    operation: work.finish                          # Применяет результат проверки.
    from: executing                                 # Требует начатого исполнения.
    to: done                                        # Сохраняет конечную стадию.
    argument_schema:                               # Валидирует предметный аргумент перехода.
      type: object                                 # Проверяет конверт аргумента команды.
      required: [result]                      # Требует явно переданное предметное значение.
      additionalProperties: false                  # Ограничивает конверт объявленным полем.
      properties:                                  # Выбирает схему соответствующего значения.
        result: {$ref: 'pkg:mock-alpha@0.2.0/ontology/definitions.yaml#/schemas/revise_result'} # Проверяет полное содержимое перехода.
    requires:                                      # Проверяет все условия перед фиксацией.
      - 'argument.result.path == state.work.input.path' # Проверяет адрес прежней и новой меток.
      - 'argument.result.previous == state.work.input.previous' # Проверяет прочитанное старое значение.
      - 'argument.result.actual == state.work.input.marker' # Проверяет новое значение.
      - 'argument.result.verified == true'           # Требует положительное сравнение.
    effects:                                       # Указывает изменения одной транзакции.
      work.result: argument.result                  # Сохраняет результат в работе.
      work.step: checked                            # Отмечает подтверждение обоих значений.
      plan_item.status: done                        # Закрывает пункт повторной записи.
      plan_item.result: argument.result             # Записывает принятую сверку в пункт.
      roadmap.current: stop                         # Ставит курсор плана revisions на его terminal.
      roadmap.next: null                            # Очищает авторский указатель следующего шага.
      revision: increment                          # Меняет state и plan одной транзакцией.
```

Автоматы из этой фикстуры завершают работы, созданные с указанными пунктами плана. При создании нового динамического состояния типа `marker` вызывающий передаёт `--plan release --item ID --plan-revision N`. Назначение пунктов и первой ревизии записывается одной транзакцией.

## Исходные документы

`instances/alpha/work/mark-blue.yaml`

```yaml
revision: 1                                        # Исходный CAS первого слота.
work: null                                         # Ожидает фактического задания BLUE.
```

`instances/alpha/work/mark-green.yaml`

```yaml
revision: 1                                        # Независимый CAS второго слота.
work: null                                         # Ожидает фактического задания GREEN.
```

`instances/alpha/work/revise-red.yaml`

```yaml
revision: 1                                        # Исходная ревизия слота повторной записи.
work: null                                         # Освобождает слот для назначения RED.
```

`instances/alpha/work/verification-checkpoint.yaml`

```yaml
revision: 1                                        # Исходная ревизия контрольной точки.
last_verified: null                                # Сверка пока не зафиксирована.
```

`requests/verified-blue.yaml`

```yaml
last_verified: blue                                 # Передаёт результат последней сверки.
```

Команда `state replace alpha verification-checkpoint --revision 1 --input-file requests/verified-blue.yaml` сохраняет результат после сверки BLUE.

`instances/alpha/plans/release.yaml`

```yaml
revision: 1                                        # Отдельный CAS плана.
order: [blue, green, release-gate]                  # Задаёт порядок выбора до перестановки.
items:                                             # Хранит независимые пункты со стабильными ID.
  blue:                                            # Выбирает пункт BLUE.
    kind: work                                      # Ожидает конкретную работу записи.
    status: planned                                 # Доступен для начала.
    process: create-marker                          # Выбирает первый автомат.
    depends_on: []                                  # Может выполняться параллельно green.
  green:                                           # Выбирает пункт GREEN.
    kind: work                                      # Второй независимый пункт.
    status: planned                                 # Доступен для начала отдельно.
    process: create-marker                          # Использует то же определение переходов.
    depends_on: []                                  # Перестановка меняет порядок выбора.
  release-gate:                                    # Открывает конечную точку после двух работ.
    kind: terminal                                  # Описывает проверочную точку после двух записей.
    status: planned                                 # Ожидает выполнения зависимостей.
    depends_on: [blue, green]                      # Оба предшественника обязательны.
```

`instances/alpha/plans/revisions.yaml`

```yaml
revision: 1                                        # Ревизия второго плана независима от release.
order: [red, stop]                                  # Сохраняет устойчивую очередность пунктов.
current: red                                       # Начальный авторский курсор сценария.
next: stop                                         # Выбирает назначенную конечную точку.
items:                                             # Хранит независимые пункты со стабильными ID.
  red:                                             # Выбирает пункт повторной записи RED.
    kind: work                                      # Описывает повторную запись.
    status: planned                                 # Открыт до создания работы.
    process: revise-marker                          # Выбирает второй автомат.
    depends_on: []                                  # Может выполняться отдельно от release.
  stop:                                            # Объявляет конечную точку курсора.
    kind: terminal                                  # Завершает курсор этого маршрута.
    status: planned                                 # Доступен после шага red.
    depends_on: [red]                              # Объясняет порядок редакционного плана.
```

Правила чтения и записи отдельных документов задаёт [контракт состояния](../../contracts/technical/07-state-and-workflow.md). Связи пунктов и сохранение результата рассмотрены в [контракте плана](../../contracts/technical/11-roadmap.md).
