---
id: 3926e162-bb1b-5e39-8674-46e34526f5a5
version: 3
type: core.note@0.1.5
relations:
- relation: core.part_of@0.1.5
  target:
    kind: note
    id: 75944aaa-014d-5f76-8ac6-ec7b20d1b49a
    version: 5
---

# Как исполнитель beta получает инструкцию внешней проверки?

*Спецификация целевой поставки.*

`mock-beta` предоставляет независимую проверку метки, повторное чтение с отдельным правилом и представление стиля. `verify-marker` получает исходное назначение через сохранённую работу и собственные инструкции через полный путь. В применении из alpha проект вызова — `alpha`, владелец навыка — `beta-local`. Каталог, команда и выдаваемые правила сохраняют эти две роли при переходе к `compare`.

## Манифест пакета

`packages/mock-beta/extension.yaml`

```yaml
id: mock-beta                                       # Регистрирует пакет проверки.
version: '0.2.0'                                     # Фиксирует точный набор деклараций.
dependencies: [core@0.2.0]                           # Подключает базовую поставку и шаблон каталога.
process: process.yaml                                # Загружает реестр определений и автоматов beta.
ontology: ontology/definitions.yaml                  # Загружает тип отчёта, схемы работы и очереди.
context:                                           # Объединяет представления контекста.
  views:                                           # Хранит именованные сборки для выбора.
    entry:                                         # Определяет полный вход экземпляра.
      description: Войти в экземпляр проверки       # Описывает назначение полной сборки.
      assembly: [core, ancestors, baseline, local, catalog] # Выполняет порядок core → общие правила → лист.
      core: {include: 'pkg:core@0.2.0/extension.yaml#/context/views/entry'} # Вставляет вход точной версии core.
      ancestors: {include: 'space:/ancestors'}       # Раскрывает общие правила; у корня выдача может быть пустой.
      baseline: {include: 'instance:/instance.yaml#/context/views/baseline'} # Вставляет назначение и стиль данного экземпляра.
      local: {file: instructions/ontology.md}       # Добавляет объяснение собственных типов.
      catalog:                                     # Формирует список доступных команд навыков.
        render:                                    # Собирает фрагмент из выбранных данных и шаблона.
          data: {skills: '$process.skills'}         # Выбирает самостоятельные определения владельца.
          template: 'pkg:core@0.2.0/templates/skill-catalog.md' # Форматирует имена и команды.
    ontology:                                      # Даёт отдельную выдачу правил типов.
      description: Правила отчёта о независимой проверке # Делает сборку доступной отдельно.
      assembly: [core, local]                        # Показывает базовую и предметную части.
      core: {include: 'pkg:core@0.2.0/extension.yaml#/context/views/ontology'} # Повторяет только правила онтологии.
      local: {file: instructions/ontology.md}       # Вставляет описание типа audit.
    policy:                                        # Даёт отдельную выдачу правил оформления.
      description: Сопоставить стиль пакета и владельца # Позволяет запросить правила без полного входа.
      assembly: [package, owner]                     # Показывает происхождение обеих частей стиля.
      package: {file: instructions/style.md}        # Читает установленный источник beta.
      owner: {file: 'instance:/project/style.md'}   # Читает локальную политику выбранного экземпляра.
```

## Реестр навыков

`packages/mock-beta/process.yaml`

```yaml
workflows:                                         # Сопоставляет определения переходов с адресами.
  verify-marker: workflows/verify-marker.yaml       # Загружает переход одного сравнения.
  verify-copy: workflows/verify-copy.yaml           # Загружает переход двух чтений.
skills:                                            # Регистрирует самостоятельные определения навыков.
  verify-marker:                                   # Объявляет определение одного чтения.
    source: skills/verify-marker/SKILL.md           # Читает метаданные и тело проверяющего навыка.
    views:                                         # Хранит именованные сборки для выбора.
      header:                                      # Задаёт метаданные текущего применения.
        assembly: [identity, children]              # Показывает заголовок и одного непосредственного ребёнка.
        identity: {include: '#/shared/identity'}     # Показывает фактическое внешнее вхождение или самостоятельный выбор.
        children: {include: '#/shared/children'}     # Предлагает точный путь к compare.
      brief:                                       # Определяет действующий контракт применения.
        assembly: [input, output, rules]             # Объявляет интерфейс проверяющего.
        input: {text: 'Вход — path, expected и origin (project, work, occurrence).'} # Требует фактическое задание с привязкой к источнику.
        output: {text: 'Выход — path, actual и matches; при публикации добавляется точная ссылка report.'} # Возвращает прочитанное значение и факт совпадения.
        rules: {text: 'Открой сохранённую work; прочитай файл в UTF-8 средствами среды; передай результат compare.'} # Описывает границу исполнителя.
      full: {include: '#/shared/worker-full'}       # Включает действующий brief и оба владельца правил.
    use:                                           # Объявляет непосредственные применения.
      compare:                                     # Выбирает процедуру точного сравнения.
        target: compare                             # Даёт явное вложенное применение локального навыка.
        views:                                     # Объявляет полные замены представлений этого подключения.
          brief:                                   # Собирает замену контракта для этого вхождения.
            assembly: [parent, base, mode]         # Собирает локальный контракт с ближайшим родителем.
            parent: {include: 'parent:/header'}      # Выбирает verify-marker либо внешнее вхождение check.
            base: {include: '#/skills/compare/views/brief'} # Вставляет самостоятельное правило сравнения.
            mode: {text: 'Проверь одно чтение в режиме SINGLE.'} # Фиксирует вариант проверяющего.
  verify-copy:                                     # Объявляет определение двух чтений.
    source: skills/verify-copy/SKILL.md             # Самостоятельный навык повторного чтения.
    views:                                         # Хранит именованные сборки для выбора.
      header:                                      # Задаёт метаданные текущего применения.
        assembly: [identity, children]              # Навигирует к непосредственному compare.
        identity: {include: '#/shared/identity'}     # Подставляет метаданные verify-copy.
        children: {include: '#/shared/children'}     # Оставляет один вложенный путь.
      brief:                                       # Определяет действующий контракт применения.
        assembly: [input, output, rules]             # Оформляет отдельный контракт этого workflow.
        input: {text: 'Вход — path, expected и origin (project, work, occurrence).'} # Использует ту же форму назначения.
        output: {text: 'Выход — path, actual, repeated и matches.'} # Требует результат второго чтения.
        rules: {text: 'Вызови compare после двух чтений одного path и передай оба значения.'} # Уточняет повторяемость.
      full: {include: '#/shared/worker-full'}       # Читает применимую политику и тело.
    use:                                           # Объявляет непосредственные применения.
      compare:                                     # Выбирает процедуру точного сравнения.
        target: compare                             # Переиспользует тело сравнения.
        views:                                     # Объявляет полные замены представлений этого подключения.
          brief:                                   # Собирает замену контракта для этого вхождения.
            assembly: [parent, base, mode]         # Заменяет целый brief этого применения.
            parent: {include: 'parent:/header'}      # Показывает непосредственный verify-copy.
            base: {include: '#/skills/compare/views/brief'} # Читает общий контракт.
            mode: {text: 'Проверь оба чтения в режиме DOUBLE; actual и repeated должны совпасть.'} # Добавляет отличие второго процесса.
  compare:                                         # Выбирает процедуру точного сравнения.
    source: skills/compare/SKILL.md                 # Содержит общий способ сравнения.
    views:                                         # Хранит именованные сборки для выбора.
      header: {include: '#/shared/identity'}        # По умолчанию выводит лишь свои метаданные.
      brief:                                       # Определяет действующий контракт применения.
        assembly: [input, output]                    # Поддерживает самостоятельный вызов навыка.
        input: {text: 'Вход — expected и actual; для двух чтений также repeated.'} # Принимает строки в явных полях.
        output: {text: 'Выход — matches, логическое значение точного равенства всех прочитанных значений с expected.'} # Отличает false от отсутствия результата.
      full: {include: '#/shared/worker-full'}       # Сохраняет владельца стиля во вложенном внешнем вызове.
  repeat-policy:                                   # Объявляет точечную выдачу локального стиля.
    source: skills/repeat-policy/SKILL.md           # Используется для квалифицированных экспортов пространства.
    views:                                         # Хранит именованные сборки для выбора.
      header: {include: '#/shared/identity'}        # Использует путь конкретного экспорта.
      brief:                                       # Определяет действующий контракт применения.
        assembly: [input, output]                    # Контракт выдачи локального стиля.
        input: {text: 'Вход — выбранный экземпляр экспортёра.'} # Определяется точным квалифицированным именем.
        output: {text: 'Выход — действующий стиль владельца.'} # Читается из локального файла.
      full:                                        # Задаёт комплект инструкций для исполнения.
        assembly: [header, brief, policy, body]     # Выдаёт метаданные, контракт, политику и процедуру.
        header: {include: 'skill:/header'}          # Сохраняет фактическое вхождение.
        brief: {include: 'skill:/brief'}            # Даёт контракт этого выбора.
        policy: {file: 'instance:/project/style.md'} # Читает стиль root, branch либо выбранного листа.
        body: {file: 'skill:/source#/body'}          # Загружает исходный текст навыка.
shared:                                             # Адресуемые узлы сборки, общие для определений.
  identity:                                        # Форматирует метаданные текущего навыка.
    render:                                        # Собирает фрагмент из выбранных данных и шаблона.
      data: {skills: '$skill.metadata'}             # Разрешает действующее имя, путь и команду.
      template: 'pkg:core@0.2.0/templates/skill-catalog.md' # Использует статический шаблон core.
  children:                                        # Форматирует непосредственные применения.
    render:                                        # Собирает фрагмент из выбранных данных и шаблона.
      data: {skills: '$skill.children'}             # Получает только непосредственные применения.
      template: 'pkg:core@0.2.0/templates/skill-catalog.md' # Показывает команды из текущего пути.
  worker-full:                                      # Объявляет общую структуру инструкций исполнителя.
    assembly: [base, task]                          # Сначала полный применимый контекст, затем выбранная работа.
    base:                                           # Собирает базовый контекст свежей сессии.
      assembly: [guide, core-ontology, ancestors, project, owner, ontology, style, scope] # Даёт правила в порядке их происхождения.
      guide: {include: 'pkg:core@0.2.0/extension.yaml#/context/views/entry/tool'} # Читает руководство FlowKit.
      core-ontology: {include: 'pkg:core@0.2.0/extension.yaml#/context/views/ontology'} # Читает базовые правила материалов.
      ancestors: {include: 'space:/ancestors'}       # Раскрывает общие правила предков исходного проекта один раз.
      project: {include: 'context:project/baseline'} # Читает объявленные сведения и стиль проекта вызова.
      owner: {file: 'instance:/project/style.md'}    # Читает собственные правила исполнителя beta-local.
      ontology: {file: instructions/ontology.md}    # Добавляет правила предметного отчёта.
      style: {file: instructions/style.md}           # Добавляет правила формата результата beta.
      scope:                                         # Формирует точный запрос повторного чтения только задачи.
        render:                                      # Форматирует область команды по шаблону.
          data: {project: '$project.id', owner: '$instance.id', occurrence: '$skill.path'} # Сохраняет обе идентичности и весь путь.
          template: templates/verification.md       # Показывает точечную команду для вошедшего исполнителя.
    task:                                           # Выделяет инструкцию текущего вхождения для точечного чтения.
      assembly: [header, brief, body]               # Объединяет действующий контракт и тело.
      header: {include: 'skill:/header'}            # Читает действующий заголовок.
      brief: {include: 'skill:/brief'}              # Читает заменённый brief внешнего check.
      body: {file: 'skill:/source#/body'}            # Возвращает тело фактического выбранного определения.
```

При самостоятельном вызове `beta-local verify-marker` оба ID равны `beta-local`. Внешнее вхождение сохраняет `alpha` в поле project и подставляет `beta-local` в поле owner. При чтении `create-marker.marker.inspect.check.compare` ближайший родитель — `create-marker.marker.inspect.check`, причём последующие фрагменты вернутся к compare. Блок `base` получает руководство и общую онтологию core, раскрывает `space:/ancestors` по исходному проекту и дополняет их правилами двух владельцев. Baseline alpha содержит только описание и стиль, поэтому правила предков выдаются один раз. В `task` находятся действующие header, brief и body проверяющего. Полное чтение подходит свежей сессии без предыдущих вызовов. Для сохранённой работы уже вошедший исполнитель добавляет `--pointer /task` к `work instructions`; точный узел пакета находится по `process.yaml#/shared/worker-full/task`.

## Источники инструкций и шаблоны

Исходники `SKILL.md` имеют поля шапки `name` и `description`. Третий столбец задаёт сокращённое тело после шапки.

| Файл относительно `packages/mock-beta/` | `name` и `description` | Тело |
|---|---|---|
| `skills/verify-marker/SKILL.md` | `verify-marker` · Независимо читает файл и сравнивает его с ожиданием. | Прочитай сохранённый input. Открой compare, прочитай файл одним вызовом своего инструмента и верни path, actual и matches. |
| `skills/verify-copy/SKILL.md` | `verify-copy` · Проверяет точность двух последовательных чтений. | Прочитай один и тот же путь два раза. Свяжи первое чтение с actual, второе с repeated и сравни оба с expected. |
| `skills/compare/SKILL.md` | `compare` · Сравнивает прочитанные строки с точным ожидаемым значением. | Сравни строки побайтно в UTF-8. Сохрани значимость регистра, пробелов и завершающего перевода строки. Передай matches как boolean. |
| `skills/repeat-policy/SKILL.md` | `repeat-policy` · Возвращает сохранённые правила оформления выбранного владельца. | Приведи выданный стиль этого экземпляра и его квалифицированный путь. |

| Файл относительно `packages/mock-beta/` | Текст инструкции |
|---|---|
| `layout.md` | Рабочие автоматы лежат в workflows, типы и схемы в ontology, процедуры в skills, шаблоны выдачи в templates. |
| `instructions/ontology.md` | BETA-ONTOLOGY. Отчёт фиксирует ожидаемое и прочитанное значения и итог независимой проверки. |
| `instructions/style.md` | BETA-PACKAGE-STYLE. Пиши поля результата буквально и передавай matches как boolean. |

`packages/mock-beta/templates/verification.md`

```text
Проверка — проект {{project}}, владелец {{owner}}, вхождение {{occurrence}}.
Если общий контекст уже получен, возьми команду `flowkit work instructions`
из сохранённой работы у {{owner}} и добавь `--pointer /task`.
В зарегистрированной сессии передай её ключ через `--session`.
```

`packages/mock-beta/templates/audit.md`

```text
# Отчёт независимой проверки

Укажи работу, проверенный путь, ожидаемое значение, фактическое чтение и результат сравнения.
```

Формы работ, план и результат публикации определены в [работе beta](beta-work.md). Фактическое сохранение входа и работа исполнителя разобраны в [прогоне](trace.md).
