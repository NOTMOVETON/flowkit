---
id: ea101248-c35d-5f51-9a69-4a3642641252
version: 8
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
    id: c6b178ca-613f-56fb-b791-8383044462b6
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: 1fef378a-52db-5628-ad88-cec35554adf4
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: dd0fa634-7377-568f-9d02-90fdce1edb4f
    version: 2
- relation: core.based_on@0.3.0
  target:
    kind: note
    id: ea101248-c35d-5f51-9a69-4a3642641252
    version: 2
---

# Как wiki даёт трём кодовым проектам общие правила и навык?

**Запрос.** «Добавь к читательскому указателю и учебным карточкам третий проект для заметок о выпуске. Во всех трёх оставь общие правила wiki и собственные локальные данные. Из указателя проверь, влияет ли регистр фамилии на поиск».

Исходный маршрут `wiki-root → demo-projects` содержит `demo-reading-index` и `demo-study-cards`. От корня также доступен отдельный владелец `research-library`. Для нового leaf зарезервирован `demo-release-notes`. Проверенный результат хранится в локальном `flowkit-wiki`; для повторения нужны точные локальные поставки wiki, research и code-process. Готовые файлы третьего проекта уже входят в checkout wiki. Повтор используйте в чистой копии, отделив первоначальную регистрацию первых двух листьев от регистрации третьего.

## Третий проект

Скопируйте или откройте чистый checkout `flowkit-wiki`, и укажите в `CODE` путь к архивной поставке кодового пакета для этого прогона. Выполните из корня копии. Копии существующих нативных проекций `.agents/skills/flowkit` могут содержать путь исходного workspace. В чистом Git checkout эти управляемые файлы создаются заново при регистрации.

```bash
flowkit init .
flowkit install "${CODE:?Set CODE to the archived package directory}"
flowkit install extensions/wiki
flowkit install extensions/research
flowkit register instances/wiki-root
flowkit register instances/demo-projects
flowkit register instances/research-library
flowkit register projects/demo-reading-index
flowkit register projects/demo-study-cards
flowkit --format yaml session open demo-study-cards --context >cards-session.yaml
S=$(sed -n 's/^  session: //p' cards-session.yaml)
flowkit skill brief demo-study-cards wiki-root::create-instance --session "$S"
flowkit skill instructions demo-study-cards wiki-root::create-instance --session "$S"
```

Сессия выдаёт core, правила `wiki-root`, правила `demo-projects`, назначение и стиль карточек, их каталог навыков и локальные слоты. Экспорт `wiki-root::create-instance` берётся из манифеста корня и реестра `wiki@0.2.0/process.yaml`, владелец навыка `wiki-root`. `brief` требует `purpose`, `parent`, `id`, `package`, `directory` и возвращает зарегистрированный ID, путь и проверенные команды входа. Полная инструкция задаёт отдельный каталог, подготовку `instance.yaml`, `layout.md`, `AGENTS.md` и начальных ресурсов выбранного пакета, регистрацию и проверку входа. В сохранённой работе `wiki-root/mount-release-notes` это назначение имеет `directory: projects/demo-release-notes`, `id: demo-release-notes`, `parent: demo-projects`, `package: code-process@0.2.0`. Проект подготовки `demo-study-cards`, исполнительская область `wiki-root`. Подготовленные файлы в готовом checkout служат входом регистрации.

```bash
flowkit register projects/demo-release-notes --session "$S"
flowkit instances --session "$S"
flowkit --format yaml session open demo-release-notes --context >notes-session.yaml
N=$(sed -n 's/^  session: //p' notes-session.yaml)
flowkit skill brief demo-release-notes wiki-root::create-instance --session "$N"
flowkit skill brief demo-release-notes prepare --session "$N"
flowkit skill children demo-release-notes discuss --session "$N"
flowkit skill brief demo-release-notes discuss.investigate --session "$N"
```

| Лист | Локальный компонент | Общий вход и область исследования |
|---|---|---|
| `demo-reading-index` | `reading_index.py`, `catalog.json` | Правила корня и ветви, стиль указателя и связь `research: research-library`. |
| `demo-study-cards` | `study_cards.py` | Те же правила предков, отдельный стиль карточек и своя обвязка исследования. |
| `demo-release-notes` | `release_notes.py`, `releases.json` | Те же правила предков, локальный `prepare`, квалифицированный экспорт. Запрос `discuss.investigate` вернул `connection_unbound` с владельцем `demo-release-notes` и алиасом `research`. |

У всех трёх кодовых листьев выбран `code-process@0.2.0`, роль владельца сохраняется у каждого отдельно. В полном входе корень требует одного вопроса на заметку и точной редакции источника. Следом ветвь требует воспроизводимого локального входа, результата и команды проверки. Затем появляются локальные файлы выбранного проекта. Для `demo-release-notes` `skill children discuss` вернул `scenarios` и `architecture`. Сохранённая работа `mount-release-notes` имеет состояние `mount · verified · revision 5`, шаг `verify-entry`, а пункт `space/add-release-notes` завершён. Проверка чистого CLI повторила регистрацию, сборку контекста и выбор навыков. Во всех трёх корнях `python -m unittest -q` прошёл.

## Исследование из указателя

```bash
flowkit --format yaml session open demo-reading-index --context >index-session.yaml
I=$(sed -n 's/^  session: //p' index-session.yaml)
flowkit skill brief demo-reading-index discuss.investigate --session "$I"
flowkit skill instructions demo-reading-index discuss.investigate.prototype --session "$I"
(cd projects/demo-reading-index && python reading_index.py ORWELL && python reading_index.py Orwell)
flowkit work show research-library compare-author-queries --session "$I"
flowkit work show research-library check-author-case --session "$I"
flowkit read demo-reading-index dd9d196e-e6d2-4bfe-a539-89d132fc1057@1 --session "$I"
flowkit graph demo-reading-index dd9d196e-e6d2-4bfe-a539-89d132fc1057@1 --direction outgoing --session "$I"
```

Соединение `demo-reading-index.connections.research` приводит `discuss.investigate` к `research-library` через объявление кодового пакета. В `brief` входят вопрос, источники, критерий и место отчёта, а затем три Markdown-файла запроса, результата и стиля читательского указателя. Полная инструкция prototype выдала core, общие правила wiki и ветви, назначение и стиль указателя, метод исследовательского владельца, после них контракт опыта и тело `research@0.2.0/skills/prototype/SKILL.md`. `ORWELL` и `Orwell` фактически вернули одинаковый список `["orwell-1984"]` в каталоге из двух записей. Сохранённый опыт `compare-author-queries` имеет `observed`, ревизию 4. Исследование `check-author-case` имеет `reported`, ревизию 5. Отчёт указателя `dd9d196e-e6d2-4bfe-a539-89d132fc1057@1` ссылается через `core.based_on@0.2.0` на наблюдение `bb9d4c39-4ea2-49fb-9b2f-1d4cf366f731@1` владельца `research-library`. Результат исходного запуска записан в сессии указателя `370487c2b36246b9a76fcb7fe3250ed6` и дочерней сессии исследования `1c318db2dbd04311ad53ca681b5b040d`. Для чтения точных материалов в свежей копии выполните шаги восстановления архива из README локального `flowkit-wiki`.

Порядок записи работы, опыта, отчёта и графа показан отдельно [на кодовом проекте без общей wiki](11-code-research.md). [Устройство wiki](../../packages/wiki/index.md) · [Регистрация](../../packages/wiki/registration.md) · [Исследовательские материалы](../../packages/research/materials.md).

[Локальная wiki и её команды восстановления](../../../../../flowkit-wiki/README.md) · [Манифест указателя](../../../../../flowkit-wiki/projects/demo-reading-index/instance.yaml).

## Проверка после упрощения экземпляров

На ревизии локальной вики `3d4580b` шесть манифестов вместе занимают 20 615 байт. У всех строк навигации по README остался только путь. Для каждого проекта отдельно сверены SHA-256 зарегистрированного манифеста, выдача контекста и выбор локальных навыков. Чистая установка восстановила отчёт указателя и связь с исследовательской библиотекой. [Три фактических входа и граф](../../../../../flowkit-scenario-results/README.md)
