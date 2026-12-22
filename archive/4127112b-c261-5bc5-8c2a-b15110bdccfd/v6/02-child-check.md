---
id: 4127112b-c261-5bc5-8c2a-b15110bdccfd
version: 6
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
    id: 6298fecc-aa68-5a49-9ea4-848c513a4eb1
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: dd0fa634-7377-568f-9d02-90fdce1edb4f
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: fe5ddef0-6480-59c1-b034-5648938efc81
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: 122d44b8-1c7f-54a8-8a6c-ff323a44e18f
    version: 3
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: 8e4a9b00-5867-586a-977f-7f6e851f79a2
    version: 2
---

# Как родитель передаёт проверку alpha независимому исполнителю beta?

**Запрос.** «Пусть запись сделает один агент, а проверку — другой. Проверяющий должен сам прочитать файл. Верни мне его фактический результат».

В `alpha` существует `blue-1`, стадия `executing`, путь `/tmp/flowkit-fixture-blue.txt`, ожидаемая строка `BLUE`. Записывающий агент уже создал файл средствами своей среды. В `beta-local` предусмотрены свободный слот `verify-blue`, workflow `verify-marker` и пункт blue в плане `checks`. На старте их revision равна 1. Связь `alpha.connections.verifier` ведёт к `beta-local`; `beta-mirror` — другой зарегистрированный экземпляр той же версии. Все источники даны в [реестре alpha](../../packages/mocks/alpha-skills.md), [реестре beta](../../packages/mocks/beta-skills.md), [экземплярах](../../packages/mocks/instances.md) и [схемах/работе beta](../../packages/mocks/beta-work.md).

## Родитель готовит реальный вход

```bash
flowkit skill brief alpha create-marker.marker.inspect.check --session "$S"
```

Ожидаемые части brief — явно включённый header непосредственного inspect, базовые вход и выход `verify-marker` и `ALPHA-HANDOFF`. Родитель видит, что необходимо передать `path`, `expected`, проект, ID исходной работы и путь вхождения. Полное тело `skills/verify-marker/SKILL.md` родителю в этой команде не выдаётся. Возвращённый идентификатор вызова обозначен `$PARENT_CALL`. Родитель готовит фактическое назначение в `requests/blue-audit.yaml`:

```yaml
path: /tmp/flowkit-fixture-blue.txt
expected: BLUE
origin:
  project: alpha
  work: blue-1
  occurrence: create-marker.marker.inspect.check
```

```bash
flowkit work create beta-local --workflow verify-marker --project alpha \
  --skill create-marker.marker.inspect.check \
  --id blue-check --input-file requests/blue-audit.yaml \
  --state verify-blue --revision 1 --plan checks --item blue --plan-revision 1 --session "$S"
```

В `beta-local` ожидается `blue-check · ready · verify-blue · revision 2` и рабочий вход с явной ссылкой на фактическое исходное назначение. Запись work также сохраняет `project=alpha`, полное вхождение, `owner=beta-local`, `mock-beta@0.2.0` и привязку `verifier` к выбранному экземпляру. Присутствие файла на диске не подтверждает, что beta уже прочитала его. Создание работы и запуск внешнего агента — два отдельных действия. Среда агента передаёт исполнителю workspace, команду открытия с фактическими ключом и вызовом родителя, ID `blue-check`, слот `verify-blue` и экземпляр назначения `beta-local`. Стиль и инструкции не требуется пересказывать своими словами.

## Исполнитель начинает без контекста разговора

```bash
flowkit session open alpha --parent "$S" --parent-call "$PARENT_CALL"
flowkit work show beta-local blue-check --state verify-blue --session "$C"
flowkit work instructions beta-local blue-check --state verify-blue --session "$C"
flowkit work begin beta-local blue-check --state verify-blue --revision 2 --session "$C"
```

Ключ `$C` выдаёт первый вызов исполнителя. Чтение работы сверяет сохранённые `project=alpha` и `owner=beta-local` с полным путём от alpha через `verifier`. Самостоятельный запрос `full` без pointer обязан дать человеку, не получавшему прежних инструкций, полный `base`: применимые руководство инструмента и онтологию, `ROOT-SHARED`, `BRANCH-SHARED`, baseline alpha, стиль и применимые правила `beta-local` с явно показанной областью выбора. Затем `task` содержит effective header и brief и тело `verify-marker`. Проверяются буквальные `BETA-LOCAL-STYLE` и `BETA-PACKAGE-STYLE` в объявленном порядке. Всё перечисленное приходит именно в результате команды на выбранное вхождение. Источник `ALPHA-HANDOFF` по-прежнему принадлежит alpha. При запросе только `beta-local verify-marker` проект и владелец совпали бы и получился бы другой контекст. Команда открытия сессии запрашивает только ключ. Проектный dashboard остается в отдельном представлении `entry`. Запрос `/task` в этой ситуации дал бы помощнику только предметную часть и недостаточен для первого самостоятельного входа. Доступ к затронутому beta-local связан объявленным `verifier`.

Исполнитель своим инструментом читает указанный путь и применяет сравнение. Для однорежимной процедуры можно открыть `skill instructions alpha create-marker.marker.inspect.check.compare --session "$C"`. Из факта чтения четырёх байтов `BLUE` он получает `matches: true`. Затем получает `placement context` для `beta-local`, роли `audits` и типа `mock-beta.audit@0.2.0`. Из ответа берёт `map_revision: 1`. Файл `requests/blue-audit-publish.yaml` задаёт `draft: requests/blue-audit.md`, `to: materials/blue-audit.md`, `role: audits`, `type: mock-beta.audit@0.2.0`, `expected_map_revision: 1`, `result_field: report`. Агент фиксирует результат и отчёт одной командой.

```bash
flowkit placement context beta-local --role audits --type mock-beta.audit@0.2.0 --session "$C"
flowkit work finish beta-local blue-check --state verify-blue --revision 3 --plan-revision 2 \
  --result-file requests/blue-audit-result.yaml \
  --publish-file requests/blue-audit-publish.yaml --session "$C"
flowkit work show beta-local blue-check --state verify-blue --session "$C"
```

В этом отдельном опыте кроме blue-check в `checks` нет новой green-check. В [общей трассе](../../packages/mocks/trace.md) её создание увеличивает plan revision; значения для общего прогона берут из его состояния. Выход `work show` содержит `blue-check` revision 4, точный boolean `matches` и `report: {id, version}` с выделенным при коммите адресом. Пункт blue получает тот же результат, карта beta-local становится revision 2. Родитель читает сохранённый отчёт по `flowkit read beta-local ID@VERSION` из `report`. Из рабочего результата он переносит `actual` и использует `matches` как `verified` по инструкции alpha. Он самостоятельно выполняет `work finish alpha`; завершение работы beta не закрывает автоматически родительскую работу. Пользователю можно показать оба ID и проверенный путь.

**Приёмка.** В дереве одна родительская и одна дочерняя сессия; журнал родительского brief не содержит тела выдачи исполнителя. Экземпляр beta-mirror не выбран по совпадению имени пакета. В отдельной копии после создания work перенастройте `verifier` на beta-mirror и проверьте, что `work instructions` возвращает `selection_changed` с расхождением сохранённого выбора. Прямой `skill instructions alpha create-marker.marker.inspect.check` в изменённой конфигурации может выбрать beta-mirror, а рабочая запись сохраняет beta-local. Отрицательный случай — заменить в файле `BLUE` на `blue`: возвращаемый `matches: false` нельзя превратить в положительный `verified`, обе системы видят фактическое расхождение. Если ввод ребёнка пропускает `origin.occurrence`, назначение не должно пройти проверку схемы.
