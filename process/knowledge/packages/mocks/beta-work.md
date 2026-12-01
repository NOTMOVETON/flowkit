---
id: e3a77594-36d1-51dd-8bfa-ee9c85743304
version: 1
type: core.note@0.1.5
relations:
- relation: core.part_of@0.1.5
  target:
    kind: note
    id: 75944aaa-014d-5f76-8ac6-ec7b20d1b49a
    version: 1
---

# Как beta фиксирует назначение внешнего исполнителя и итог чтения?

*Спецификация целевой поставки.*

`beta-local` принимает реальный путь и ожидаемый текст вместе с проектом и ID исходной работы. Создание сохраняет реально выбранное внешнее вхождение отдельно от предметного input. Состояния `verify-blue` и `verify-red` обслуживают одно чтение, `verify-green` — два. У слотов общий тип `audit`, отдельные ревизии и два допустимых workflow. `queue` — обычный документ с собственным CAS. План `checks` группирует три проверки, однако выбор рабочего состояния остаётся явным.

## Онтология и схемы

`packages/mock-beta/ontology/definitions.yaml`

```yaml
schemas:                                           # Хранит адресуемые JSON Schema пакета.
  audit_input:                                     # Объявляет вход исполнителя проверки.
    type: object                                    # Принимает сформированное родителем задание.
    required: [path, expected, origin]             # Требует фактическое ожидание и источник.
    additionalProperties: false                     # Выявляет неизвестные поля payload.
    properties:                                    # Ограничивает значения именованных полей.
      path: {type: string, minLength: 1}            # Принимает путь к проверяемому файлу.
      expected: {type: string}                      # Может означать пустой файл.
      origin:                                      # Сохраняет переход от исходной работы к исполнителю.
        type: object                                # Структурирует ссылку на внешнее назначение.
        required: [project, work, occurrence]               # Даёт ID и точный путь инструкции в alpha.
        additionalProperties: false                 # Фиксирует форму передачи.
        properties:                                # Ограничивает значения именованных полей.
          project: {type: string, minLength: 1}   # Идентифицирует проект исходной работы.
          work: {type: string, minLength: 1}        # Идентификатор работы вызывающего проекта.
          occurrence: {type: string, minLength: 1} # Путь внешнего применения для исполнителя.
  audit_result:                                    # Объявляет результат одного чтения.
    type: object                                    # Проверяет сообщение одного чтения.
    required: [path, actual, matches]               # Требует все значения.
    additionalProperties: false                     # Отклоняет незадекларированные поля.
    properties:                                    # Ограничивает значения именованных полей.
      path: {type: string, minLength: 1}            # Должен совпасть с исходным назначением.
      actual: {type: string}                        # Фактическое содержимое файла.
      matches: {type: boolean}                      # Наблюдаемый итог сравнения.
      report: {$ref: '#/schemas/publication_ref'}  # Содержит точную версию при публикации с finish.
  publication_ref:                                 # Описывает присваиваемую ссылку на отчёт.
    type: object                                    # Кодирует ID и точный номер версии.
    required: [id, version]                         # Оба поля нужны для последующего чтения.
    additionalProperties: false                     # Проверяет форму результата публикации.
    properties:                                     # Объявляет идентичность и версию материала.
      id: {type: string, minLength: 1}             # Закрепляет ID размещённого отчёта.
      version: {type: integer, minimum: 1}         # Закрепляет опубликованную редакцию.
  first_read:                                       # Объявляет аргумент продвижения ко второму чтению.
    type: object                                    # Передаёт фактическое первое наблюдение.
    required: [observed]                            # Требует сообщить результат первого чтения.
    additionalProperties: false                     # Отклоняет поля вне доменного контракта.
    properties:                                     # Объявляет передаваемое наблюдение.
      observed: {type: string}                      # Содержит фактические UTF-8 байты как строку.
  copy_result:                                     # Объявляет результат двух чтений.
    type: object                                    # Проверяет два чтения перед принятием.
    required: [path, actual, repeated, matches]     # Требует отдельное значение второго чтения.
    additionalProperties: false                     # Фиксирует набор полей.
    properties:                                    # Ограничивает значения именованных полей.
      path: {type: string, minLength: 1}            # Один путь для двух чтений.
      actual: {type: string}                        # Первое фактическое значение.
      repeated: {type: string}                      # Второе фактическое значение.
      matches: {type: boolean}                      # Сообщает совпадение обоих чтений.
  skill_selection:                                 # Проверяет сохранённый выбор навыка.
    type: object                                    # Хранит квалифицированный выбор исполнения.
    required: [project, occurrence, owner, package, definition, bindings] # Требует поля сохранённой привязки.
    properties:                                     # Проверяет компоненты выбора по отдельности.
      project: {type: string, minLength: 1}        # Идентифицирует исходный проект вызова.
      occurrence: {type: string, minLength: 1}     # Фиксирует путь выбранного применения.
      owner: {type: string, minLength: 1}          # Идентифицирует владельца фактического навыка.
      package: {const: mock-beta@0.2.0}          # Фиксирует установленную версию определения.
      definition: {type: string, minLength: 1}     # Именует определение в точном реестре.
      bindings: {type: array}                      # Сохраняет цепочку разрешённых подключений.
  audit_state:                                     # Объявляет схему слота работы проверки.
    type: object                                    # Схема раздельных слотов одного типа.
    required: [revision, work]                      # Требует ревизию и содержимое слота.
    additionalProperties: false                     # Проверяет полный контейнер.
    properties:                                    # Ограничивает значения именованных полей.
      revision: {type: integer, minimum: 1}        # CAS конкретного документа.
      work:                                        # Проверяет существующую работу или свободный слот.
        oneOf:                                     # Принимает ровно одну из перечисленных форм.
          - {type: 'null'}                          # Пустой исходный слот.
          - type: object                            # Состояние начатой или законченной работы.
            required: [id, process, process_definition, status, input, skill]  # Работа сохраняет свой workflow и реальные входные данные.
            properties:                            # Ограничивает значения именованных полей.
              id: {type: string, minLength: 1}     # Уникальный идентификатор работы beta-local.
              process: {enum: [verify-marker, verify-copy]} # Допускает оба процесса проверки.
              process_definition:                    # Закрепляет пакетную декларацию автомата.
                enum:                                # Допускает два установленных источника.
                  - 'pkg:mock-beta@0.2.0/workflows/verify-marker.yaml' # Адресует автомат одного чтения.
                  - 'pkg:mock-beta@0.2.0/workflows/verify-copy.yaml' # Адресует автомат двух чтений.
              status: {enum: [ready, executing, reading-copy, done]} # Общий набор статусов.
              skill: {$ref: '#/schemas/skill_selection'} # Закрепляет проект вызова и владельца.
              input: {$ref: '#/schemas/audit_input'} # Сохраняет вход проверки.
              result: {oneOf: [{type: 'null'}, {$ref: '#/schemas/audit_result'}, {$ref: '#/schemas/copy_result'}]} # Принимает результат применимого автомата.
  queue:                                           # Объявляет схему самостоятельной очереди.
    type: object                                    # Предметный документ очереди без work.
    required: [revision, pending, strict]          # Требует исходные настройки и список.
    additionalProperties: false                     # Проверяет полную замену.
    properties:                                    # Ограничивает значения именованных полей.
      revision: {type: integer, minimum: 1}        # Возрастает независимо у каждого владельца.
      pending: {type: array, items: {type: string}, uniqueItems: true} # Содержит уникальные наблюдаемые метки.
      strict: {type: boolean}                      # Хранит режим очереди буквально.
  report_attributes:                               # Объявляет атрибуты типизированного отчёта.
    type: object                                    # Предметные атрибуты размещаемого отчёта.
    required: [work, path, expected, actual, matches] # Позволяет проверить связи отчёта с назначением.
    additionalProperties: false                     # Отклоняет посторонние атрибуты.
    properties:                                    # Ограничивает значения именованных полей.
      work: {type: string, minLength: 1}            # Проверенная сохранённая работа beta.
      path: {type: string, minLength: 1}            # Идентифицирует проверенный файл.
      expected: {type: string}                      # Фиксирует полученное ожидание.
      actual: {type: string}                        # Фиксирует прочитанный текст.
      matches: {type: boolean}                      # Фиксирует наблюдённое равенство.
types:                                             # Регистрирует точные типы материалов.
  mock-beta.audit@0.2.0:                           # Объявляет тип отчёта проверки.
    description: Отчёт независимого исполнителя о сравнении # Излагает предметное назначение.
    format: markdown-frontmatter                    # Хранит Markdown с типизированной шапкой.
    instructions: {file: ../instructions/ontology.md} # Показывает правила в placement context.
    schema:                                        # Проверяет весь конверт опубликованного материала.
      type: object                                  # Проверяет финальную шапку.
      required: [id, version, type, attributes, relations] # Требует полное версионное описание.
      additionalProperties: false                   # Отклоняет лишние поля.
      properties:                                  # Ограничивает значения именованных полей.
        id: {type: string, minLength: 1}            # Выдаётся при первом размещении.
        version: {type: integer, minimum: 1}       # Фиксирует точную редакцию отчёта.
        type: {const: mock-beta.audit@0.2.0}        # Проверяет версию определения.
        attributes: {$ref: '#/schemas/report_attributes'} # Проверяет предметное свидетельство.
        relations:                                 # Проверяет форму связей в шапке.
          type: array                               # Указывает применимые точные связи.
          uniqueItems: true                         # Отвергает буквальные дубликаты связей.
          items: {$ref: 'pkg:core@0.2.0/ontology/definitions.yaml#/schemas/relation'} # Использует стандартный envelope.
relations: {}                                       # Для связи с проектом отчёт использует core.about.
```

## Автоматы независимой проверки

`packages/mock-beta/workflows/verify-marker.yaml`

```yaml
id: verify-marker                                   # Выбирает автомат одного чтения.
initial: ready                                      # Состояние после сохранения задания.
binding: {status: status}                           # Читает стадию из work.
input_schema: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/audit_input' # Проверяет фактическое назначение.
output_schema: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/audit_result' # Проверяет результат одного чтения.
transitions:                                       # Соотносит действия со стадиями и эффектами.
  begin:                                           # Объявляет переход начала работы.
    operation: work.begin                           # Агент подтверждает начало.
    from: ready                                     # Требует сохранённое задание.
    to: executing                                   # Отмечает активную проверку.
    requires:                                      # Сверяет назначение с выбранным определением.
      - 'state.work.input.origin.project == state.work.skill.project' # Подтверждает проект фактического вызова.
      - 'state.work.input.origin.occurrence == state.work.skill.occurrence' # Подтверждает сохранённое применение.
      - 'state.work.skill.definition == "verify-marker"' # Сверяет навык с исполняемым автоматом.
    effects:                                       # Указывает изменения одной транзакции.
      work.step: read                               # Объясняет ближайшее действие исполнителя.
      revision: increment                          # Фиксирует состояние.
  finish:                                          # Объявляет запись принятого результата.
    operation: work.finish                          # Принимает явно сообщённый результат.
    from: executing                                 # Требует начатой проверки.
    to: done                                        # Сохраняет подтверждение совпадения.
    argument_schema:                               # Валидирует предметный аргумент перехода.
      type: object                                 # Проверяет конверт аргумента команды.
      required: [result]                      # Требует явно переданное предметное значение.
      additionalProperties: false                  # Ограничивает конверт объявленным полем.
      properties:                                  # Выбирает схему соответствующего значения.
        result: {$ref: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/audit_result'} # Проверяет полное содержимое перехода.
    requires:                                      # Проверяет все условия перед фиксацией.
      - 'argument.result.path == state.work.input.path' # Сверяет фактически проверенный файл.
      - 'argument.result.actual == state.work.input.expected' # Сверяет наблюдение с назначением.
      - 'argument.result.matches == true'            # Проверяет явный boolean.
    effects:                                       # Указывает изменения одной транзакции.
      work.result: argument.result                  # Сохраняет машинно читаемый ответ.
      work.step: reported                           # Отмечает выдачу результата родителю.
      plan_item.status: done                        # Закрывает только выбранную проверку.
      plan_item.result: argument.result             # Отражает результат в плане.
      revision: increment                          # Согласованно меняет работу и план.
```

`packages/mock-beta/workflows/verify-copy.yaml`

```yaml
id: verify-copy                                     # Выбирает отдельный маршрут сравнения двух чтений.
initial: ready                                      # Начинается с сохранённого назначения.
binding: {status: status}                           # Читает поле стадии.
input_schema: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/audit_input' # У обоих автоматов одинаковый вход.
output_schema: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/copy_result' # Возврат требует второго чтения.
transitions:                                       # Соотносит действия со стадиями и эффектами.
  begin:                                           # Объявляет переход начала работы.
    operation: work.begin                           # Запускает работу явно.
    from: ready                                     # Проверяет стадию исходного назначения.
    to: executing                                   # Регистрирует начало.
    requires:                                      # Сверяет назначение с выбранным определением.
      - 'state.work.input.origin.project == state.work.skill.project' # Подтверждает проект фактического вызова.
      - 'state.work.input.origin.occurrence == state.work.skill.occurrence' # Подтверждает сохранённое применение.
      - 'state.work.skill.definition == "verify-copy"' # Сверяет навык с исполняемым автоматом.
    effects:                                       # Указывает изменения одной транзакции.
      work.step: read-first                         # Отмечает первое чтение.
      revision: increment                          # Фиксирует новый CAS слота.
  read-again:                                      # Объявляет явный переход ко второму чтению.
    operation: work.advance                         # Выбирается действием read-again.
    from: executing                                 # Требует начать первое чтение.
    to: reading-copy                                # Разрешает завершение после второго чтения.
    argument_schema:                               # Валидирует предметный аргумент перехода.
      type: object                                 # Проверяет конверт аргумента команды.
      required: [input]                      # Требует явно переданное предметное значение.
      additionalProperties: false                  # Ограничивает конверт объявленным полем.
      properties:                                  # Выбирает схему соответствующего значения.
        input: {$ref: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/first_read'} # Проверяет полное содержимое перехода.
    requires:                                      # Перед вторым чтением проверяет первое наблюдение.
      - 'argument.input.observed == state.work.input.expected' # Сверяет первый прочитанный текст.
    effects:                                       # Указывает изменения одной транзакции.
      work.step: read-second                        # Отображает следующий предметный шаг.
      revision: increment                          # Изменяет только state.
  finish:                                          # Объявляет запись принятого результата.
    operation: work.finish                          # Принимает оба фактических значения.
    from: reading-copy                              # Требует явного перехода read-again.
    to: done                                        # Закрывает проверку.
    argument_schema:                               # Валидирует предметный аргумент перехода.
      type: object                                 # Проверяет конверт аргумента команды.
      required: [result]                      # Требует явно переданное предметное значение.
      additionalProperties: false                  # Ограничивает конверт объявленным полем.
      properties:                                  # Выбирает схему соответствующего значения.
        result: {$ref: 'pkg:mock-beta@0.2.0/ontology/definitions.yaml#/schemas/copy_result'} # Проверяет полное содержимое перехода.
    requires:                                      # Проверяет все условия перед фиксацией.
      - 'argument.result.path == state.work.input.path' # Требует проверяемый исходный путь.
      - 'argument.result.actual == state.work.input.expected' # Проверяет первое чтение.
      - 'argument.result.repeated == state.work.input.expected' # Проверяет второе чтение.
      - 'argument.result.matches == true'            # Требует явное подтверждение.
    effects:                                       # Указывает изменения одной транзакции.
      work.result: argument.result                  # Хранит оба значения.
      work.step: reported                           # Отмечает передачу результата.
      plan_item.status: done                        # Завершает пункт своего плана.
      plan_item.result: argument.result             # Сохраняет оба наблюдения в пункте.
      revision: increment                          # Фиксирует общий предметный результат.
```

`work create` проверяет предметный input и закрепляет конкретный проект, путь применения, владельца, пакет и определение. `work begin` сверяет источник передачи с сохранённым выбором и проверяет определение навыка для данного автомата. Для `verify-copy` переход `read-again` принимает `--input-file` с первым наблюдением. Он выбирается явно по имени, а finish в этом workflow разрешён со стадии `reading-copy`.

В `verify-marker` результат одного чтения может включить `report`. При переданном `--publish-file` FlowKit после проверки ревизий резервирует точную ссылку отчёта и помещает её в предметный `argument.result` перед схемами, guard и effects. `work.result` и `plan_item.result` получают один и тот же дополненный результат. Без запроса публикации остаются поля самого чтения.

## Исходные документы

`instances/beta-local/work/verify-blue.yaml`

```yaml
revision: 1                                        # Исходный CAS первого слота.
work: null                                         # Ожидает точного входа для одного чтения.
```

`instances/beta-local/work/verify-green.yaml`

```yaml
revision: 1                                        # Независимый CAS второго слота.
work: null                                         # Ожидает входа второго процесса.
```

`instances/beta-local/work/verify-red.yaml`

```yaml
revision: 1                                        # Исходный CAS проверки повторной записи.
work: null                                         # Ожидает фактический вход после обновления RED.
```

`instances/beta-local/work/queue.yaml`

```yaml
revision: 1                                        # Исходная ревизия очереди владельца.
pending: [blue, green]                             # Даёт два элемента собственного состояния.
strict: true                                       # Отличает режим от экземпляра beta-mirror.
```

`instances/beta-local/plans/checks.yaml`

```yaml
revision: 1                                        # Ревизия плана проверок.
order: [blue, green, red]                           # Исходный порядок выбора.
items:                                             # Хранит независимые пункты со стабильными ID.
  blue:                                            # Выбирает пункт BLUE.
    kind: work                                      # Ожидает отдельное рабочее исполнение.
    status: planned                                 # Допускает создание первой проверки.
    process: verify-marker                          # Выбирает автомат одного чтения.
    depends_on: []                                  # Разрешает выполнять независимо.
  green:                                           # Выбирает пункт GREEN.
    kind: work                                      # Ожидает вторую рабочую запись.
    status: planned                                 # Доступен для начала.
    process: verify-copy                            # Выбирает два чтения.
    depends_on: []                                  # Сохраняет параллельность.
  red:                                             # Выбирает пункт повторной записи RED.
    kind: work                                      # Ожидает проверку повторной записи.
    status: planned                                 # Открывается после проверки blue.
    process: verify-marker                          # Сверяет новое значение одним чтением.
    depends_on: [blue]                              # Иллюстрирует зависимость от первой проверки.
```

`beta-mirror` использует [свою очередь](instances.md) с тем же точным определением схемы. Состояние и назначение, возвращаемые `work show beta-local`, проверяются независимо от рабочих файлов alpha. Текстовые инструкции и происхождение полного внешнего представления описаны в [навыках beta](beta-skills.md).
