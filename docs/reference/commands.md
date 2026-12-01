---
type: core.note@0.1.5
id: d3a412e9-cbd8-5719-a807-fa0be9053693
version: 1
relations:
- relation: core.part_of@0.1.5
  target: {kind: note, id: 95b1c75c-c5a7-59c2-9ae5-1646229577cd, version: 1}
- relation: core.refines@0.1.5
  target: {kind: note, id: 1fef378a-52db-5628-ad88-cec35554adf4, version: 1}
- relation: core.requires@0.1.5
  target: {kind: note, id: fe5ddef0-6480-59c1-b034-5648938efc81, version: 1}
---

# Какие команды и ответы получает агент

Статус — спецификация целевой модели. Приведённые формы задают интерфейс локальной поставки. Короткие команды используются из рабочего каталога workspace либо после глобального `--workspace DIR`. Без параметра `--format` успешная выдача и прикладные ошибки читаются как Markdown. `--format yaml` перед командой выбирает машиночитаемый конверт. В обоих форматах пользовательский процесс получает одинаковые проверки состояния и разрешения ссылок.

## Устройство workspace

```text
flowkit init DIR
flowkit install PACKAGE_DIR
flowkit register INSTANCE_FILE_OR_DIR [--expected-config DIGEST]
flowkit instances
flowkit instance move ID (--parent PARENT | --root) --expected-config DIGEST
flowkit workspace sync
flowkit operations [OPERATION]
```

`init` создаёт локальное хранилище и устанавливает включённую в поставку точную версию core. `install` регистрирует неизменяемое содержимое конкретного каталога. `register` закрепляет существующий instance.yaml за ID и рабочим каталогом. При создании нового экземпляра агент может получить инструкцию экспортированного навыка, подготовить необходимые файлы средствами среды и зарегистрировать их. Дополнительная интеграция с харнессом для этого не нужна. `instances` возвращает как минимум ID, точную версию пакета, зарегистрированный путь, parent, доступный digest конфигурации и команду входа. `operations` описывает семейства операций, их публичные имена, обязательные и дополнительные поля, режим чтения/изменения, выходы, ошибки и пример вызова. Любая CLI-команда имеет локальную справку `--help`.

## Сессия и выбор сведений

```text
flowkit session open INSTANCE [--context] [--parent SESSION] [--parent-call CALL]
flowkit context INSTANCE [--view NAME] [--session KEY]
flowkit instructions pkg:ID@VERSION 'FILE#/POINTER' [--session KEY]
flowkit skill children|header|brief|describe|instructions INSTANCE PATH [--session KEY]
flowkit diagnostic report SESSION --output FILE
```

`context` без `--view` выбирает `context.views.entry`. Обязательное отсутствие entry в выбранном контексте даёт ошибку с перечнем доступных именованных представлений. Через `instructions` можно повторить точную пакетную сборку или одну выбранную часть; путь, используемый в навигации, сохраняет соответствующую версию. `skill describe` выводит header и brief, `skill instructions` — full. `children` показывает только непосредственные документированные применения. `PATH` допускает самостоятельное имя, путь через alias или квалифицированный экспорт предка. Если внешний исполнитель начинает свою сессию, вызывающий сообщает ему достаточные входные идентификаторы; FlowKit регистрирует только предъявленный ключ и явную связь. Для сессионных команд допустим дополнительный `--parent-call CALL`, когда необходимо зафиксировать причинную связь с вызовом.

## Состояние, материалы и планы

```text
flowkit state INSTANCE [--state ID] [--session KEY]
flowkit state replace INSTANCE ID --revision N --input-file FILE [--session KEY]
flowkit roadmap list INSTANCE
flowkit roadmap show|next INSTANCE PLAN
flowkit roadmap add INSTANCE PLAN --revision N --input-file ITEM.yaml [--before ID]
flowkit roadmap update INSTANCE PLAN ITEM --revision N --input-file CHANGES.yaml
flowkit roadmap reorder INSTANCE PLAN ITEM --revision N (--before OTHER | --after OTHER | --first | --last)
flowkit roadmap replace INSTANCE PLAN --revision N --input-file FILE [--session KEY]
flowkit work create INSTANCE --workflow ID --skill PATH --input-file FILE (--state ID --revision N | --new-state TYPE) [--id WORK_ID] [--plan P --item I --plan-revision N]
flowkit work list INSTANCE [--type TYPE] [--status STATUS]
flowkit work show INSTANCE WORK [--state ID]
flowkit work begin INSTANCE WORK --revision N [--state ID] [--plan-revision N]
flowkit work finish INSTANCE WORK --revision N --result YAML [--state ID] [--plan-revision N] [--publish-file REQUEST]
flowkit work advance INSTANCE WORK ACTION --revision N [--result YAML] [--state ID] [--plan-revision N]
flowkit placement context INSTANCE --role ROLE --type TYPE
flowkit place INSTANCE DRAFT --to RELPATH --role ROLE --type TYPE
flowkit read INSTANCE ID@VERSION
flowkit graph INSTANCE REF [--scope current|history] [--direction incoming|outgoing|both] [--relation TYPE]
```

Команды instance/work/material принимают `--session KEY`, мутации — необязательный `--request-id ID`. Валидное содержимое вместо inline `--result YAML` можно передать взаимоисключающим `--result-file PATH`. Structured файл позволяет избежать ошибок shell quoting. В `state INSTANCE` при одном ресурсе выводится единственный документ, при нескольких — каталог имён, типов, ревизий и команд точного чтения; подбирать первый state по типу нельзя. Именованный план можно прочитать через объявленный `resource:roadmaps/ID` в экземплярной сборке. `--publish-file REQUEST` задаёт `draft`, `to`, `role`, `type` и поле результата для точной ссылки размещения. Диспетчер читает байты черновика до валидации запроса и включает их в отпечаток request ID.

Для архива забота об изменении идентичностей выделяется в операции `material move`, `material rename` и `material lineage`, доступные через список операций. Их входы различаются: точный прежний материал и новая разрешённая роль/путь для переноса, новое название и ожидаемая версия для переименования, списки точных `from/to` плюс `split|merge|replacement` для записи происхождения. Операция изменения никогда не заменяет версию соседним `latest`. Паспорт операции содержит конкретную форму аргументов до её выполнения.

Полные формы и проверяемые условия приведены в [управлении планом](../../process/knowledge/contracts/technical/11-roadmap.md) и [создании работы](../../process/knowledge/contracts/technical/12-work-lifecycle.md).

## Машинный ответ и повтор

Успех — `{ok: true, result: ...}`, прикладная ошибка — `{ok: false, error: {code, message, ...}}`. Код процесса равен нулю для обычного успеха и отличен от нуля при ошибке. Если операция уже зафиксирована, но публикация её файлов требует вмешательства, конверт имеет `ok: false`, `committed: true`, сохранённый `result`, `error.code: publication_pending` и pending paths. Это позволяет клиенту выбрать восстановление, не выполняя предметный переход вторично. Неверные аргументы/формат, неизвестный ID, ошибка адреса, неоднозначность, несовместимая schema, stale revision, busy и конфликт request ID различимы по стабильному `error.code`. Сообщение указывает проблемное поле, фактическое значение либо ID и допустимое исправление, если оно следует из реестра. Длинные технические записи доступны по явному запросу, обычный ответ сообщает результат и актуальные действия.

Python-facade использует тот же диспетчер: `execute(command, argv, format)` отдаёт выходной код, stdout, stderr и структурированный результат. Публичный командный обработчик получает одну и ту же нормализованную операцию независимо от CLI или Python; разрешение scoped addresses и проверка CAS не распределяются по отдельным сокращениям. Буквальный stdout исторической команды и возможность физически подтвердить его доставку разобраны в [контракте сессии](../../process/knowledge/contracts/technical/10-session-journal.md).

## Работа вне движка

Тексты навыков, карта, заметки и объявленные шаблоны читаются в локальном редакторе и допускают ручную предметную работу. Гарантии согласованной публикации, контроля версий и журнала появляются при использовании соответствующей операции или после явной сверки импортированных результатов. Опциональные роли `inbox` и `tmp` выделяются владельцем экземпляра. Неразобранная обратная связь сохраняется: очистка временного каталога не удаляет содержимое inbox и не переводит заметку в обработанные без явного решения. Политика маршрутизации и сроки хранения обработанных обращений остаются задачей конкретного пакета. Дистрибутив и его локальные зависимости должны позволять установку и чтение установленного workspace без обращения к сети. Автоматический распределённый обмен и внешние интеграции новых расширений относятся к последующему развитию.
