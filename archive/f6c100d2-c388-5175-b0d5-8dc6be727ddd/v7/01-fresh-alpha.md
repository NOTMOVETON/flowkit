---
id: f6c100d2-c388-5175-b0d5-8dc6be727ddd
version: 7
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
    id: 6b4d30c6-c187-5be3-9bd7-204ce0058543
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: 122d44b8-1c7f-54a8-8a6c-ff323a44e18f
    version: 3
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: e83ffd04-fe79-5b80-b7a7-c5743289a142
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: 68d30716-a6bf-50a3-bf93-7e524426cab0
    version: 3
---

# Как основной агент начинает проект с пустым слотом работы?

**Запрос.** «В следующем свободном пункте запиши `BLUE` в новый временный файл. Сохрани, что именно проверили, и покажи, какой пункт плана можно делать дальше».

В свежем workspace установлены core, mock-beta и mock-alpha, зарегистрированы `mock-root → mock-branch → alpha` и независимый проверяющий `beta-local`. В слоте `mark-blue` пока `work: null`, revision 1. В плане `release` пункт blue открыт, green можно выполнять независимо, release-gate ждёт обеих меток. Ключей сессий заранее нет. Файл `/tmp/flowkit-fixture-blue.txt` в изолированном окружении отсутствует. Для испытания на общей машине нужен собственный временный каталог и подстановка выбранного пути во все входы и ожидания.

Полные входные YAML даны в [манифестах экземпляров](../../packages/mocks/instances.md), [манифесте и реестре alpha](../../packages/mocks/alpha-skills.md), [схемах, workflow, слотах и исходном плане](../../packages/mocks/alpha-work.md). Ожидаемые команды ниже начинаются после установки фикстуры.

## Вход и выбор метода

```bash
flowkit session open alpha --context
flowkit roadmap next alpha release --session "$S"
flowkit skill children alpha create-marker --session "$S"
flowkit skill instructions alpha create-marker.marker --session "$S"
flowkit skill instructions alpha create-marker.marker --pointer /task --session "$S"
```

Первая команда должна вернуть `Сессия зарегистрирована для alpha` и реальный ключ, который далее обозначен `$S`. Следом в том же ответе ожидаются руководство core, базовая онтология, каталог двух навыков core и навигация. Затем идут `ROOT-SHARED`, `BRANCH-SHARED`, проект `ALPHA-PROJECT`, локальный `ALPHA-STYLE`, предметная онтология, заголовок `create-marker` и dashboard. Dashboard показывает свободные слоты или сохранённые work ID и стадии, статусы пунктов `release` и их ревизии. `roadmap next` уточняет, какой пункт можно взять. Соблюдение порядка — часть критерия. Входное представление не должно выдать тела всех навыков из пакета. `skill children` показывает `create-marker.marker` и `create-marker.summarize`. Первый запрос marker возвращает `base` с core, предками, baseline alpha и правилами владельца, затем `task` с `MODE-CREATE`, входом, условием отсутствия файла и телом выбранного навыка. Повторный явный запрос `/task` показывает ту же предметную часть. В его источниках есть только действительно выбранные фрагменты.

Результат `roadmap next` предлагает blue и указывает, что её workflow — create-marker. Запрос к инструкции не создаёт work. Создание требует настоящего задания, например `requests/blue.yaml` со значением `{path: /tmp/flowkit-fixture-blue.txt, marker: BLUE}`. Отсутствие `path`, равно как строка «выполни очередной пункт» вместо полей контракта, даёт ошибку до изменения слота.

```bash
flowkit work create alpha --workflow create-marker --skill create-marker \
  --input-file requests/blue.yaml --id blue-1 --state mark-blue --revision 1 \
  --plan release --item blue --plan-revision 1 --session "$S"
flowkit work show alpha blue-1 --state mark-blue --session "$S"
flowkit work begin alpha blue-1 --state mark-blue --revision 2 --session "$S"
```

Здесь открыта одна работа blue в чистой копии. В общей [трассе фикстуры](../../packages/mocks/trace.md) до завершения blue дополнительно создаётся green, поэтому ожидаемая revision общего плана перед finish там на единицу выше. Ожидаемое подтверждение создания — `blue-1 · mark-blue · ready · revision 2 · release/blue`. Связка работы и пункта поднимает revision плана до 2. `work show` возвращает исходные path и marker, выбранное вхождение `create-marker` и допускаемый переход. После begin ожидаются `executing`, шаг `write`, revision 3. Изменение `work.step` не сдвигает независимый пункт green.

## Фактическое действие и закрытие пункта

Основной агент своим инструментом создаёт новый файл, пишет ровно четыре UTF-8-байта `BLUE` без завершающего перевода строки. Реализация проверки первичного создания должна отказаться перезаписывать заранее существующий файл. По инструкции inspect агент передаёт независимому проверяющему фактический путь и ожидаемое значение. Он получает от него `path`, `actual: BLUE`, `matches: true`. [Полная последовательность проверки в дочерней сессии](02-child-check.md) устанавливает, как вернуть результат из beta. Внешнее действие с файлом и запуск проверяющего происходят в среде агента.

```bash
flowkit work finish alpha blue-1 --state mark-blue --revision 3 --plan-revision 2 \
  --result '{path: /tmp/flowkit-fixture-blue.txt, actual: BLUE, verified: true}' --session "$S"
flowkit roadmap show alpha release --item blue --session "$S"
flowkit roadmap next alpha release --session "$S"
```

Ожидаемая выдача завершения — `blue-1 завершена · done · checked · revision 4`. В плане собственной revision 3 пункт blue содержит тот же результат. Отдельно можно сохранить цвет сверенной метки в `verification-checkpoint` командой `state replace alpha verification-checkpoint --revision 1 --input-file requests/verified-blue.yaml`. Ревизия контрольной точки становится 2, а работа и план сохраняют свои ревизии. Следующим доступен green, release-gate ждёт его завершения. Пользователю можно сообщить путь, проверенные байты, результат независимой проверки и ID завершённой работы. Ожидаемое дерево содержит основного агента записи и отдельно запущенного проверяющего. Входы `skill children` и `skill instructions` дополнительных агентов в этом дереве не создают.

**Приёмка.** Сопоставить последовательность ревизий `1→2→3→4`, сохранённые фактические данные, план и источники начальной инструкции. Отдельно передать `actual: 'BLUE '` при `verified: true`. Guard должен отклонить завершение с прежними `executing`, revision 3 и незавершённым blue. Ответ агента о выполнении возможен после чтения подтверждённого успешного результата.

Проверка защиты жизненного цикла отдельно пытается вызвать `state replace alpha mark-blue --revision 1 --input-file requests/free-slot.yaml` на исходном свободном слоте. Он объявлен как управляемый через `states.mark-blue.workflows`; даже при `work: null` общая замена должна получить отказ, сохранив revision и пустой слот. Эта проверка касается публичного протокола FlowKit. Она не устанавливает подлинность человеческой реплики или внешнего ручного редактирования файла.
