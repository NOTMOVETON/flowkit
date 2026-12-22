---
id: aa561414-5353-5e47-a424-54d6160ea9e0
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
    id: 4ab717a5-1595-5f73-b88b-e87cb9a527ef
    version: 1
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: fa1a5336-e2ec-58c2-85df-c0c00bb774ef
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: e83ffd04-fe79-5b80-b7a7-c5743289a142
    version: 2
---

# Что видят два агента, работающие с разными пунктами общего плана?

**Запрос.** «Поручим синюю и зелёную метки разным агентам. Обе работы могут идти одновременно. Когда обе проверены, покажи, можно ли завершать выпуск».

В исходном снимке `mark-blue` и `mark-green` имеют revision 1 и `work: null`. В `release` оба пункта planned, связей work ещё нет, у `release-gate` зависимости `[blue, green]`. Схемы состояния и весь исходный план находятся в [фикстуре alpha](../../packages/mocks/alpha-work.md), разрешённые state IDs и типы — в [манифесте](../../packages/mocks/instances.md). Каждый агент работает в собственной сессии, в собственном процессе и с собственным новым файлом. Их work используют общий workflow. Отдельная сессия для независимой проверки каждой метки может быть открыта по [сценарию передачи](02-child-check.md).

## Конфликт общей версии при создании

Оба агента открывают `session open alpha --context` и читают `roadmap show alpha release`. Они получили одинаковую revision 1. Внешний приемочный тест синхронизирует два процесса после этого чтения и одновременно даёт им команды. `blue.yaml` и `green.yaml` содержат разные `path` и `marker` (`BLUE` или `GREEN` соответственно).

```bash
flowkit work create alpha --workflow create-marker --skill create-marker --id blue-1 \
  --state mark-blue --revision 1 --plan release --item blue --plan-revision 1 \
  --input-file requests/blue.yaml --session "$SB"
flowkit work create alpha --workflow create-marker --skill create-marker --id green-1 \
  --state mark-green --revision 1 --plan release --item green --plan-revision 1 \
  --input-file requests/green.yaml --session "$SG"
```

Допустим, blue выигрывает гонку. Ожидается `blue-1 · ready · mark-blue@2 · release@2`. Второй ответ — конфликт stale revision `release`, ожидалась 1, текущая 2; независимый `mark-green` всё ещё revision 1, без частично созданной work. Если победил green, имена участников меняются местами. Оракул сравнивает два допустимых упорядочения, поэтому результат не зависит от того, какой процесс планировщик ОС выпустил первым.

Агент green заново читает `roadmap show … --item green`, проверяет, что связь отсутствует и пункт остаётся доступен, читает `state alpha --state mark-green`. После предметного согласования он повторяет создание с `--revision 1 --plan-revision 2`. Теперь ожидается `green-1 · mark-green@2 · release@3`. У плана две открытые работы. В этой форме допускается параллельность предметных пунктов, даже если локальное хранилище последовательно фиксирует записи общей версии.

## Независимое исполнение и общий результат

```bash
flowkit work begin alpha blue-1 --state mark-blue --revision 2 --session "$SB"
flowkit work begin alpha green-1 --state mark-green --revision 2 --session "$SG"
```

Обе команды изменяют собственные документы до revision 3. `work instructions` с каждым ID открывает сохранённое вхождение `create-marker` в контексте alpha, а `work show` различает рабочие входы и пункты `blue` и `green`. Begin в данном workflow пишет `work.step`, не изменяя план. Внешние агенты создают разные файлы без перевода строки и получают независимые результаты сверки. Для разбора следующего конфликта выберем ветвь, где оба завершают с ранее прочитанным `release@3` и blue снова выигрывает:

```bash
flowkit work finish alpha blue-1 --state mark-blue --revision 3 --plan-revision 3 \
  --result-file requests/blue-result.yaml --session "$SB"
flowkit work finish alpha green-1 --state mark-green --revision 3 --plan-revision 3 \
  --result-file requests/green-result.yaml --session "$SG"
flowkit roadmap show alpha release --item green --session "$SG"
flowkit work finish alpha green-1 --state mark-green --revision 3 --plan-revision 4 \
  --result-file requests/green-result.yaml --session "$SG"
```

Перед последней командой нужно установить, что green всё ещё executing, его проверенная `actual` совпадает с marker, а завершение blue не отменило основание работы. Результат blue остаётся в своём пункте; новое завершение не меняет его данные. В финальном плане revision 5, оба state revision 4, оба пункта done с собственным path/actual/verified. Терминальный release-gate больше не имеет незакрытых зависимостей. Достижение терминального пункта не создаёт ещё одну работу.

**Приёмка и отказ.** Явно проверить оба множества состояний до и после stale, отсутствие `green-1` после отклонённого создания и неизменность `green-1@3` после отклонённого завершения. Отдельно повторить с неправильным expected CAS состояния и актуальным CAS плана: ни один ресурс не должен измениться. Отказ `busy` по ограниченному ожиданию блокировки отличим от уже прочитанной устаревшей версии. В документах сессионных вызовов каждый post-state принадлежит именно данной логической операции, а ранее записанный итог blue не заменён новым полным состоянием после green.
