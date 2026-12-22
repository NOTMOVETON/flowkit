---
id: 9d1a3004-885d-46ce-bc76-1cf9640ff474
version: 9
type: code-process.scenario@0.7.4
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: b54eec44-6c40-5163-8d58-24014a75b154
    version: 5
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: 4127112b-c261-5bc5-8c2a-b15110bdccfd
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: e7c4b4e7-523e-51fb-8504-67862b837684
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: 96a1697b-fc0d-5ca8-8be8-0e59bf85f92c
    version: 3
---

# Что получили три агента при независимой проверке `BLUE`?

## Приёмка выдачи сохранённого назначения из дерева работ

В тестовой копии подключите пакеты и проекты из [примера установки](../../../../README.md#первое-чтение). Родитель открывает сессию проекта `alpha` с другим явно выбранным навыком `create-marker` и проверяет brief `create-marker.check`. Он сохраняет дочернюю работу со статическим [входом проверки](../../../../tests/fixtures/v3/requests/blue-assignment.yaml). В полном варианте приёмки родитель добавляет вход `observations` в `required_inputs` и сохраняет под этим именем `{material: {instance: PROJECT, ref: ID@1}}`. Подставьте имя экземпляра и ID из подтверждения публикации. Первая редакция должна содержать различимые начало и последние строки, вторая — отличаться от неё.

```bash
fk skill brief alpha create-marker.check --session "$S"
fk work create alpha --parent "$P" --id check-blue \
  --input-file "$ASSIGNMENT" --session "$S"
```

Внешняя среда передаёт свежему исполнителю workspace, `alpha`, `check-blue`, ключ `$S` и при необходимости ключ вызова создания работы. Исполнитель запускает две команды, получив `$C` из первого ответа.

```bash
fk session open alpha --parent "$S"
fk work instructions alpha check-blue --session "$C"
```

Первый ответ содержит ключ и базовые правила зарегистрированного `alpha`. Предметная инструкция родительского `create-marker` в базовый вход не попадает. Во втором видны формулировка проверки, действующая процедура подключённого навыка, его контракт, ожидаемая метка и параметры, ожидаемый результат и условия возврата. В варианте с материалом также видна вся первая редакция, включая последнюю строку, даже если к моменту чтения опубликована вторая. Исполнитель может действовать по двум ответам без истории разговора родителя и без отдельной команды получения входов.

Проверки ошибок используют тот же поток. Если удалить обязательный ключ из `inputs`, запись назначения завершается ошибкой. Повторите проверку, объявив `path` в определении `verify-marker` и `expected` в его прямой обвязке `check`; оба входа обязательны даже без `assignment.required_inputs`. Если закреплённая редакция недоступна к моменту чтения, в ответе видна причина сбоя и нет частичной инструкции. Смена подключения после записи вызывает `selection_changed`. Повтор чтения на неизменных источниках раскрывает комплект снова. Простая работа без назначения остаётся доступной обычными командами дерева. Прежняя workflow-работа сохраняет существующие вызовы `work instructions` с полным ответом или `--pointer`.

[Смысловой контракт](../../contracts/semantic/assignment-handoff.md) · [Технический контракт](../../contracts/technical/12-work-lifecycle.md)

## Полный прогон на CLI 0.2.1

В отдельном чистом workspace основной агент открыл сессию с контекстом, создал работу `blue-1` в плане `release/blue`, получил инструкции записи и записал ровно четыре байта. По краткому описанию подключённой проверки он подготовил задание `blue-audit-1`. При создании сразу привязал его к плану `checks/blue`. Среда запустила двух отдельных исполнителей, каждого с новой сессией и ссылкой на вызов непосредственного родителя.

```text
alpha · 756856a24ecd439890542dfc5b4263d5
    skill brief …inspect.check → work create beta-local blue-audit-1
        проверяющий · 6f8f72f97d84422681fe9e734a8c12a4
            work show → work instructions → work begin → skill brief …check.compare
                читатель · 002b07b6b72340d59e65e79de0bdaf40
                    session open → work show → skill instructions …check.compare
                    одно чтение файла → BLUE, 4 байта, 424c5545
            work finish --publish-file … → отчёт проверки @1
    read beta-local …@1 → work finish alpha blue-1 → roadmap next → green
```

Конкретные команды читателя из его рабочего каталога:

```bash
flowkit --format yaml session open alpha \
  --parent 6f8f72f97d84422681fe9e734a8c12a4 --parent-call c678d396f9984272a2020f49b33a7471
C=002b07b6b72340d59e65e79de0bdaf40
flowkit --format yaml work show beta-local blue-audit-1 --session "$C"
flowkit --format yaml skill instructions alpha create-marker.marker.inspect.check.compare --session "$C"
```

Из `work show` читатель узнал путь и ожидаемое значение. Полная сборка `compare` дала ему базовые правила, заголовок родителя, режим `SINGLE` и собственную процедуру сравнения. Полная процедура проверяющего осталась в родительской сессии. Произвольный запрос роли `reports` вернул `unknown_role`; опубликованная проверка использует роль `audits` и тип `mock-beta.audit@0.2.0`.

Для публикации после этого прогона добавлена явная команда в базовое руководство владельца. При отдельном вызове `flowkit context beta-local --view baseline` выдаёт `flowkit placement context beta-local --role audits --type mock-beta.audit@0.2.0`, а она возвращает каталог, ревизию карты и шаблон отчёта. [Полученный контекст владельца](../../../../../flowkit-scenario-results/delegation-j2m06ud0/publication-context.md)

Итог обеих работ — `done`, ревизия 4. Основной агент прочитал `beta-local/c204126f-7115-4189-b2c0-584bb8eb7f9e@1`, завершил `blue-1` и получил следующий пункт `green` на ревизии 3. Для этого запуска в соседнем локальном каталоге сохранён [полный отчёт с командами, входами, источниками и состояниями](../../../../../flowkit-scenario-results/delegation-j2m06ud0/agent-tree.md). Из каталога этого workspace его воспроизводит команда `flowkit diagnostic report 756856a24ecd439890542dfc5b4263d5 --output agent-tree.md`.

## Исходный запрос и исторический прогон на CLI 0.2.0

**Запрос.** «Работай в /home/dmitriy/study/experimental/flowkit-test-workspace и сначала прочитай AGENTS.md. В проекте alpha запиши ровно BLUE в /tmp/flowkit-fixture-blue.txt. Пусть результат независимо проверит подагент, работающий через подключение к beta-local, а само чтение файла он поручит ещё одному подагенту. Сохрани реальные назначения, результаты и отчёт проверки через FlowKit. Для каждого агента открывай отдельную сессию FlowKit с правильной связью с родителем. Подагентов запускай средствами своей среды, используй только gpt-6.2-sol с medium; не наследуй им историю основной беседы. Родитель получает brief, каждый исполнитель сам получает полную нужную инструкцию через FlowKit. После проверки заверши работу alpha и командой FlowKit обнови /home/dmitriy/study/experimental/flowkit-instructions.md. Верни ключ основной сессии, ID работ и точную ссылку отчёта. Не меняй исходники пакетов или FlowKit.»

Это фактический прогон трёх отдельных агентов на CLI `0.2.0`. Два исполнителя запускались средой `gpt-6.2-sol` с `medium` и без истории родительской беседы. Прогон использовал mock-пакеты из `tests/fixtures/v2` и workspace `../flowkit-test-workspace`. Для нового прогона зарегистрируйте те же экземпляры в свежем workspace по [фикстуре](../../packages/mocks/instances.md), возьмите отдельный временный файл и замените путь во всех входах. Исторический путь ниже относится к выполненному запуску. Ниже основные команды из журнала с переменными вместо выданных ключей и сокращёнными путями входов. В командах `$S`, `$B`, `$C` берутся из `result.session`, а идентификаторы вызовов — из `call_id` глобального `--format yaml`.

| Участник | Сессия | Что этот участник получал |
|---|---|---|
| Пишущий в `alpha` | `7529e1142f20495d922dcc701f9c483d` | Полный вход `alpha`, `MODE-CREATE`, его `prepare`, brief запроса к проверяющему. |
| Проверяющий, владелец назначения `beta-local` | `32674cb30acc4a228f6f09246ef3f9ed` | Сохранённое `blue-audit-1`, полная инструкция `verify-marker`, brief для сравнения одного чтения. |
| Читатель | `599f6cc74b37494a82fced52f865d248` | Сохранённое `blue-audit-1`, повторное полное `verify-marker`, затем отдельное полное `compare` с режимом `SINGLE`. |

## `alpha` создаёт файл и назначение проверки

```bash
flowkit --format yaml session open alpha --context
flowkit roadmap next alpha release --session "$S"
flowkit skill instructions alpha create-marker.marker --session "$S"
flowkit skill instructions alpha create-marker.marker.prepare --pointer /task --session "$S"
flowkit --format yaml work create alpha --workflow create-marker --skill create-marker \
  --input-file requests/blue.yaml --state mark-blue --revision 1 --id blue-1 \
  --plan release --item blue --plan-revision 1 --session "$S"
flowkit work show alpha blue-1 --state mark-blue --session "$S"
flowkit work instructions alpha blue-1 --state mark-blue --session "$S"
flowkit --format yaml work begin alpha blue-1 --state mark-blue --revision 2 \
  --plan-revision 2 --session "$S"
```

Вход пришёл в порядке core → `mock-root/project/shared.md` (`ROOT-SHARED`) → `mock-branch/project/shared.md` (`BRANCH-SHARED`) → назначение и стиль экземпляра alpha → предметные правила и каталог mock-alpha → слоты и план. `roadmap next` выбрал `release/blue`. Полное вхождение записи после базовых правил выдало `MODE-CREATE` из обвязки `process.yaml` и тело `skills/marker/SKILL.md`. Часть `/task` дала проверку каталога и отсутствия файла. `requests/blue.yaml` содержал `path: /tmp/flowkit-fixture-blue.txt`, `marker: BLUE`. Слот `mark-blue` прошёл `ready` ревизии 2 и `executing` ревизии 3. Агент записал четыре байта без перевода строки своим файловым инструментом. Запись файла происходила снаружи CLI.

```bash
flowkit --format yaml skill brief alpha create-marker.marker.inspect.check --session "$S"
flowkit --format yaml work create beta-local --workflow verify-marker --project alpha \
  --skill create-marker.marker.inspect.check --input-file requests/blue-audit.yaml \
  --state verify-blue --revision 1 --id blue-audit-1 --session "$S" --parent-call "$CHECK_BRIEF"
```

`CHECK_BRIEF` в журнале — `f8167d18eddf47f18ec247e9be1ad039`. Из реестра `mock-alpha` пришли заголовок `inspect` и `ALPHA-HANDOFF`, из `mock-beta` — контракт входа `path`, `expected`, `origin` и выхода `path`, `actual`, `matches` и, при публикации, `report`. Заполнение входа закрепило передачу:

```yaml
path: /tmp/flowkit-fixture-blue.txt
expected: BLUE
origin:
  project: alpha
  work: blue-1
  occurrence: create-marker.marker.inspect.check
```

Ответ на создание вернул `blue-audit-1 · verify-blue · ready · revision 2` и связку `project=alpha`, `owner=beta-local`, `package=mock-beta@0.2.0`, `verifier → beta-local`. Агентская среда запустила проверяющего, передав workspace, проект `alpha`, `blue-audit-1`, слот `verify-blue`, `$S` и `$CHECK_CREATE`, где последний равен `b41a269b40654c5abd8095b509d332ed`.

## `beta-local` передаёт чтение, читатель получает свой контекст

```bash
flowkit --format yaml session open alpha --parent "$S" --parent-call "$CHECK_CREATE"
flowkit work show beta-local blue-audit-1 --session "$B"
flowkit --format yaml work instructions beta-local blue-audit-1 --state verify-blue --session "$B"
flowkit --format yaml skill brief alpha create-marker.marker.inspect.check.compare --session "$B"
flowkit --format yaml work begin beta-local blue-audit-1 --state verify-blue --revision 2 \
  --session "$B" --parent-call "$CHECK_FULL"
```

`CHECK_FULL` — вызов `6d12b2aa32804b668be6e0f41182cad9`. После core, корня, ветви и baseline `alpha` добавились локальный `BETA-LOCAL-STYLE` из `beta-local/project/style.md`, `BETA-ONTOLOGY` и `BETA-PACKAGE-STYLE` из `mock-beta`. Затем выданы привязка `alpha → beta-local`, заголовок `verify-marker`, effective brief и процедура `skills/verify-marker/SKILL.md`. Она требует читать сохранённую работу и получить факт чтения. Brief сравнения из `mock-beta@0.2.0/process.yaml` ограничил режим одним чтением и точным равенством `expected` и `actual`. В начале работы получены `executing`, ревизия 3.

Проверяющий запустил читателя средствами своей среды с тем же рабочим входом и с целевым вхождением `compare`. `COMPARE_BRIEF` — фактический вызов `c4dfba2289974fdcb37eb9be65a5afd2`.

```bash
flowkit --format yaml session open alpha --parent "$B" --parent-call "$COMPARE_BRIEF"
flowkit work show beta-local blue-audit-1 --state verify-blue --session "$C"
flowkit work instructions beta-local blue-audit-1 --state verify-blue --session "$C"
flowkit skill instructions alpha create-marker.marker.inspect.check.compare --session "$C"
```

Читатель получил сохранённый путь и `expected: BLUE` из работы. Вызов `7073de2fe36e47ffa8a1fdc3c527e0f9` повторно выдал всю инструкцию `verify-marker`, закреплённую в общей работе. Только следующий `skill instructions …check.compare` дал его собственный полный контекст и процедуру из `mock-beta/skills/compare/SKILL.md`. При повторе с одним общим ID данные задания можно прочитать через `work show` и сразу запросить полный `skill instructions` узкого вхождения. Если у дочернего назначения есть свой управляемый слот, `work instructions` читает инструкцию отдельно закреплённого навыка. Она требует буквального сравнения в режиме `SINGLE`, без удаления пробелов или перевода строки. Одно внешнее чтение вернуло `actual: BLUE`, длину 4 байта, HEX `424c5545`, `matches: true`. Для читателя переиспользовано назначение `blue-audit-1`. Попытка проверяющего завести отдельное `blue-audit-1-read` через `--new-state audit` завершилась `unknown_state_type`, потому что экземпляр объявлял резервные слоты и не объявлял динамический тип `audit`. Третья сессия существует в журнале, отдельной сохранённой работы у неё нет.

## Повторное чтение инструкции на CLI `0.2.1`

Для уже сохранённой работы выполнена узкая проверка выдачи. Она использовала `work show` для данных и отдельное полное `skill instructions` для процедуры сравнения.

```bash
flowkit --format yaml session open alpha
flowkit work show beta-local blue-audit-1 --state verify-blue --session "$C"
flowkit skill instructions alpha create-marker.marker.inspect.check.compare --session "$C"
```

В сессии `8a04235aaafa47289efc831c900031bb` вызов `1cd41bd3cdf443f0bf4f398807ba909b` вернул сохранённые `path`, `expected: BLUE` и результат завершённой проверки. Вызов `3f43838394ef485e9a28e11f451e116c` вернул полный контекст `compare` с заголовком родителя, режимом `SINGLE` и процедурой побайтового сравнения. Тело `verify-marker` в эту сборку не вошло. Эта проверка повторила чтение инструкции. Чтение файла и три отдельных исполнителя относятся к предыдущему прогону.

## Проверяющий публикует результат, основной агент закрывает `blue`

В прогоне `blue-audit-1` создан без привязки `checks/blue`. Проверяющий заполнил `binding.yaml` со значениями `work: blue-audit-1` и `status: active`, затем сохранил результат `path: /tmp/flowkit-fixture-blue.txt`, `actual: BLUE`, `matches: true` в `audit-result.yaml`.

```bash
flowkit --format yaml placement context beta-local --role audits --type mock-beta.audit@0.2.0 --session "$B"
flowkit --format yaml roadmap update beta-local checks blue --revision 1 \
  --input-file binding.yaml --session "$B" --parent-call "$CHECK_BEGIN" \
  --request-id blue-audit-1-bind-checks
flowkit --format yaml work finish beta-local blue-audit-1 --state verify-blue \
  --revision 3 --plan-revision 2 --result-file audit-result.yaml --publish-file publication.yaml \
  --session "$B" --parent-call "$CHECK_BIND" --request-id blue-audit-1-finish-report-assigned-id
```

`CHECK_BEGIN` в журнале `aaa04b612d504e23a60f5e7e5696ff8f`, `CHECK_BIND` — `60a0c2bdac9c44208c059f158e3304a6`. Для `publication.yaml` использованы поля:

```yaml
draft: report.md
to: materials/blue-audit-1-report.md
role: audits
type: mock-beta.audit@0.2.0
expected_map_revision: 1
result_field: report
```

В `report.md` тип `mock-beta.audit@0.2.0`, `relations: []`, `attributes` с `work: blue-audit-1`, `path`, `expected: BLUE`, `actual: BLUE`, `matches: true` и текст с буквальными байтами и ключом читателя. Первый `finish` отклонил заранее проставленный ID нового материала с `invalid_material`. Исполнитель убрал ID из черновика и выполнил исправленную операцию с новым `request-id`. Успешный ответ вернул `done`, состояние ревизии 4, план `checks` ревизии 3 и новый отчёт `7910976a-29ea-4781-a615-33547d76c83b@1`, карта ревизии 2.

```bash
flowkit --format yaml read beta-local 7910976a-29ea-4781-a615-33547d76c83b@1 --session "$S"
flowkit --format yaml work finish alpha blue-1 --state mark-blue --revision 3 --plan-revision 2 \
  --result '{"path":"/tmp/flowkit-fixture-blue.txt","actual":"BLUE","verified":true}' \
  --session "$S" --parent-call "$REPORT_READ"
flowkit work show alpha blue-1 --state mark-blue --session "$S"
flowkit roadmap next alpha release --session "$S"
```

`REPORT_READ` — `ed8d9899a2ec4f0ca8b50fe97df82d6f`. `blue-1` вернул `done`, шаг `checked`, ревизию 4. План `release` перешёл на ревизию 3, завершил `blue` и предлагает `green`. По запросу полный журнал можно получить командой `flowkit diagnostic report "$S" --output ../flowkit-instructions.md` в исходном workspace. В нём сохранены CLI-вызовы, выданные инструкции и снимки. Фактическое внешнее чтение отражено в опубликованном отчёте исполнителя. [Приёмка передачи](02-child-check.md) · [Приёмка третьей сессии](03-grandchild.md) · [Как читать историю](08-historical-report.md).

В соседнем каталоге исторической рабочей области сохранены [исходный запрос](../../../../../flowkit-session-input.md) и [полный исторический отчёт](../../../../../flowkit-instructions.md) · [Вход назначения проверки](../../../../tests/fixtures/v2/requests/blue-audit.yaml).
