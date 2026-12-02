---
id: b8e25d85-cd76-5d39-8a6b-3d35a71c7133
version: 4
type: core.note@0.1.5
relations:
- relation: core.part_of@0.1.5
  target:
    kind: note
    id: 75944aaa-014d-5f76-8ac6-ec7b20d1b49a
    version: 5
---

# Какие вызовы подтверждают полный проход от назначения до сохранённого результата?

*Спецификация целевой поставки.*

Этот прогон начинается с пустых слотов и планов из [alpha](alpha-work.md) и [beta](beta-work.md). Исполняющий тест материализует виртуальные файлы всех заметок в чистом каталоге. Временные пути `/tmp/flowkit-fixture-blue.txt`, `/tmp/flowkit-fixture-green.txt` и `/tmp/flowkit-fixture-red.txt` выделены для этого прогона. BLUE и GREEN изначально отсутствуют, RED содержит ровно `RED-OLD`. Файлы создают и проверяют агенты средствами своей среды. Любое чтение FlowKit относится только к его собственным ресурсам и инструкциям.

## Фактические входы и результаты

`requests/blue.yaml`

```yaml
path: /tmp/flowkit-fixture-blue.txt                  # Выбирает временный файл первой работы.
marker: BLUE                                       # Назначает точные байты UTF-8.
```

`requests/green.yaml`

```yaml
path: /tmp/flowkit-fixture-green.txt                 # Выбирает отдельный файл второй работы.
marker: GREEN                                      # Назначает независимую метку.
```

`requests/red.yaml`

```yaml
path: /tmp/flowkit-fixture-red.txt                   # Назначает существующий файл повторной записи.
previous: RED-OLD                                  # Требует сверить старое значение.
marker: RED-NEW                                    # Назначает новые байты.
reason: Обновить демонстрационную метку             # Сохраняет основание в задании.
```

`requests/blue-audit.yaml`

```yaml
path: /tmp/flowkit-fixture-blue.txt                  # Передаёт значение path от blue-1.
expected: BLUE                                     # Переносит назначенную marker в expected.
origin:                                            # Сохраняет переход от исходной работы к исполнителю.
  project: alpha                                   # Идентифицирует проект исходной работы.
  work: blue-1                                     # Идентифицирует исходную работу alpha.
  occurrence: create-marker.marker.inspect.check  # Фиксирует путь передачи для сверки с work.skill.
```

`requests/green-audit.yaml`

```yaml
path: /tmp/flowkit-fixture-green.txt                 # Передаёт значение path от green-1.
expected: GREEN                                    # Переносит назначенную marker в expected.
origin:                                            # Сохраняет переход от исходной работы к исполнителю.
  project: alpha                                   # Идентифицирует проект исходной работы.
  work: green-1                                    # Идентифицирует исходную работу.
  occurrence: create-marker.marker.inspect.check-copy # Выбирает внешнее применение двух чтений.
```

`requests/red-audit.yaml`

```yaml
path: /tmp/flowkit-fixture-red.txt                   # Передаёт точный файл повторной записи.
expected: RED-NEW                                  # Проверяет новое значение.
origin:                                            # Сохраняет переход от исходной работы к исполнителю.
  project: alpha                                   # Идентифицирует проект исходной работы.
  work: red-1                                      # Привязывает факт чтения к повторной записи.
  occurrence: revise-marker.marker.inspect.check  # Даёт другому агенту ветвь изменения.
```

`requests/blue-audit-result.yaml`

```yaml
path: /tmp/flowkit-fixture-blue.txt                  # Возвращает прочитанный путь.
actual: BLUE                                       # Возвращает фактические байты.
matches: true                                      # Передаёт итог независимого сравнения.
```

`requests/green-audit-result.yaml`

```yaml
path: /tmp/flowkit-fixture-green.txt                 # Идентифицирует файл обоих чтений.
actual: GREEN                                      # Фиксирует первый результат.
repeated: GREEN                                    # Фиксирует второй результат.
matches: true                                      # Подтверждает совпадение обоих чтений.
```

`requests/green-first-read.yaml`

```yaml
observed: GREEN                                    # Передаёт первое фактическое наблюдение для read-again.
```

`requests/green-first-invalid.yaml`

```yaml
observed: true                                     # Проверяет отказ схемы, требующей строку.
```

`requests/red-audit-result.yaml`

```yaml
path: /tmp/flowkit-fixture-red.txt                   # Возвращает выбранный файл.
actual: RED-NEW                                    # Фиксирует прочитанное новое значение.
matches: true                                      # Подтверждает итог проверки.
```

`requests/blue-result.yaml`

```yaml
path: /tmp/flowkit-fixture-blue.txt                  # Возвращает путь из ответа beta.
actual: BLUE                                       # Берёт фактическое значение beta.
verified: true                                     # Переносит значение matches.
```

`requests/green-result.yaml`

```yaml
path: /tmp/flowkit-fixture-green.txt                 # Возвращает путь второго исполненного задания.
actual: GREEN                                      # Возвращает принятое чтение.
verified: true                                     # Переносит согласованный факт проверки.
```

`requests/red-result.yaml`

```yaml
path: /tmp/flowkit-fixture-red.txt                   # Возвращает проверенный путь изменения.
actual: RED-NEW                                    # Сохраняет принятое новое значение.
previous: RED-OLD                                  # Сохраняет прочитанное до изменения значение.
verified: true                                     # Подтверждает обе проверки.
```

`requests/blue-mismatch.yaml`

```yaml
path: /tmp/flowkit-fixture-blue.txt                  # Выбирает фактически проверенный файл.
actual: BLUE                                       # Значение подходит формату результата.
verified: false                                    # Ложное поле направляет вызов к отказу guard.
```

`requests/blue-audit-publish.yaml`

```yaml
draft: requests/blue-audit.md                       # Читает исходный отчёт от cwd фикстуры.
to: materials/blue-audit.md                        # Выбирает путь внутри beta-local.
role: audits                                       # Применяет разрешение каталога и точного типа.
type: mock-beta.audit@0.2.0                         # Проверяет шапку и предметные поля отчёта.
expected_map_revision: 1                           # Проверяет текущий снимок карты до фиксации.
result_field: report                               # Вставляет точную ссылку в аргумент результата.
```

`requests/blue-audit-stale-publish.yaml`

```yaml
draft: requests/blue-audit.md                       # Использует тот же действительный отчёт.
to: materials/blue-audit.md                        # Выбирает то же разрешённое назначение.
role: audits                                       # Оставляет разрешение публикации тем же.
type: mock-beta.audit@0.2.0                         # Оставляет определение типа тем же.
expected_map_revision: 2                           # Указывает несовпадающую версию исходной карты.
result_field: report                               # Оставляет имя итоговой ссылки тем же.
```

## Загрузка и чтение

Из корня фикстуры `fk` обозначает следующую shell-функцию. Ключи `$main` и `$worker` принимают фактически возвращённые команды открытия сессии.

```bash
fk() {
  command flowkit --workspace "$fixture_workspace" "$@"
}
flowkit init "$fixture_workspace"
fk install packages/mock-beta
fk install packages/mock-alpha
fk register instances/mock-root
fk register instances/mock-branch
fk register instances/beta-mirror
fk register instances/beta-local
fk register instances/alpha
fk session open alpha --context
```

Инициализация предоставляет `core@0.2.0`. Первая сессия открывается для главного агента. Начальная выдача по порядку включает вход core, ROOT-SHARED, BRANCH-SHARED, ALPHA-PROJECT, ALPHA-STYLE, ALPHA-ONTOLOGY, заголовок `create-marker` с `marker` и `summarize`, два свободных слота и статусы пунктов плана на их текущих ревизиях, BETA-LOCAL-STYLE и BETA-MIRROR-STYLE. Назначений в слотах ещё нет. Эти чтения подтверждают пригодность навигации и происхождение фрагментов.

```bash
fk instructions pkg:core@0.2.0 'extension.yaml#/context/views/ontology' --session "$main"
fk instructions pkg:mock-alpha@0.2.0 'extension.yaml#/context/views/catalog' --session "$main"
fk instructions pkg:mock-alpha@0.2.0 'extension.yaml#/context/views/styles' --session "$main"
fk context alpha --view dashboard --session "$main"
fk skill instructions alpha mock-root::rules --session "$main"
fk skill instructions alpha mock-branch::rules --session "$main"
fk skill children alpha create-marker --session "$main"
fk skill children alpha create-marker.marker --session "$main"
fk skill children alpha create-marker.marker.inspect --session "$main"
fk skill describe alpha marker --session "$main"
fk skill describe alpha create-marker.marker --session "$main"
fk skill describe alpha inspect --session "$main"
fk skill describe alpha create-marker.marker.inspect --session "$main"
fk skill describe alpha revise-marker.marker.inspect --session "$main"
fk skill describe alpha create-marker.marker.inspect.check --session "$main"
fk skill instructions alpha create-marker.marker --session "$main"
fk state alpha --session "$main"
fk roadmap next alpha release --session "$main"
```

| Выбор | Наблюдаемая выдача |
|---|---|
| Точная онтология core | Выбранная часть core с `core.note@0.2.0` и шестью отношениями. |
| Каталог alpha | Шесть самостоятельных путей и два экспорта с разными квалификациями. |
| `styles` и `dashboard` | В первом выводе ALPHA-PACKAGE-STYLE и ALPHA-STYLE. Во втором два свободных слота, три статуса planned, их ревизии 1 и beta-стили из двух hop. |
| `mock-root::rules` и `mock-branch::rules` | Один исходник пакета, разные instance-стили ROOT-STYLE и BRANCH-STYLE. |
| Три вызова `children` | Сначала `marker` и `summarize`, затем `prepare` и `inspect`, далее `check` и `check-copy`. Связь второго проверяющего отсутствует, поэтому каталог пропускает `mirror-check`. |
| `describe marker` и `describe inspect` | Самостоятельные контракты с буквальными полями I/O. |
| `describe …marker.inspect` | Ближайший `marker` с MODE-CREATE либо MODE-REVISE. После parent снова действует путь inspect. |
| Внешний `describe …inspect.check` | Заголовок beta с ребёнком compare, контракт beta и ALPHA-HANDOFF из обвязки alpha. |
| `instructions …marker` | Действующие header, brief и тело marker, включая условие первичной записи. |
| `state alpha` | Список `mark-blue`, `mark-green`, `revise-red`, `verification-checkpoint` с независимыми ревизиями 1. |
| `roadmap next alpha release` | Первый доступный пункт `blue`, план revision 1. |

Зафиксированные state/roadmap документы `alpha` после всех чтений совпадают с исходными байтами. Невложенное имя `inspect` доступно само по себе. В журнале каталогов показанные метаданные имеют селекторы фронтматтера, а тело marker входит только в явно запрошенное full.

## Основной агент и первая передача

```bash
fk work create alpha --workflow create-marker --skill create-marker --input-file requests/blue.yaml --state mark-blue --revision 1 --id blue-1 --plan release --item blue --plan-revision 1 --session "$main"
fk work create alpha --workflow create-marker --skill create-marker --input-file requests/green.yaml --state mark-green --revision 1 --id green-1 --plan release --item green --plan-revision 2 --session "$main"
fk work show alpha blue-1 --state mark-blue --session "$main"
fk work begin alpha blue-1 --state mark-blue --revision 2 --session "$main"
fk work begin alpha green-1 --state mark-green --revision 2 --session "$main"
fk skill instructions alpha create-marker.marker.prepare --pointer /task --session "$main"
```

После обеих регистраций каждый выбранный слот имеет revision 2 и статус ready, общий `release` имеет revision 3 и два активных пункта. `work show` возвращает сохранённые `path`, `marker`, `create-marker`, точный пакет и доступное начало. После `begin` каждый слот имеет revision 3 и `status: executing`. План остаётся revision 3. Главный агент следует `prepare`, создаёт оба файла с ожидаемыми байтами без завершающего перевода строки и по явным правилам готовит YAML двух проверок.

```bash
fk work create beta-local --workflow verify-marker --project alpha --skill create-marker.marker.inspect.check --input-file requests/blue-audit.yaml --state verify-blue --revision 1 --id blue-check --plan checks --item blue --plan-revision 1 --session "$main"
fk work create beta-local --workflow verify-copy --project alpha --skill create-marker.marker.inspect.check-copy --input-file requests/green-audit.yaml --state verify-green --revision 1 --id green-check --plan checks --item green --plan-revision 2 --session "$main"
```

У `beta-local` оба состояния имеют revision 2 и статус ready, `checks` — revision 3 с активными `blue` и `green`. Пункт `red` ждёт `blue`. В `work.skill` работ beta сохранены `project: alpha`, `owner: beta-local`, `package: mock-beta@0.2.0`, фактический `occurrence` и определение `verify-marker` или `verify-copy`. `work.process_definition` закрепляет пакетный адрес workflow. У BLUE цепочка `work.skill.bindings` фиксирует локальные применения `marker` и `inspect`, запись `{kind: connection, owner: alpha, alias: verifier, target: beta-local}` и конечное `use` по `pkg:mock-alpha@0.2.0/process.yaml#/skills/inspect/use/check`. В `input.origin` агент передаёт исходный проект, ID его работы и тот же путь применения. Workflow проверяет соответствие в `begin`. Агент передаёт независимому исполнителю workspace, проект вызова `alpha`, ключ родителя `$main`, точные ID ожидающих проверок и их state. Исполнитель использует собственную сессию.

### Исполнитель

```bash
fk session open alpha --parent "$main"
fk work show beta-local blue-check --state verify-blue --session "$worker"
fk work instructions beta-local blue-check --state verify-blue --session "$worker"
fk work instructions beta-local blue-check --state verify-blue --pointer /task --session "$worker"
fk skill instructions alpha create-marker.marker.inspect.check.compare --pointer /task --session "$worker"
fk work begin beta-local blue-check --state verify-blue --revision 2 --session "$worker"
fk placement context beta-local --role audits --type mock-beta.audit@0.2.0 --session "$worker"
fk work finish beta-local blue-check --state verify-blue --revision 3 --plan-revision 3 --result-file requests/blue-audit-result.yaml --publish-file requests/blue-audit-stale-publish.yaml --session "$worker"
fk work finish beta-local blue-check --state verify-blue --revision 3 --plan-revision 3 --result-file requests/blue-audit-result.yaml --publish-file requests/blue-audit-publish.yaml --request-id fixture-blue-audit-finish --session "$worker"
fk work show beta-local green-check --state verify-green --session "$worker"
fk work instructions beta-local green-check --state verify-green --pointer /task --session "$worker"
fk skill instructions alpha create-marker.marker.inspect.check-copy.compare --pointer /task --session "$worker"
fk work begin beta-local green-check --state verify-green --revision 2 --session "$worker"
fk work finish beta-local green-check --state verify-green --revision 3 --plan-revision 4 --result-file requests/green-audit-result.yaml --session "$worker"
fk work advance beta-local green-check read-again --state verify-green --revision 3 --input-file requests/green-first-invalid.yaml --session "$worker"
fk work advance beta-local green-check read-again --state verify-green --revision 3 --input-file requests/green-first-read.yaml --session "$worker"
fk work finish beta-local green-check --state verify-green --revision 4 --plan-revision 4 --result-file requests/green-audit-result.yaml --session "$worker"
```

Открытие возвращает отдельный `$worker` с явным родителем `$main`. Первый запрос инструкций исполнителя применяет полный `worker-full` в свежей сессии, которую открыли без `--context`. Работа с `beta-local` в этой сессии проходит по объявленной связи `alpha → verifier`. `work show beta-local blue-check` возвращает `expected: BLUE` и полный путь в закреплённом `work.skill.occurrence`. Команда `work instructions` берёт именно это сохранённое применение. В полной инструкции check сначала выдаются руководство и онтология core, ROOT-SHARED и BRANCH-SHARED, затем ALPHA-PROJECT и ALPHA-STYLE из проекта вызова, BETA-LOCAL-STYLE, BETA-ONTOLOGY и BETA-PACKAGE-STYLE из области исполнителя. Шаблон сообщает «Проверка — проект alpha, владелец beta-local, вхождение create-marker.marker.inspect.check». Затем выводятся действующие header, brief с ALPHA-HANDOFF и тело check. Повторный запрос с `--pointer /task` выдаёт только эти три части, включая ALPHA-HANDOFF из заменённого brief. Для compare родитель — фактический check, режим — SINGLE. У второй работы тот же проект вызова и владелец, поэтому исполнитель повторяет только `/task` сохранённого `check-copy`. Точечный запрос `create-marker.marker.inspect.check-copy.compare --pointer /task` открывает непосредственное применение этого проверяющего с режимом DOUBLE.

После begin исполнитель читает BLUE и готовит отчёт. Placement context показывает `map_revision: 1` и шаблон `audits`. Вызов с несовпадающей ожидаемой ревизией карты даёт конфликт и сохраняет `verify-blue` revision 3, `checks` revision 3, карту beta revision 1. Вторая команда фиксирует работу, пункт плана, отчёт и карту вместе. `work.result.report` и `plan_item.result.report` содержат одну точную ссылку `{id, version: 1}`. Её ID используется ниже как `$audit_id`.

В ветви GREEN исполнитель читает файл после begin. Попытка завершить работу со стадии `executing` отклоняется. Попытка перейти к повторному чтению с `observed: true` отклоняется схемой `argument_schema`. Слот остаётся revision 3. После принятого `read-again` исполнитель читает файл второй раз и сохраняет оба значения. Успешные возвраты `blue-check` и `green-check` дают состояния done revision 4 и done revision 5, план `checks` revision 5 и карту beta revision 2. Главному агенту передаются ID работ и фактические результаты.

### Принятие и конфликт плана

```bash
fk work show beta-local blue-check --state verify-blue --session "$main"
fk work show beta-local green-check --state verify-green --session "$main"
fk work finish alpha blue-1 --state mark-blue --revision 3 --plan-revision 3 --result-file requests/blue-mismatch.yaml --session "$main"
fk work finish alpha blue-1 --state mark-blue --revision 3 --plan-revision 3 --result-file requests/blue-result.yaml --request-id fixture-blue-finish --session "$main"
fk work finish alpha green-1 --state mark-green --revision 3 --plan-revision 3 --result-file requests/green-result.yaml --session "$main"
fk roadmap show alpha release --session "$main"
fk work finish alpha green-1 --state mark-green --revision 3 --plan-revision 4 --result-file requests/green-result.yaml --session "$main"
fk work finish alpha blue-1 --state mark-blue --revision 3 --plan-revision 3 --result-file requests/blue-result.yaml --request-id fixture-blue-finish --session "$main"
fk roadmap next alpha release --session "$main"
fk skill instructions alpha create-marker.summarize --pointer /task --session "$main"
```

| Действие | Предметный итог |
|---|---|
| Прочитать обе проверки | Совпадение и поля ответа берутся из сохранённого результата beta. |
| Передать `verified: false` для blue | Ошибка guard. Слот revision 3, план revision 3. |
| Принять blue с request ID | `mark-blue` revision 4, пункт blue done, `release` revision 4, green ещё active. |
| Принять green со старой revision плана | Ошибка CAS плана. `mark-green` revision 3, план revision 4. |
| Прочитать план и принять green с revision 4 | `mark-green` revision 4, green done, план revision 5. |
| Повторить исходный blue-finish | Возврат результата первоначального вызова. Текущий план остаётся revision 5, текущий слот blue revision 4. |
| Запросить следующий пункт | `release-gate` доступен после двух зависимостей. Запрос сохраняет документы. |
| Запросить summarize | Выдача инструкций применения без изменения работ и плана. |

## Повторная запись и отдельный курсор

```bash
fk work create alpha --workflow revise-marker --skill revise-marker --input-file requests/red.yaml --state revise-red --revision 1 --id red-1 --plan revisions --item red --plan-revision 1 --session "$main"
fk work begin alpha red-1 --state revise-red --revision 2 --session "$main"
fk skill instructions alpha revise-marker.marker --pointer /task --session "$main"
fk work create beta-local --workflow verify-marker --project alpha --skill revise-marker.marker.inspect.check --input-file requests/red-audit.yaml --state verify-red --revision 1 --id red-check --plan checks --item red --plan-revision 5 --session "$main"
fk work show beta-local red-check --state verify-red --session "$worker"
fk work instructions beta-local red-check --state verify-red --pointer /task --session "$worker"
fk skill instructions alpha revise-marker.marker.inspect.check.compare --pointer /task --session "$worker"
fk work begin beta-local red-check --state verify-red --revision 2 --session "$worker"
fk work finish beta-local red-check --state verify-red --revision 3 --plan-revision 6 --result-file requests/red-audit-result.yaml --session "$worker"
fk work show beta-local red-check --state verify-red --session "$main"
fk work finish alpha red-1 --state revise-red --revision 3 --plan-revision 2 --result-file requests/red-result.yaml --session "$main"
fk roadmap show alpha revisions --session "$main"
```

После чтения `revise-marker.marker` главный агент сверяет `RED-OLD` перед заменой на `RED-NEW`. Только после успешной записи он создаёт `red-check`. Исполнитель независимо читает новый текст между своими begin и finish. `verify-red` завершается revision 4, `checks` доходит до revision 7. Итог alpha даёт `revise-red` revision 4 и план `revisions` revision 3 с `current: stop`, `next: null`, пунктом `red` done и точным результатом. Общий `release` остаётся revision 5.

## Материалы и проверка версии

`requests/blue-audit.md` — черновик исполнителя с полной шапкой. Его тело после шапки сообщает, что сохранённая работа `blue-check` независимо прочитала BLUE по указанному пути и сравнила его с переданным ожиданием.

```yaml
type: mock-beta.audit@0.2.0                         # Выбирает проверяемый вид отчёта.
attributes:                                        # Содержит типизированные сведения результата.
  work: blue-check                                 # Связывает отчёт с фактическим исполнением.
  path: /tmp/flowkit-fixture-blue.txt                # Фиксирует источник прочитанных байтов.
  expected: BLUE                                   # Сохраняет переданное ожидание.
  actual: BLUE                                     # Сохраняет прочитанное значение.
  matches: true                                    # Фиксирует итог.
relations:                                         # Описывает точные ссылки и их семантику.
  - relation: core.about@0.2.0                     # Связывает отчёт с проектом записи.
    target: {kind: instance, id: alpha}            # Адресует проект без версии.
```

```bash
fk read beta-local "$audit_id@1" --session "$worker"
```

`$audit_id` взят из `report.id` успешного составного finish BLUE. Карта beta имеет revision 2, путь `materials/blue-audit.md`, роль `audits` и точную ссылку отчёта. В `requests/blue-evidence.md` используется следующая шапка. При материализации тест ставит выданный ID отчёта вместо строкового `AUDIT_ID`; тело сообщает итог записи BLUE и подтверждение независимого исполнителя.

```yaml
type: mock-alpha.evidence@0.2.0                     # Выбирает предметную схему свидетельства.
attributes:                                        # Содержит типизированные сведения результата.
  path: /tmp/flowkit-fixture-blue.txt                # Совпадает с сохранённым work.result.
  actual: BLUE                                     # Фиксирует принятые байты.
  verified: true                                   # Сохраняет факт проверки.
relations:                                         # Описывает точные ссылки и их семантику.
  - relation: mock-alpha.checked_by@0.2.0            # Ссылается на принятую проверку.
    target: {kind: note, id: AUDIT_ID, version: 1}  # Закрепляет реальную редакцию из связанного экземпляра.
```

```bash
fk placement context alpha --role evidence --type mock-alpha.evidence@0.2.0 --session "$main"
fk placement context alpha --role incoming --type mock-beta.audit@0.2.0 --session "$main"
fk place alpha requests/blue-evidence.md --to materials/blue-evidence.md --role evidence --type mock-alpha.evidence@0.2.0 --map-revision 1 --session "$main"
fk place alpha requests/blue-evidence.md --to materials/blue-evidence-copy.md --role evidence --type mock-alpha.evidence@0.2.0 --map-revision 1 --session "$main"
fk read alpha "$evidence_id@1" --session "$main"
fk graph alpha "$evidence_id@1" --direction outgoing --relation mock-alpha.checked_by@0.2.0 --session "$main"
```

Placement context для `evidence` возвращает `map_revision: 1` и шаблон типа alpha. Запрос роли `incoming` подтверждает доступность импортированного типа beta. `$evidence_id` берётся из ответа place. Повторное размещение по другому пути с устаревшей ревизией 1 отклоняется. Карта остаётся revision 2 и содержит только `materials/blue-evidence.md`. Выходящее ребро ведёт к `$audit_id@1` типа `mock-beta.audit@0.2.0`. Для проверки отказа тест копирует черновик evidence, указывает заведомо отсутствующую версию 99 существующего отчёта и пытается поместить его в `materials/missing-audit.md` с `--map-revision 2`. Команда выдаёт ошибку незарегистрированной версии. Карта alpha остаётся revision 2, новый файл и архивная версия не появляются.

## Независимые проверки отказов и навигации

Следующие проверки используют исходные экземпляры в отдельной копии workspace либо явно указанное конечное состояние основного прохода.

| Действие | Ответ и сохранённые данные |
|---|---|
| На исходной копии запросить `alpha create-marker.marker.compare` | Ошибка alias `compare` у marker. Доступны `prepare` и `inspect`. |
| На исходной копии напрямую запросить `alpha create-marker.marker.inspect.mirror-check` | Ошибка отсутствующей связи `second-verifier`. Каталог `inspect` показывает два доступных применения. |
| В отдельной исходной копии добавить `connections.second-verifier: missing-beta` до регистрации alpha и запросить его каталог `inspect` | Ошибка объявленной цели. Именованный, но ошибочный маршрут отображается как ошибка разрешения. |
| В отдельной исходной копии добавить `connections.second-verifier: beta-mirror` до регистрации alpha и запросить каталог `inspect` | Каталог добавляет `mirror-check`. Прямой запрос полного пути выбирает owner `beta-mirror` и проект `alpha`. |
| На исходной копии запросить `alpha beta-mirror::rules` | Экспорт недоступен. `beta-mirror` связан, но отсутствует на маршруте предков alpha. |
| На исходной копии убрать целевой экземпляр beta-mirror до регистрации и запросить дашборд alpha | Ошибка на втором hop `mirror` с указанием `beta-local`; полная сборка не является выдачей частичного успеха. |
| На исходной копии удалить единственный include `space:/ancestors` в альтернативном манифесте до установки и запросить полный вход alpha | Отказ проверки полноты маршрута. Точечное представление styles остаётся доступным. |
| На исходной копии передать в revise поля blue.yaml | Ошибка схемы входа с обязательными `previous` и `reason`; состояние и план сохраняют revision 1. |
| На исходной копии попробовать создать `verify-copy` в `verify-blue` | Ошибка несовместимого workflow зарегистрированного слота; ни слот, ни план не меняются. |
| В исходной копии выполнить `state replace alpha mark-blue --revision 1 --input-file requests/free-slot.yaml` | Отказ операции для managed state. Слот revision 1 с `work: null` остаётся свободным для work create. |
| На завершённой копии заменить `connections.verifier` у alpha на `beta-mirror`, зарегистрировать новую конфигурацию с её предыдущим digest и выполнить `work instructions beta-local blue-check --state verify-blue` | Команда возвращает `selection_changed` и показывает расхождение с закреплённой работой. Исторический отчёт worker сохраняет прежнюю выдачу beta-local. |
| На завершённой копии передать в `place alpha` тип `mock-beta.audit@0.2.0`, роль `evidence` и `--map-revision 2` | Импортированный тип зарегистрирован, но роль его не разрешает. Карта alpha остаётся revision 2. |
| На завершённой копии передать в `place alpha` тип `mock-alpha.evidence@0.2.0`, роль `records` и `--map-revision 2` | Навигационная роль не разрешает публикацию. Карта alpha остаётся revision 2. |
| На завершённой копии повторно занять `mark-blue` с revision 4 и новым ID | Ошибка занятого слота. Результат `blue-1` остаётся доступен. |
| На завершённой копии передать другое значение с `--request-id fixture-blue-finish` | Конфликт request ID. Результат первой мутации, ревизии и карта сохранены. |
| На исходной копии выполнить `state replace beta-local queue --revision 1 --input-file requests/queue.yaml` | beta-local очередь имеет revision 2 и новые данные, beta-mirror очередь сохраняет revision 7. Повтор с revision 1 отклонён. |

`requests/free-slot.yaml`

```yaml
revision: 1                                        # Подходит форме общего исходного слота.
work: null                                         # Проверяет запрет замены ещё пустого managed state.
```

`requests/queue.yaml`

```yaml
revision: 1                                        # Фиксирует версию редактируемого исходника.
pending: [red]                                     # Заменяет очередь целиком.
```

На другой чистой копии оба назначения BLUE и GREEN создаются с `--new-state marker` вместо `--state … --revision 1`, с теми же конкретными `--input-file` и плановыми пунктами. Обе команды дают новые разные state ID и собственные revision 1. В каталоге `work/index.yaml` две записи типа marker, а статические слоты revision 1 остаются свободны. Для каждой динамической работы последующий begin использует возвращённый state ID и revision 1, а finish — revision 2 и текущую ревизию плана. Повтор создания с исходным `--request-id` подтверждает тот же state ID и work ID.

На отдельной исходной копии `roadmap reorder alpha release green --revision 1 --first` даёт порядок `green, blue, release-gate`, revision 2 и `next` = green. Следующий вызов `roadmap update alpha release green --revision 2 --input-file requests/depends-blue.yaml` меняет зависимость green и даёт revision 3. Следующим становится blue. Попытка назначить blue зависимость от green с revision 3 даёт содержательную ошибку цикла. Порядок, первая зависимость и revision 3 сохраняются.

`requests/depends-blue.yaml`

```yaml
depends_on: [blue]                                  # Добавляет обязательного предшественника green.
```

`requests/depends-green.yaml`

```yaml
depends_on: [green]                                 # Попытка замкнуть цикл после предыдущей команды.
```

## Проверка журнала обеих сессий

```bash
fk diagnostic report "$main" --output /tmp/flowkit-fixture-main-report.md
fk diagnostic report "$worker" --output /tmp/flowkit-fixture-worker-report.md
```

В отчёте main проверяются исходное открытие, выдача core и предков, реальные входы work create, закреплённые внешние вхождения, явная родительская связь worker, отказы и повтор по request ID. В отчёте worker сверяются открытие, полное внешнее вхождение с core, предками и обоими владельцами стиля, точечную выдачу `/task`, отдельно показанного родителя, сохранённый payload, отказ CAS карты, принятую ссылку отчёта, точный stdout/stderr и post-state `beta-local` по связанным вызовам. История каждого чтения содержит полный снимок state/roadmap своего экземпляра и явно затронутых экземпляров. Исторический план после успешного blue-finish хранит revision 4, даже после принятия green. Шаблон проверки имеет пакетные пути автора и снимка, а стили и baseline имеют точных владельцев. Команды построения отчётов в историю отчёта не входят.

Результат главного агента сообщает, что записаны и независимо проверены BLUE, GREEN и переход RED-OLD → RED-NEW, с точными путями и ID завершённых работ. Ссылка на диагностику появляется только при соответствующем явном запросе. Правила снимков и доставки приведены в [контракте журнала](../../contracts/technical/10-session-journal.md).
