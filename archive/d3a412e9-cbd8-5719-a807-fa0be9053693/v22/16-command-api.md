---
id: d3a412e9-cbd8-5719-a807-fa0be9053693
version: 22
type: code-process.contract@0.7.4
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: 95b1c75c-c5a7-59c2-9ae5-1646229577cd
    version: 7
- relation: core.refines@0.3.0
  target:
    kind: note
    id: 1fef378a-52db-5628-ad88-cec35554adf4
    version: 2
- relation: core.requires@0.3.0
  target:
    kind: note
    id: fe5ddef0-6480-59c1-b034-5648938efc81
    version: 2
- relation: core.requires@0.3.0
  target:
    kind: note
    id: 6b4d30c6-c187-5be3-9bd7-204ce0058543
    version: 2
- relation: core.requires@0.3.0
  target:
    kind: note
    id: 7fad8cf5-a1eb-455a-a6bc-5f4927afdc04
    version: 2
- relation: core.requires@0.3.0
  target:
    kind: note
    id: 1dcba6d3-d348-48d7-84b1-5458cc1ce200
    version: 1
- relation: core.requires@0.3.0
  target:
    kind: note
    id: 8d978993-50d4-4b98-95f4-6b1a28d97f54
    version: 2
attributes:
  level: technical
---

# Какие команды и ответы получает агент

Дополнение к операциям материалов: [поиск `material find` и связи `material impact`](24-material-navigation.md), [дальнейший переход к прямой правке](25-file-edit.md). [Состояние поставки](../../../work/proposals/spaces/status.md) отличает спецификацию от команд, доступных в установленной версии.

Статус — спецификация целевой модели. Приведённые формы задают интерфейс локальной поставки. Короткие команды используются из рабочего каталога workspace либо после глобального `--workspace DIR`. Без параметра `--format` успешная выдача и прикладные ошибки читаются как Markdown. `--format yaml` перед командой выбирает машиночитаемый конверт. В обоих форматах пользовательский процесс получает одинаковые проверки состояния и разрешения ссылок.

## Устройство workspace

```text
flowkit init DIR
flowkit install (PACKAGE_DIR | --bundled EXACT)
flowkit project templates EXACT
flowkit project create EXACT TEMPLATE ID PATH [--language ЯЗЫК]
flowkit register INSTANCE_FILE_OR_DIR [--expected-config DIGEST]
flowkit instances
flowkit instance move ID (--parent PARENT | --root) --expected-config DIGEST
flowkit workspace sync
flowkit workspace inspect
flowkit workspace adopt --expected-schema DIGEST
flowkit operations [OPERATION]
```

`init` создаёт локальное хранилище и устанавливает рекомендуемый релиз с его зависимостями. `install` регистрирует неизменяемое содержимое конкретного каталога или выбранного точного встроенного релиза. `register` закрепляет существующий instance.yaml за ID и рабочим каталогом. При создании нового экземпляра агент может получить инструкцию экспортированного навыка, подготовить необходимые файлы средствами среды и зарегистрировать их. Дополнительная интеграция с харнессом для этого не нужна. `instances` возвращает как минимум ID, точную версию пакета, зарегистрированный путь, parent, доступный digest конфигурации и команду входа. `operations` описывает семейства операций, их публичные имена, обязательные и дополнительные поля, режим чтения/изменения, выходы, ошибки и пример вызова. Локальная справка `--help` описывает поля команды. Паспорта операций получения инструкций перечисляют применимые схемы адресов сборки, в том числе `context:project/VIEW[#/POINTER]` для объявленного view в зарегистрированном манифесте исходного проекта. [Адресация](03-address.md)

`project templates` показывает `package` и `templates` с описаниями вариантов и отдельных файлов из [декларации](01-package.md#шаблоны-проекта). Если вариантов нет, список выбора пуст. При наличии `language_question` список показывает вопрос и команду с `--language`. Без ответа `project create` возвращает тот же вопрос с `invalid_arguments`, `field: language` до записи. Агент получает ответ от человека и повторяет вызов с аргументом. Операция не читает stdin. Название или код — 1–64 символа после удаления внешних пробелов: буквы, цифры, одиночные пробелы и дефисы между словами, например `русский`, `pt-BR`. Некорректный ввод и передача языка варианту без вопроса — отказ, а не молчаливый выбор. При успехе `language` в квитанции совпадает с подстановкой. `init` создаёт общее рабочее пространство, где могут сосуществовать проекты на разных языках. `project create` создаёт файлы, **не регистрирует** их и не меняет установленный пакет. `PATH` задаёт каталог проекта относительно текущего каталога либо абсолютно, его родитель должен существовать. Допустима существующая папка с посторонними файлами. Выбирают свободный ID и не занятый регистрацией корень. Запрещены символьные ссылки на пути, пересечение с защищёнными ресурсами и замена существующих файлов, даже идентичных. Неизвестный вариант или конфликт при подготовке не оставляет новых файлов. Для действующей регистрации используют её собственную конфигурацию, не генератор.

После успешной записи ответ содержит точный `package`, `template`, `id`, `path`, список `files` и `registered: false`. Для завершения настройте авторские файлы и явные подключения, затем выполните `register PATH`. При повторе запроса используйте прежний `--request-id`. Набор записывается через общий журнал намерений: после подтверждения транзакции возможна частичная доставка на диск. При `publication_pending` устраните причину и вызовите `workspace sync`, не создавайте файлы повторно.

## Обновление действующих проектов

```text
flowkit upgrade preview --from FROM --to TO --instance ID … [--candidate ID=FILE]…
flowkit upgrade apply --from FROM --to TO --instance ID … [--candidate ID=FILE]… --expected-plan DIGEST
flowkit upgrade preview --rollback RECEIPT
flowkit upgrade apply --rollback RECEIPT --expected-plan DIGEST
```

Предпросмотр сообщает выбранные и затронутые проекты, оставленные точные источники, файловые действия и предметные блокеры. Применение принимает точный digest и возвращает receipt. Незавершённая несовместимая работа указывается отдельной причиной отказа вместе с командой её чтения. `workspace inspect` помогает проверить физический формат до смены используемой версии CLI. `workspace adopt` возвращает сведения о проверенной резервной копии и применённой адаптации известной схемы. [Пакетное обновление](19-workspace-upgrade.md) · [Совместимость workspace](20-workspace-compatibility.md) · [Встроенные релизы](21-bundled-releases.md)

## Локальные навыки агентской среды

```text
flowkit native-skills preview INSTANCE [--recursive]
flowkit native-skills sync INSTANCE [--recursive] --expected-plan DIGEST
```

Команды применяют только явно выбранные записи `native_skills` и унаследованные `space.native_skills`. `register` согласует файлы самого регистрируемого экземпляра. `preview` возвращает `plan_digest`, признак применимости, источники выбора и действия над файлами. `sync` предъявляет digest этого плана. `--recursive` включает названный экземпляр и зарегистрированных потомков, тем же флагом выбирают область в preview и sync. При изменившемся плане возвращается `stale_native_skill_plan`. При конфликте владения или изменённых байтах возвращается `native_skill_conflict`. [Локальные навыки](15-native-skill-projection.md)

## Сессия и выбор сведений

```text
flowkit session open INSTANCE [--context] [--parent SESSION] [--parent-call CALL] [--skill OCCURRENCE]
flowkit context INSTANCE [--view NAME] [--session KEY]
flowkit instructions pkg:ID@VERSION 'FILE#/POINTER' [--session KEY]
flowkit skill children|header|brief|describe INSTANCE PATH [--session KEY]
flowkit skill view INSTANCE PATH NAME [--session KEY]
flowkit skill instructions INSTANCE PATH [--pointer JSON_POINTER] [--session KEY]
flowkit diagnostic report SESSION --output FILE
```

`context` без `--view` выбирает `context.views.entry`. Обязательное отсутствие entry в выбранном контексте даёт ошибку с перечнем доступных именованных представлений. Через `instructions` можно повторить точную пакетную сборку или одну выбранную часть; путь, используемый в навигации, сохраняет соответствующую версию. `skill describe` выводит header и brief, `skill instructions` — full. `children` показывает только непосредственные документированные применения. `PATH` допускает самостоятельное имя, путь через alias или квалифицированный экспорт предка. Доступный каталог исключает необязательные `use`, чей connection alias не привязан. Прямой вызов такого пути даёт `connection_unbound`. Настроенная, но ошибочная привязка даёт ошибку цели и в каталоге, и при прямом выборе. Если внешний исполнитель начинает свою сессию, вызывающий сообщает ему достаточные входные идентификаторы, FlowKit регистрирует только предъявленный ключ и явную связь. Для сессионных команд допустим дополнительный `--parent-call CALL`, когда необходимо зафиксировать причинную связь с вызовом.

Первый ответ новой сессии автоматически содержит руководство FlowKit, маршрут проекта и применимые правила предков и самого проекта. При `session open PROJECT --parent SESSION` базу определяет зарегистрированный исходный маршрут PROJECT. `--parent` связывает сессии. Для выдачи предметной инструкции при открытии требуется явно указать `--skill`, в том числе если нужен тот же навык, который был выбран у родителя. Чтобы сразу получить предметную процедуру, новый исполнитель указывает точный путь в `session open PROJECT --parent SESSION --skill OCCURRENCE`. Родительский ключ идентифицирует исходный проект, а внешний поставщик навыка определяет рабочее применение. Для отдельного чтения или повтора исполнитель запрашивает `skill instructions INSTANCE PATH` целиком. В пакетах поставки авторские части `base` и `task` собирают применимые фундаментальные, пространственные и проектные правила, затем эффективные инструкции работы. При запросе `skill instructions INSTANCE PATH --pointer /task` возвращается только адресуемая предметная часть effective full. Такой выбор делает сам агент. Ранее открытая сессия или наличие прошлого запроса не сокращают последующий полный ответ. В отличие от адреса статического файла эта команда сохраняет фактический путь применения, ближайшего родителя и возможную замену brief. Например, после полного входа владелец `alpha` может вызвать `flowkit skill instructions alpha create-marker.marker --pointer /task --session "$S"`, а свежий исполнитель `alpha → beta` получает `flowkit skill instructions alpha create-marker.marker.inspect.check --session "$C"` целиком. Выбранный путь к отсутствующей части даёт `invalid_pointer` с адресом effective full. Синтаксис JSON Pointer и прохождение через include разобраны в [контракте представления](04-assembly.md).

## Состояние, материалы и планы

```text
flowkit work create PROJECT --title TITLE --situation TEXT [--parent WORK]
flowkit work create PROJECT --input-file FILE [--parent WORK]
flowkit work list PROJECT [--all]
flowkit work overview PROJECT
flowkit work defer PROJECT WORK --revision N --note TEXT
flowkit work show|history PROJECT WORK
flowkit work update PROJECT WORK --revision N (--situation TEXT | --input-file FILE)
flowkit work instructions PROJECT WORK [--session KEY]
flowkit work start|close|cancel PROJECT WORK --note TEXT
flowkit state INSTANCE [--state ID] [--session KEY]
flowkit state replace INSTANCE ID --revision N --input-file FILE [--session KEY]
flowkit roadmap list INSTANCE
flowkit roadmap show|next INSTANCE PLAN
flowkit roadmap add INSTANCE PLAN --revision N --input-file ITEM.yaml [--before ID]
flowkit roadmap update INSTANCE PLAN ITEM --revision N --input-file CHANGES.yaml
flowkit roadmap reorder INSTANCE PLAN ITEM --revision N (--before OTHER | --after OTHER | --first | --last)
flowkit roadmap replace INSTANCE PLAN --revision N --input-file FILE [--session KEY]
flowkit work create TARGET --workflow ID [--project SOURCE] --skill OCCURRENCE --input-file FILE (--state ID --revision N | --new-state TYPE) [--id WORK_ID] [--plan P --item I --plan-revision N]
flowkit work list TARGET [--type TYPE] [--status STATUS]
flowkit work show TARGET WORK [--state ID]
flowkit work instructions TARGET WORK [--pointer JSON_POINTER] [--state ID]
flowkit work begin TARGET WORK --revision N [--state ID] [--plan-revision N] [--input-file FILE]
flowkit work finish TARGET WORK --revision N (--result YAML | --result-file FILE) [--state ID] [--plan-revision N] [--publish-file REQUEST]
flowkit work advance TARGET WORK ACTION --revision N [--input-file FILE] [--result YAML | --result-file FILE] [--state ID] [--plan-revision N]
flowkit placement context INSTANCE --role ROLE --type TYPE
flowkit place INSTANCE DRAFT --to RELPATH --role ROLE --type TYPE --map-revision N
flowkit read INSTANCE ID@VERSION
flowkit graph INSTANCE REF [--scope current|history] [--direction incoming|outgoing|both] [--relation TYPE]
flowkit material restore INSTANCE --archive DIR --map-revision N [--include-ref ID@VERSION]…
```

Для поддерживаемых записей успешный YAML-ответ дополнительно содержит `mutation.status`. Значение `saved` подтверждает новую запись, `unchanged` подтверждает, что требуемое состояние уже достигнуто, `replayed` возвращает предметный результат исходного запроса. Для повтора с сохранённым идентификатором исходного вызова `mutation.original_call` указывает на этот вызов. Существующее поле `result` сохраняет предметные данные. Обычный Markdown сообщает исход записи и показывает сохранённый итог. Подтверждение применяется к записям работ, включая `close` и `cancel`, состояниям, планам, материалам, `instance move`, `native-skills sync` и `upgrade apply`.

Отклонённая операция возвращает `ok: false` и `error`. Для уже зафиксированного изменения с незавершённой файловой проекцией ответ содержит `ok: false`, `committed: true`, сохранённый `result` и `error.code: publication_pending`. В ошибках поле `mutation` отсутствует. [Подтверждение и восстановление](08-transaction.md)

Команды instance/work/material принимают `--session KEY`, мутации — необязательный `--request-id ID`. `--result YAML` и `--result-file PATH` взаимоисключающи. Файловая форма передаёт структурированные данные без shell quoting аргумента. В `state INSTANCE` при одном ресурсе выводится единственный документ, при нескольких — каталог имён, типов, ревизий и команд точного чтения; подбирать первый state по типу нельзя. В структурированном ответе признак `managed` определяется объявлением `workflows` для ресурса. Читаемая выдача обычного состояния сохраняет предметные поля, включая списки и вложенные значения. Для занятого управляемого слота читаемая выдача показывает ID, стадию работы и команду `work show`. Для свободного слота она сообщает, что сохранённая работа отсутствует. Сохранённые данные выбора и внутренние привязки доступны по явным командам. Именованный план можно прочитать через объявленный `resource:roadmaps/ID` в экземплярной сборке. При создании работы `TARGET` — владелец рабочего состояния, а `--project SOURCE` — исходная область разрешения навыка. По умолчанию SOURCE равен TARGET. Выбранный путь должен разрешиться в навык TARGET. `work show` возвращает команду получения инструкций по сохранённому выбору. `work instructions` сверяет привязку перед сборкой, а при изменении пакета, цепочки или обвязки возвращает `selection_changed`. Его `--pointer` имеет тот же смысл, что у `skill instructions`. `work begin` и `work finish` выбирают переход по операции и текущей стадии. `work advance` требует точное имя перехода. Предметные данные поступают в `{input?, result?}`, транспортные поля остаются в аргументах операции. [Выбор работы](12-work-lifecycle.md) · [Проверка перехода](07-state-and-workflow.md)

Для назначения в дереве работ подготовка и чтение независимы. Родитель сохраняет `assignment` через входной YAML `work create` или `work update`. Исполнитель вызывает `session open PROJECT --parent SESSION [--parent-call CALL]`, затем `work instructions PROJECT WORK --session KEY` с выданным ключом. У нового назначения в дереве активная сессия задаёт область и подтверждённую базу, а навык выбирается по сохранённой работе. Успех возвращает один полный Markdown, для YAML тот же текст находится в `result.text`. Команда чтения сохраняет предметную ревизию.

При явном `--state` команда сохраняет поведение чтения прежней workflow-записи. Без `--state` она использует назначение указанной работы из дерева, если такое назначение есть. Если в дереве по этому ID назначения нет, действует существующий поиск workflow-записи. `--pointer` сохраняет прежнюю семантику в режиме workflow; для назначения из дерева частичный запрос отклоняется. При недостающем обязательном входе, изменении привязки или отсутствии ресурса успешный Markdown не выдаётся. [Поля назначения](12-work-lifecycle.md)

`placement context` возвращает актуальную `map_revision` и разрешение на точный тип в выбранной роли. Для роли с разрешённым типом без шаблона поле YAML `template` равно `null`. При `place` предъявляется `--map-revision N`. YAML-файл `--publish-file REQUEST` содержит `draft`, `to`, `role`, `type`, `expected_map_revision` и `result_field`. Точная ссылка `{id, version}` добавляется в публикуемый результат по ключу `result_field` до его проверки. Диспетчер читает переданные входные файлы и включает исходные байты в отпечаток request ID. [Размещение и составная публикация](09-material-graph.md)

Ответ `state` сообщает разрешённые workflows каждого показанного слота и доступные создаваемые типы из `resources.state_types` с их workflows. Каталог слотов сохраняет команды точного чтения. При одном документе по-прежнему выводится сам документ. Если создаваемых типов нет, читаемая выдача прямо сообщает об этом, чтобы агент мог выбрать объявленный слот.

Читаемый ответ `work show` показывает назначение, результат и дополнительные сохранённые предметные поля работы, включая вложенные значения. Поле стадии выбирается фактической привязкой workflow и отражается в краткой сводке. Идентификаторы, сведения о закреплённом workflow и навыке и привязка плана видны в предусмотренных для них частях ответа и в структурированном значении работы.

`material restore` индексирует текущие редакции из карты и их точные зависимости по указанному архиву. Каждый `--include-ref ID@VERSION` добавляет явный корень. Команда сохраняет ревизию карты и возвращает число проверенных и восстановленных редакций и размещений. [Восстановление редакций](18-material-restore.md)

Для архива забота об изменении идентичностей выделяется в операции `material move`, `material rename` и `material lineage`, доступные через список операций. Их входы различаются: точный прежний материал и новая разрешённая роль/путь для переноса, новое название и ожидаемая версия для переименования, списки точных `from/to` плюс `split|merge|replacement` для записи происхождения. Операция изменения никогда не заменяет версию соседним `latest`. Паспорт операции содержит конкретную форму аргументов до её выполнения.

Полные формы и проверяемые условия приведены в [управлении планом](11-roadmap.md) и [создании работы](12-work-lifecycle.md).

## Машинный ответ и повтор

Успех — `{ok: true, result: ...}`, прикладная ошибка — `{ok: false, error: {code, message, ...}}`. Код процесса равен нулю для обычного успеха и отличен от нуля при ошибке. Если операция уже зафиксирована, но публикация её файлов требует вмешательства, конверт имеет `ok: false`, `committed: true`, сохранённый `result`, `error.code: publication_pending` и pending paths. Это позволяет клиенту выбрать восстановление, не выполняя предметный переход вторично. Неверные аргументы или формат, неизвестный ID, ошибка адреса, неоднозначность, несовместимая схема, stale revision, busy и конфликт request ID различимы по стабильному `error.code`. Для `stale_revision` при CAS карты ошибка содержит `resource: material_map`, `expected_revision` и `actual_revision`. Коды `unknown_role`, `placement_not_allowed` и `placement_type_not_allowed` различают нарушения правил размещения. `selection_owner_mismatch` описывает несовпадение владельца при создании работы, `selection_changed` — изменившийся сохранённый выбор, а `transition_unavailable` — недоступный переход в фактической стадии. Сообщение указывает проблемное поле, фактическое значение либо ID и допустимое исправление, если оно следует из реестра. Длинные технические записи доступны по явному запросу, обычный ответ сообщает результат и актуальные действия.

Повтор с исходным `--request-id`, теми же определяющими эффект аргументами и байтами входных файлов возвращает сохранённый предметный результат. Для повтора можно указать новую сессию, другой `--parent-call` или формат вывода. Повтор журналируется со ссылкой на исходный вызов. [Транзакция и повтор](08-transaction.md)

Python-facade использует тот же диспетчер: `execute(command, argv, format)` отдаёт выходной код, stdout, stderr и структурированный результат. Публичный командный обработчик получает одну и ту же нормализованную операцию независимо от CLI или Python; разрешение scoped addresses и проверка CAS не распределяются по отдельным сокращениям. Буквальный stdout исторической команды и возможность физически подтвердить его доставку разобраны в [контракте сессии](10-session-journal.md).

## Работа вне движка

Тексты навыков, карта, заметки и объявленные шаблоны читаются в локальном редакторе и допускают ручную предметную работу. Гарантии согласованной публикации, контроля версий и журнала появляются при использовании соответствующей операции или после явной сверки импортированных результатов. Опциональные роли `inbox` и `tmp` выделяются владельцем экземпляра. Неразобранная обратная связь сохраняется: очистка временного каталога не удаляет содержимое inbox и не переводит заметку в обработанные без явного решения. Политика маршрутизации и сроки хранения обработанных обращений остаются задачей конкретного пакета. Дистрибутив и его локальные зависимости должны позволять установку и чтение установленного workspace без обращения к сети. Автоматический распределённый обмен и внешние интеграции новых расширений относятся к последующему развитию.

Для [обезличенного перечня операций](../semantic/diagnostic-delivery.md) используйте `flowkit diagnostic report SESSION --summary --output report.md`. Без `--summary` запрос сохраняет прежний полный отчёт.
