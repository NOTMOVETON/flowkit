---
id: 7f37458b-7d87-5df9-a7b2-af49e173f3fb
type: core.note@0.1.5
relations:
- relation: core.part_of@0.1.5
  target:
    kind: note
    id: 75944aaa-014d-5f76-8ac6-ec7b20d1b49a
    version: 4
version: 3
---

# Как mock-alpha переиспользует навыки записи и проверки?

*Спецификация целевой поставки.*

`mock-alpha` выбирает определения по путям применения. Самостоятельный `marker` описывает общий порядок записи. `create-marker.marker` уточняет проверку исходного отсутствия файла, а `revise-marker.marker` требует подтвердить старое значение. Оба пути ведут через `inspect.check` к `verify-marker` владельца `beta-local` и через `inspect.check-copy` к его повторному чтению. У обоих внешних навыков есть ребёнок `compare`. Необязательный `inspect.mirror-check` появляется только при объявленной связи со вторым проверяющим. Это четыре последовательных перехода `use` от верхнего определения до листа. Путь самостоятельного определения остаётся доступен для отдельного чтения.

## Манифест пакета

`packages/mock-alpha/extension.yaml`

```yaml
id: mock-alpha                                      # Регистрирует имя предметного пакета.
version: '0.2.0'                                     # Фиксирует все его файлы этой версии.
dependencies: [core@0.2.0, mock-beta@0.2.0]            # Объявляет источники общих и внешних сборок.
process: process.yaml                                # Загружает реестр навыков и workflow.
ontology: ontology/definitions.yaml                  # Загружает типы и схемы рабочих документов.
context:                                           # Объединяет представления контекста.
  views:                                           # Хранит именованные сборки для выбора.
    entry:                                          # Полная выдача для зарегистрированного проекта alpha.
      description: Войти в проект записи меток      # Подписывает запись в навигации.
      assembly: [core, ancestors, baseline, ontology, start, dashboard] # Явный порядок входа.
      core: {include: 'pkg:core@0.2.0/extension.yaml#/context/views/entry'} # Идёт первым.
      ancestors: {include: 'space:/ancestors'}       # Ровно один раз раскрывает правила root → branch.
      baseline: {include: 'instance:/instance.yaml#/context/views/baseline'} # Добавляет правила листа.
      ontology: {file: instructions/ontology.md}     # Добавляет собственные предметные правила.
      start:                                         # Даёт конкретный первый навигационный путь.
        include: 'process.yaml#/skills/create-marker/views/header' # Читает только имя и непосредственных детей.
        select: {skill: create-marker}               # Делает выбор навыка для этой части явным.
      dashboard: {include: 'instance:/instance.yaml#/context/views/dashboard'} # Показывает текущие выбранные ресурсы.
    ontology:                                       # Поддерживает отдельное чтение двух онтологий.
      description: Правила свидетельств и рабочих данных alpha # Объясняет назначение запроса.
      assembly: [core, local]                        # Сохраняет порядок общего и предметного.
      core: {include: 'pkg:core@0.2.0/extension.yaml#/context/views/ontology'} # Читает точный core.
      local: {file: instructions/ontology.md}       # Читает текст собственного пакета.
    catalog:                                        # Даёт каталог без открытия полного входа.
      description: Навыки записи, проверки и итогов # Подписывает навигацию пакета.
      assembly: [definitions, exports]              # Перечисляет свои определения и экспорты маршрута.
      definitions:                                 # Включает каталог самостоятельных навыков.
        render:                                    # Собирает фрагмент из выбранных данных и шаблона.
          data: {skills: '$process.skills'}         # Выбирает все самостоятельные определения alpha.
          template: 'pkg:core@0.2.0/templates/skill-catalog.md' # Форматирует выбираемые пути.
      exports:                                     # Включает каталог квалифицированных экспортов.
        render:                                    # Собирает фрагмент из выбранных данных и шаблона.
          data: {skills: '$space.skills'}           # Выбирает видимые квалифицированные пути предков.
          template: 'pkg:core@0.2.0/templates/skill-catalog.md' # Сохраняет квалификацию команд.
    styles:                                         # Позволяет запросить только стили.
      description: Пакетное и локальное оформление  # Даёт отдельную запись в каталоге представлений.
      assembly: [package, project]                  # Сначала общее требование пакета, затем конкретное.
      package: {file: instructions/style.md}        # Читает неизменяемый текст пакета.
      project: {file: 'instance:/project/style.md'} # Читает стиль выбранного экземпляра.
```

## Реестр навыков

`packages/mock-alpha/process.yaml`

```yaml
workflows:                                         # Сопоставляет определения переходов с адресами.
  create-marker: workflows/create-marker.yaml      # Рабочий автомат новой метки.
  revise-marker: workflows/revise-marker.yaml      # Рабочий автомат повторной записи.
skills:                                            # Регистрирует самостоятельные определения навыков.
  create-marker:                                   # Объявляет начало работы по новой записи.
    source: skills/create-marker/SKILL.md           # Самостоятельное определение для новой метки.
    views:                                         # Хранит именованные сборки для выбора.
      header:                                      # Задаёт метаданные текущего применения.
        assembly: [identity, children]              # Выводит заголовок и непосредственные применения.
        identity: {include: '#/shared/identity'}     # Форматирует метаданные текущего пути.
        children: {include: '#/shared/children'}     # Перечисляет marker и summarize.
      brief:                                       # Определяет действующий контракт применения.
        assembly: [input, output, rules]             # Три части контракта вызывающего.
        input: {text: 'Вход — path, marker.'}        # Определяет форму задания на создание.
        output: {text: 'Выход — path, actual, verified.'} # Определяет результат работы.
        rules: {text: 'Создай work с реальным заданием, начни работу и примени marker; summarize читает сохранённый результат.'} # Задаёт очередность.
      full: {include: '#/shared/full'}              # Собирает действующие header, brief и body.
    use:                                           # Объявляет непосредственные применения.
      marker:                                      # Определяет применение общего навыка записи.
        target: marker                              # Применяет общий навык записи.
        views:                                     # Объявляет полные замены представлений этого подключения.
          header:                                  # Задаёт метаданные текущего применения.
            assembly: [base, branch]                 # Сохраняет метаданные и явно помечает вариант.
            base: {include: '#/skills/marker/views/header'} # Читает базовый header текущего вхождения.
            branch: {text: 'MODE-CREATE. Первичная запись.'} # Отличает родителя для inspect.
          brief:                                   # Собирает замену контракта для этого вхождения.
            assembly: [parent, base, mode]           # Полная замена brief этого применения.
            parent: {include: 'parent:/header'}      # Показывает фактического create-marker.
            base: {include: '#/skills/marker/views/brief'} # Вставляет общий контракт записи.
            mode: {text: 'Убедись, что файл по path ещё не существует; затем запиши marker.'} # Правило первичной записи.
      summarize:                                   # Определяет чтение сохранённого итога.
        target: summarize                           # Даёт отдельную инструкцию приёмки.
  revise-marker:                                   # Объявляет начало работы по повторной записи.
    source: skills/revise-marker/SKILL.md           # Самостоятельное определение повторной записи.
    views:                                         # Хранит именованные сборки для выбора.
      header:                                      # Задаёт метаданные текущего применения.
        assembly: [identity, children]              # Выводит заголовок и два непосредственных пути.
        identity: {include: '#/shared/identity'}     # Подставляет метаданные повторной записи.
        children: {include: '#/shared/children'}     # Перечисляет её варианты marker и summarize.
      brief:                                       # Определяет действующий контракт применения.
        assembly: [input, output, rules]             # Полный локальный контракт изменения.
        input: {text: 'Вход — path, previous, marker, reason.'} # Требует старую метку и основание изменения.
        output: {text: 'Выход — path, actual, verified, previous.'} # Сохраняет исходное проверенное значение.
        rules: {text: 'Сверь previous перед записью; используй revise-marker и верни подтверждённое старое значение.'} # Привязывает к повторной работе.
      full: {include: '#/shared/full'}              # Собирает действующее полное представление.
    use:                                           # Объявляет непосредственные применения.
      marker:                                      # Определяет применение общего навыка записи.
        target: marker                              # Переиспользует тот же SKILL.md.
        views:                                     # Объявляет полные замены представлений этого подключения.
          header:                                  # Задаёт метаданные текущего применения.
            assembly: [base, branch]                 # Добавляет контекст повторного применения.
            base: {include: '#/skills/marker/views/header'} # Сохраняет метаданные вхождения.
            branch: {text: 'MODE-REVISE. Повторная запись.'} # Делает ближайшего родителя различимым.
          brief:                                   # Собирает замену контракта для этого вхождения.
            assembly: [parent, base, mode]           # Заменяет brief для повторной записи.
            parent: {include: 'parent:/header'}      # Берёт фактического revise-marker.
            base: {include: '#/skills/marker/views/brief'} # Сохраняет общий контракт.
            mode: {text: 'Прочитай файл и сравни с previous до записи marker; сохрани прочитанный previous.'} # Уточняет обязательную проверку.
      summarize:                                   # Определяет чтение сохранённого итога.
        target: summarize                           # Переиспользует чтение итога.
  marker:                                          # Определяет применение общего навыка записи.
    source: skills/marker/SKILL.md                   # Общий исполнитель записи.
    views:                                         # Хранит именованные сборки для выбора.
      header:                                      # Задаёт метаданные текущего применения.
        assembly: [identity, children]              # Показывает метаданные и непосредственные шаги.
        identity: {include: '#/shared/identity'}     # Отображает текущий, в том числе вложенный, путь.
        children: {include: '#/shared/children'}     # Перечисляет только prepare и inspect.
      brief:                                       # Определяет действующий контракт применения.
        assembly: [input, output, rules]             # Даёт самостоятельную обвязку процесса.
        input: {text: 'Вход — path и marker; при повторной записи также previous.'} # Выбирает значения из фактической работы.
        output: {text: 'Выход — path, actual, verified; для изменения также previous.'} # Даёт результат родителю.
        rules: {text: 'Примени prepare, запиши UTF-8 без завершающего перевода строки и передай path/marker в inspect.'} # Объясняет внешний шаг.
      full: {include: '#/shared/full'}              # Читает актуальный brief после замены.
    use:                                           # Объявляет непосредственные применения.
      prepare:                                     # Определяет проверку входа до записи.
        target: prepare                             # Подключает подготовку пути и полезных данных.
      inspect:                                     # Определяет получение независимой проверки.
        target: inspect                             # Подключает проверку именно к этому marker.
        views:                                     # Объявляет полные замены представлений этого подключения.
          brief:                                   # Собирает замену контракта для этого вхождения.
            assembly: [parent, base, mapping]        # Добавляет непосредственного родителя и передачу.
            parent: {include: 'parent:/header'}      # Показывает marker и MODE текущей ветви.
            base: {include: '#/skills/inspect/views/brief'} # Читает базовый контракт inspect.
            mapping: {text: 'Передай ожидаемую marker под именем expected. Верни matches как verified.'} # Агент готовит данные явно.
  prepare:                                         # Определяет проверку входа до записи.
    source: skills/prepare/SKILL.md                  # Отдельный навык проверки входа.
    views:                                         # Хранит именованные сборки для выбора.
      header: {include: '#/shared/identity'}        # Показывает метаданные выбранного пути.
      brief:                                       # Определяет действующий контракт применения.
        assembly: [input, output]                    # Устанавливает границу подготовки.
        input: {text: 'Вход — path, marker и режим записи.'} # Требует явный путь назначения.
        output: {text: 'Выход — тот же путь и ожидаемый текст после проверки применимости режима.'} # Не выполняет запись.
      full: {include: '#/shared/full'}              # Выдаёт процедуру подготовки.
  inspect:                                         # Определяет получение независимой проверки.
    source: skills/inspect/SKILL.md                  # Общая обвязка независимого сравнения.
    views:                                         # Хранит именованные сборки для выбора.
      header:                                      # Задаёт метаданные текущего применения.
        assembly: [identity, children]              # Показывает доступные внешние alias проверки.
        identity: {include: '#/shared/identity'}     # Идентифицирует фактический путь inspect.
        children: {include: '#/shared/children'}     # Не раскрывает детей внешнего определения.
      brief:                                       # Определяет действующий контракт применения.
        assembly: [input, output, rules]             # Самостоятельное описание преобразований.
        input: {text: 'Вход — path и expected.'}     # Принимает явные данные сравнения.
        output: {text: 'Выход — path, actual и matches.'} # Возвращает исходный результат проверки.
        rules: {text: 'Выбери check для одиночного чтения или check-copy для повторного чтения; дождись результата отдельного исполнителя.'} # Описывает передачу.
      full: {include: '#/shared/full'}              # Собирает текущий базовый либо заменённый brief.
    use:                                           # Объявляет непосредственные применения.
      check:                                       # Подключает внешнее применение проверки.
        target: 'connection:verifier/verify-marker' # Переходит к владельцу внешнего навыка.
        views:                                     # Объявляет полные замены представлений этого подключения.
          brief:                                   # Собирает замену контракта для этого вхождения.
            assembly: [parent, beta, handoff]        # Соединяет родителя, внешний контракт и правило alpha.
            parent: {include: 'parent:/header'}      # Выбирает inspect, ближайшее фактическое вхождение.
            beta: {include: 'pkg:mock-beta@0.2.0/process.yaml#/skills/verify-marker/views/brief'} # Сохраняет владельца beta.
            handoff: {file: instructions/handoff.md} # Относительный адрес остаётся файлом alpha.
      check-copy:                                   # Подключает отдельный автомат двух чтений.
        target: 'connection:verifier/verify-copy'   # Выбирает второе определение того же владельца.
        views:                                       # Объявляет замену контракта этого подключения.
          brief:                                     # Даёт родителя, контракт двух чтений и передачу.
            assembly: [parent, beta, handoff]        # Упорядочивает три источника.
            parent: {include: 'parent:/header'}      # Показывает ближайшего inspect.
            beta: {include: 'pkg:mock-beta@0.2.0/process.yaml#/skills/verify-copy/views/brief'} # Требует факты двух чтений.
            handoff: {file: instructions/handoff.md} # Берёт исходные данные передачи из alpha.
      mirror-check:                                  # Объявляет необязательного второго проверяющего.
        target: 'connection:second-verifier/verify-marker' # Ищет того же исполнителя по отдельной связи.
        optional: true                               # Скрывает применение при отсутствии alias экземпляра.
  summarize:                                       # Определяет чтение сохранённого итога.
    source: skills/summarize/SKILL.md                # Читает зафиксированное завершение.
    views:                                         # Хранит именованные сборки для выбора.
      header: {include: '#/shared/identity'}        # Даёт имя и команду текущего вхождения.
      brief:                                       # Определяет действующий контракт применения.
        assembly: [input, output]                    # Описывает сведения для итогового ответа.
        input: {text: 'Вход — instance, work ID и при необходимости state ID.'} # Позволяет читать точное исполнение.
        output: {text: 'Выход — путь, фактическое значение и результат проверки.'} # Описывает ответ человеку.
      full: {include: '#/shared/full'}              # Читает короткую процедуру итогов.
shared:                                             # Вспомогательные узлы сборки в том же YAML.
  identity:                                        # Форматирует метаданные текущего навыка.
    render:                                        # Собирает фрагмент из выбранных данных и шаблона.
      data: {skills: '$skill.metadata'}             # Передаёт только метаданные выбранного вхождения.
      template: 'pkg:core@0.2.0/templates/skill-catalog.md' # Использует базовый формат.
  children:                                        # Форматирует непосредственные применения.
    render:                                        # Собирает фрагмент из выбранных данных и шаблона.
      data: {skills: '$skill.children'}             # Передаёт лишь непосредственные применения.
      template: 'pkg:core@0.2.0/templates/skill-catalog.md' # Сохраняет порядок объявления.
  full:                                             # Определяет полную сборку всех навыков записи.
    assembly: [base, task]                          # Сначала общие правила, затем текущее применение.
    base:                                           # Даёт применимый контекст свежему исполнителю.
      assembly: [guide, core-ontology, ancestors, project, ontology, style] # Объединяет общие и локальные источники.
      guide: {include: 'pkg:core@0.2.0/extension.yaml#/context/views/entry/tool'} # Читает руководство инструментом FlowKit.
      core-ontology: {include: 'pkg:core@0.2.0/extension.yaml#/context/views/ontology'} # Читает базовую онтологию.
      ancestors: {include: 'space:/ancestors'}       # Читает общие правила по маршруту проекта.
      project: {include: 'project:/instance.yaml#/context/views/baseline'} # Вставляет сведения и стиль проекта вызова.
      ontology: {file: instructions/ontology.md}    # Добавляет правила предметного свидетельства.
      style: {file: instructions/style.md}           # Применяет стиль ответа alpha.
    task:                                           # Выделяет текущее применение для точечного чтения.
      assembly: [header, brief, body]               # Даёт действующие метаданные, контракт и процедуру.
      header: {include: 'skill:/header'}            # Берёт действующее представление.
      brief: {include: 'skill:/brief'}              # Берёт замену конкретного применения, если она объявлена.
      body: {file: 'skill:/source#/body'}            # Читает тело исходника выбранной цели.
```

Узлы `shared` нужны только как точные JSON Pointer этой фикстуры. Это те же сборочные узлы `include` и `render`, доступные по обычному адресу YAML. Полная выдача сначала собирает общие и проектные правила из `base`. Уже вошедший агент запрашивает `--pointer /task` для получения контракта и тела действующего применения. Выбор зависит от фактического пути `use`. Закономерность считывания проверяется на `create-marker.marker.inspect` и `revise-marker.marker.inspect`: одно тело `inspect/SKILL.md`, один базовый brief, разные буквальные маркеры parent header. При раскрытии `inspect.check` текст передачи приходит из файла alpha, даже когда выбранный экземпляр и исходник навыка принадлежат beta.

## Источники инструкций и шаблоны

Исходники `SKILL.md` из таблицы имеют только поля шапки `name` и `description`. Третий столбец задаёт сокращённое тело после шапки, достаточное для предметного действия.

| Файл относительно `packages/mock-alpha/` | `name` и `description` | Тело |
|---|---|---|
| `skills/create-marker/SKILL.md` | `create-marker` · Создаёт новую метку и принимает независимую проверку. | Получи work по точному ID. Начни её, подготовь запись по назначению, примени marker. Перенеси фактические данные проверяющего в результат, сохрани работу и прочитай итог. |
| `skills/revise-marker/SKILL.md` | `revise-marker` · Заменяет существующую метку после сверки её прежнего значения. | Прочитай path, previous, marker и reason из назначения. Подтверди previous перед изменением. После проверки нового содержимого сообщи оба значения. |
| `skills/marker/SKILL.md` | `marker` · Подготавливает запись и организует сверку. | Получи точное назначение, открой prepare, выполни запись по его правилам и передай проверку через inspect. Внешний файл должен содержать ровно marker в UTF-8. |
| `skills/prepare/SKILL.md` | `prepare` · Проверяет путь и применимость режима записи. | Проверь доступность родительского каталога пути. Для создания подтверди отсутствие файла. Для изменения прочитай файл и подтверди точное совпадение с previous. |
| `skills/inspect/SKILL.md` | `inspect` · Передаёт независимому исполнителю сверку метки. | Явно подготовь path и expected. Получи факт чтения и поле matches из результата check. Передай их родителю в запрошенной форме. |
| `skills/summarize/SKILL.md` | `summarize` · Готовит короткий ответ по сохранённому итогу. | Прочитай завершённую работу и её пункт плана. Сообщи точный путь, проверенные байты и результат сравнения. |

| Файл относительно `packages/mock-alpha/` | Текст инструкции |
|---|---|
| `layout.md` | Реестр хранится в process.yaml, автоматы в workflows, схемы в ontology. Исходники навыков находятся в skills, повторно используемые шаблоны в templates. |
| `instructions/ontology.md` | ALPHA-ONTOLOGY. Свидетельство записи фиксирует путь и точное фактическое значение. Связь со сведениями beta закрепляет конкретную редакцию отчёта. |
| `instructions/style.md` | ALPHA-PACKAGE-STYLE. Пиши маркер и сравниваемый текст буквально. |
| `instructions/handoff.md` | ALPHA-HANDOFF. Передай beta-local точные path и expected, проект и ID исходной работы. Сохрани создаваемую проверку с проектом alpha и полным выбранным вхождением; используй тот же путь в origin.occurrence. Верни actual без изменений и matches под именем verified. |

`packages/mock-alpha/templates/slots.md`

```text
Слоты записи:
- mark-blue@{{blue_revision}} — {{#if blue}}`{{blue.id}}` · {{blue.status}}{{else}}свободен{{/if}}.
- mark-green@{{green_revision}} — {{#if green}}`{{green.id}}` · {{green.status}}{{else}}свободен{{/if}}.
```

`packages/mock-alpha/templates/plan.md`

```text
План release@{{revision}} — blue: {{blue}}, green: {{green}}, release-gate: {{gate}}.
Следующий доступный пункт: `flowkit roadmap next {{project}} release`.
```

`packages/mock-alpha/templates/evidence.md`

```text
# Свидетельство записи метки

Назови работу, путь, записанную строку и точную версию принятой проверки.
```

Отсутствующую связь `second-verifier` каталог пропускает. Прямой запрос `mirror-check` указывает отсутствующий alias. При объявленном alias неизвестный экземпляр или отсутствующее определение являются ошибкой разрешения даже при `optional: true`.

Машинные формы назначения, состояния и плана определены в [работе alpha](alpha-work.md), внешний навык и формат возврата — в [навыках beta](beta-skills.md).
