---
type: core.note@0.1.5
id: 0dd23230-1a67-523f-8b68-7e439d10f25e
relations:
- relation: core.part_of@0.1.5
  target:
    kind: note
    id: b54eec44-6c40-5163-8d58-24014a75b154
    version: 1
- relation: core.illustrates@0.1.5
  target:
    kind: note
    id: fa1a5336-e2ec-58c2-85df-c0c00bb774ef
    version: 2
- relation: core.illustrates@0.1.5
  target:
    kind: note
    id: ab8136e7-3f79-5a2c-9b3b-c80342a67530
    version: 2
- relation: core.illustrates@0.1.5
  target:
    kind: note
    id: 8e4a9b00-5867-586a-977f-7f6e851f79a2
    version: 2
version: 1
---

# Как восстановить составное завершение после коммита и конфликта с ручной правкой?

**Запрос.** «Я завершал проверенную работу с отчётом, терминал потерял ответ. В одном из файлов потом появилась моя правка. Установи, было ли завершение принято, сохрани правку и восстанови согласованное состояние без второй публикации отчёта».

В изолированной копии [сценария дочерней проверки](02-child-check.md) работа `blue-check` executing в `verify-blue@3`, выбранный план `checks@2`, карта beta-local revision 1. `requests/blue-audit-result.yaml` содержит фактические `path`, `actual: BLUE`, `matches: true`. В заявке `requests/blue-audit-publish.yaml` указан непустой черновик `requests/blue-audit.md`, назначение `materials/blue-audit.md`, роль `audits`, тип `mock-beta.audit@0.2.0`, `expected_map_revision: 1` и `result_field: report`. Отдельная заявка `requests/blue-audit-stale-publish.yaml` передаёт 2 вместо 1. В этой ветви других публикаций и проверок нет. Физические ресурсы описаны в [манифестах](../../packages/mocks/instances.md), а границы фиксации — в [контракте транзакции](../../contracts/technical/08-transaction.md).

В контрольной копии сначала выполняют команду со stale-заявкой. Ожидается конфликт `stale_revision` для `material_map`, ожидаемая 2, текущая 1. Три документа остаются в прежних ревизиях. Целевой файл и архив отчёта отсутствуют. Для опыта со сбоем используют заявку с действующей ревизией карты.

```bash
flowkit work finish beta-local blue-check --state verify-blue --revision 3 --plan-revision 2 \
  --result-file requests/blue-audit-result.yaml --publish-file requests/blue-audit-publish.yaml \
  --request-id finish-blue-observed --session "$C"
```

Для приёмки нужны две отдельные копии сбоя. В первой тестовая среда завершает процесс сразу после подтверждённого SQL-коммита, до финализации ответа CLI и записи всех файлов. У клиента может не быть stdout. Во второй сама команда обнаруживает проблему материализации и возвращает `committed: true`, результат с точной ссылкой отчёта, `error.code: publication_pending` и список путей. Обе истории содержат фиксированное предметное завершение и одну выделенную версию отчёта.

## Конфликт внешней правки

Пока остаётся pending intent, внешний редактор меняет заголовок пункта green в ещё не заменённом `instances/beta-local/plans/checks.yaml`. Его байты теперь отличаются от ожидаемых старой и новой редакций. В проверочной копии доступны исходный файл, его ручное изменение и post-state команды.

```bash
flowkit workspace sync
flowkit diagnostic report "$C" --output "$REPORT"
```

Диагностика sync называет конфликтующий путь, ожидаемое исходное состояние, текущий digest и сохранённый факт коммита. Если один из других файлов уже материализован, точные новые байты принимаются при сверке. Отчёт показывает зафиксированную работу `done@4`, `checks@3` и карту revision 2. `work.result.report` и `plan_item.result.report` содержат одну точную ссылку, в карте есть ровно один `materials/blue-audit.md`. Для аварии до финализации отчёт отмечает статус доставки неполным, для обработанного сбоя приводит фактическое сообщение о pending-пути.

Агент сохраняет ручное изменение в отдельном файле и показывает разницу пользователю. В этом сценарии принято решение оставить завершение blue, а новый заголовок green применить следующей обычной операцией. На специально подготовленной копии возвращают только конфликтный файл к точным ожидаемым старым байтам исходного снимка; резервная копия остаётся доступной. Для согласованного переименования готовят `requests/renamed-green.yaml` со значением `{title: Проверить зелёную метку после чтения}`.

```bash
flowkit workspace sync
flowkit work finish beta-local blue-check --state verify-blue --revision 3 --plan-revision 2 \
  --result-file requests/blue-audit-result.yaml --publish-file requests/blue-audit-publish.yaml \
  --request-id finish-blue-observed --session "$C"
flowkit roadmap update beta-local checks green --revision 3 --input-file requests/renamed-green.yaml --session "$C"
flowkit roadmap show beta-local checks --session "$C"
```

Повтор с тем же request ID и теми же данными возвращает ранее принятое завершение. У work остаётся revision 4, у карты 2, отчёт читается по прежнему `ID@VERSION`. Изменённое содержимое result-файла, заявки на публикацию или её черновика с прежним request ID даёт конфликт ключа, даже если argv совпадают. После отдельного `roadmap update` план имеет revision 4 и сохранённый заголовок green, отчёт и результат blue сохраняют предыдущие версии.

**Приёмка.** Проверить один предметный эффект finish, отдельную запись повтора, сохранённый ручной текст, единственное выделение версии отчёта и согласованные байты после второго sync. В чистой копии без ручной правки sync заканчивает оставшиеся намерения. До согласования файлов новая операция FlowKit в затронутой области не может завершить работу на частичном логическом состоянии.
