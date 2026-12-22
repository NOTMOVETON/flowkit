---
id: 60f5351f-8e10-4ff5-9a6a-b038d2c8e820
version: 3
type: code-process.implementation-result@0.7.4
relations:
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: d10c2f8e-c5ec-47ca-862d-0dcce94828cf
    version: 1
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 453d692a-b27c-4b52-9d56-b7eb958e3251
    version: 1
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 772af9b6-0b1d-43f7-84c8-5e14772c59d3
    version: 17
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 6ccc65ba-27ea-463b-a9a2-42d2d55b1508
    version: 7
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: af90c30b-1f46-42c6-94c2-623fb0f5d9f3
    version: 3
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 7fad8cf5-a1eb-455a-a6bc-5f4927afdc04
    version: 3
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: b54eec44-6c40-5163-8d58-24014a75b154
    version: 3
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 42a21940-adb8-492b-910a-cec113725c72
    version: 2
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 4f84a82a-629d-455e-b171-f7a758578864
    version: 2
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 9d1a3004-885d-46ce-bc76-1cf9640ff474
    version: 4
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: ea101248-c35d-5f51-9a69-4a3642641252
    version: 4
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 4cda29a0-2b9a-4588-959d-0307a412c2a0
    version: 2
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: 60f5351f-8e10-4ff5-9a6a-b038d2c8e820
    version: 1
---

# Повторное предъявление FlowKit 0.2.1

Замечание к первой редакции касалось объёма экземпляра и отсутствия файлов с результатами пользовательских сценариев. Проверенная ревизия проекта — `a9c1e716432dc46e31da870d7fcba6ecd220d584`. [Указатель сценариев](../../knowledge/scenarios/runtime/index.md) ведёт к пяти выполненным маршрутам.

В [манифесте](../../../instance.yaml) 13 ролей размещения. Для 30 обычных файлов остались только пути в карте. Манифест занимает 5 494 байта вместо 22 538. 27 сочетаний роли и типа проверены командами размещения. Проверка в отдельной копии выпустила новую редакцию исторического концепта и открыла исходную. [Правила экземпляра](../../layout.md)

| Задача | Наблюдаемый итог |
|---|---|
| Обсуждение архитектуры | Один агент воспроизвёл обработку JSON в чистом кодовом проекте. Архитектурное предложение сохранено в стадии `proposed`. [Команды и результат](../../knowledge/scenarios/runtime/10-code-discussion.md) |
| Подключение research | В том же проекте агент создал исследование, опубликовал наблюдение и прочитал отчёт по точной ссылке. Граф вернул связь между владельцами. [Команды и результат](../../knowledge/scenarios/runtime/11-code-research.md) |
| Дерево вики | Проверены общий вход трёх проектов, доступность исследования у двух листьев и восстановление результата из чистой копии. Шесть манифестов упрощены и зарегистрированы в локальной вики `3d4580b`; занятые роли и выбор нативных навыков сохранились. [Команды и результат](../../knowledge/scenarios/runtime/05-wiki-projects.md) |
| Делегирование | На CLI 0.2.1 три отдельных агента прошли всю цепочку. Читатель получил данные через `work show` и только полную процедуру `compare`, подтвердил четыре байта `BLUE`. Обе работы завершились, следующий пункт — `green`. Для публикации проверяющему теперь доступна точная команда из контекста владельца. [Дерево и фактические ответы](../../knowledge/scenarios/runtime/12-agent-delegation.md) |
| Обновление и откат | На чистых копиях проверены смена CLI и обновление двух выбранных листьев вики с обратным переходом. Файлы трёх листьев после отката совпали с исходными байтами. [Команды и результат](../../knowledge/scenarios/runtime/13-upgrade-roundtrip.md) |

Тест документации обходит всю иерархию `core.part_of` от канона и сверяет точные редакции с картой. Технические гарантии версии CLI и исходная проверка поставки описаны в [первом предъявлении](../../../archive/60f5351f-8e10-4ff5-9a6a-b038d2c8e820/v1/instruction-model-runtime.md). Кодовое расширение, демонстрационная вики и исходная запись агентского прогона размещены в соседних локальных каталогах.
