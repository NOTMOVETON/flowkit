---
type: core.note@0.1.5
id: ea101248-c35d-5f51-9a69-4a3642641252
relations:
- relation: core.part_of@0.1.5
  target:
    kind: note
    id: b54eec44-6c40-5163-8d58-24014a75b154
    version: 2
- relation: core.illustrates@0.1.5
  target:
    kind: note
    id: c6b178ca-613f-56fb-b791-8383044462b6
    version: 2
- relation: core.illustrates@0.1.5
  target:
    kind: note
    id: 1fef378a-52db-5628-ad88-cec35554adf4
    version: 2
- relation: core.illustrates@0.1.5
  target:
    kind: note
    id: dd0fa634-7377-568f-9d02-90fdce1edb4f
    version: 2
version: 2
---

# Как из общей wiki подключить третий проект и провести исследование?

**Запрос.** «У нас уже два демонстрационных проекта. Добавь рядом третий, для заметок о выпуске. Из проекта читательского указателя проверь, как регистр фамилии влияет на результаты поиска. Во всех проектах должны работать общие правила нашей wiki».

В исходном дереве есть `wiki-root`, дочерняя ветвь `demo-projects`, два листа `demo-reading-index` и `demo-study-cards`. От корня также доступен отдельный экземпляр `research-library`. Третий leaf `demo-release-notes` ещё свободен. Место работы — локальное изолированное пространство `flowkit-wiki`; существующие сторонние репозитории в этом опыте не используются. Образец структуры и ролей дан в [схеме wiki](../../packages/wiki/index.md) и [спецификации регистрации](../../packages/wiki/registration.md), приём исследования — в [контракте исследовательского пакета](../../packages/research/handoff.md). Полная YAML-фикстура механизма root/branch, exports, многократного связывания и локальных styles приведена в [экземплярах mock](../../packages/mocks/instances.md).

```mermaid
flowchart TD
  W[wiki-root] --> B[demo-projects]
  B --> L[demo-reading-index]
  B --> C[demo-study-cards]
  B --> N[demo-release-notes]
  W --> R[research-library]
  L -. research .-> R
```

## Создание третьего листа

```bash
flowkit instances
flowkit session open demo-study-cards --context
flowkit skill brief demo-study-cards wiki-root::create-instance --session "$S"
flowkit skill instructions demo-study-cards wiki-root::create-instance --session "$S"
```

Во входной сборке ожидаются core, общие инструкции wiki-root, политика demo-projects и собственные правила карточек. В каталоге доступна команда квалифицированного экспортированного навыка `wiki-root::create-instance`. Её полный вывод сообщает, какие данные оператор должен подготовить. Он проверяет, что ID, выбранная ветвь и каталог свободны, создаёт в новом демонстрационном каталоге `instance.yaml`, `layout.md`, `AGENTS.md`, локальные правила, карту и начальные ресурсы из объявлений `code-process@0.2.0`. В уже зарегистрированном `demo-reading-index` настроены связь `research: research-library`, зависимость `research@0.2.0`, роль `research_reports` с точным типом `research.report@0.2.0` и сборка `research-handoff`. В этом опыте его ресурсы остаются исходными. При создании нового листа добавляют локальные ресурсы code-process. Создание файлов выполняется средствами среды агента. До регистрации проверяемый результат — подготовленные файлы в новом корне, а в списке зарегистрированных экземпляров по-прежнему два кодовых листа.

```bash
flowkit register "$NEW_PROJECT/instance.yaml"
flowkit instances
flowkit session open demo-release-notes --context
flowkit skill brief demo-release-notes initialize --session "$N"
flowkit skill children demo-release-notes discuss --session "$N"
flowkit skill brief demo-release-notes discuss.investigate --session "$N"
```

Система должна подтвердить ID `demo-release-notes`, реальный зарегистрированный путь, точную версию code-process и parent `demo-projects`. Проверяется порядок `wiki-root → demo-projects → demo-release-notes`, затем адресный доступ к shared create-instance и к собственному `initialize`. В доступных дочерних вхождениях `discuss` нет `investigate`. Прямой запрос заканчивается ошибкой с алиасом `research`. У всех трёх проектов сохраняются разные рабочие каталоги и данные, хотя пакет один. Человек может открыть каждый лист из другого CWD с правильным `--workspace`. Если в корне уже зарегистрирован `demo-release-notes` из другого каталога, операция должна вернуть конфликт, не менять прежний project root и не переезжать в чужой каталог.

## Исследование с ограниченным проектным контекстом

Исходный вопрос принадлежит `demo-reading-index`. Агент открывает его вход и проверяет объявленное подключение:

```bash
flowkit session open demo-reading-index --context
flowkit skill children demo-reading-index discuss --session "$R"
flowkit skill brief demo-reading-index discuss.investigate --session "$R"
flowkit skill instructions demo-reading-index discuss.investigate --session "$R"
flowkit skill instructions demo-reading-index discuss.investigate.prototype --session "$R"
```

Приёмник должен увидеть вопрос о зависимости поиска от регистра, область опытов с двумя локальными примерами имён, критерий и назначение отчёта. У `investigate` проект формирования задания — `demo-reading-index`, поставщик процедуры и выбранный instance — `research-library`. Полная инструкция включает объявленный baseline читательского проекта: применимые общие соглашения wiki/ветви и стиль объяснения. Метод проверки источников, формат наблюдения и отчёта приходят от research. В контексте prototype дополнительно ожидаются входные строки, разрешённая область изменений, способ повторения и критерий сравнения. Координатор может выполнить опыт локально либо передать его отдельной сессии. Сама команда `skill instructions` не запускает ни исследование, ни новый процесс.

Агент проводит опыт на этих двух примерах и фиксирует вход, вывод и ограничения. Отдельные проектные файлы в `research-handoff` задают локальные источники, форму возвращаемой ссылки и порядок «вывод, затем опыт». Он запрашивает `flowkit placement context demo-reading-index --role research_reports --type research.report@0.2.0` и передаёт `map_revision` в `place --map-revision N` при публикации в согласованном месте. Повторный опыт с другим проектом может использовать тот же пакетный путь и исследовательский экземпляр при собственных файлах входа, выхода и оформления. Затем читает его в экземпляре читателя по возвращённому `ID@VERSION`. Для пользователя результатом служат три доступных проекта и чтение конкретной версии отчёта в согласованном месте. Ход кодового ревью или принятие поставочного среза не входят в порученное исследование и не должны появиться из-за общего предка.

**Приёмка.** Проверить маршрут всех трёх листьев, квалифицированный экспорт, доступ к выбранному исследовательскому instance, наличие project baseline у исследователя и отсутствие у prototype инструкции о принятии кодового среза человеком. У листа без связи `research` каталог и `children` показывают доступные локальные навыки. Прямое чтение `discuss.investigate` сообщает конкретный недоступный alias, регистрация и локальный `initialize` доступны. Неверный `ID@VERSION` обнаруживается точным чтением в экземпляре заказчика.

Точный межпакетный путь подтверждается [реестром представлений code-process](../../packages/code-process/views.md), а поля и тип доставляемого артефакта — [спецификацией материалов research](../../packages/research/materials.md).
