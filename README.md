# FlowKit

FlowKit — локальная CLI, которая собирает инструкции для конкретного агента, находит связанные знания и показывает, где остановилась работа. Движок понимает форматы и операции. Встроенное расширение `core` объясняет, как ими пользоваться. Предметные **расширения** добавляют правила, навыки, шаблоны и даже приложения. **Экземпляр** применяет пакет со своими настройками и данными. Действия выбирает агент, исполнителей запускает его среда.

Например, в `rsvp-dev` с расширением разработки создают приложение для чтения. В `reading` с расширением RSVP через него читают книги. Эти экземпляры независимы. Подключить навык другого проекта, унаследовать правила и объединить знания в вики — три разные операции.

## С чего начать

- **Понять модель:** [что такое пространство](process/knowledge/concepts/flowkit.md), [когда проекты видят знания друг друга](process/knowledge/concepts/knowledge-scope.md) и [откуда берутся процессы](process/knowledge/concepts/process-choice.md).
- **Проследить поручение:** [кто видит прототипирование](process/knowledge/contracts/technical/05-occurrence.md), [как `discuss` ведёт к решению](process/knowledge/packages/code-process/discussion.md), [как `implement` организует реализацию](process/knowledge/packages/code-process/delivery.md). [Увидеть несколько работ и отложить одну](process/knowledge/contracts/technical/12-work-lifecycle.md).
- **Поставить задачу:** [уточнить контракт карточки, не начав реализацию](process/knowledge/scenarios/runtime/15-spaces.md). Пример показывает, как агент находит противоречие, предлагает решение и [выбирает, о чём спросить](process/knowledge/contracts/semantic/initiative.md).
- **Начать свой проект:** [выбрать шаблон расширения](extensions/README.md) через `flowkit project templates code-process@0.7.2` в CLI 0.8.1. Инструкции и шаблоны написаны по-русски. Перед [созданием проекта](process/knowledge/contracts/technical/01-package.md#шаблоны-проекта) агент уточняет язык ответов и новых материалов и передаёт его в `--language`. Выбор относится только к этому проекту. В `code-process@0.7.2` [модели исполнителей и отдельное ревью](process/knowledge/packages/code-process/delivery.md) можно выбрать для проекта или одного запуска. [Разработка и проектная документация](extensions/code-process/README.md) — один проект без выбора режима. Можно начать с любого из двух направлений и вернуться к другому без перенастройки. [Вики](extensions/wiki/README.md) и [исследования](extensions/research/README.md) подключаются независимо.
- **Расширить FlowKit:** [когда достаточно шаблона, а когда нужен пакет](process/knowledge/packages/core/choose-extension.md). [Документация и код продукта](process/knowledge/packages/code-process/index.md) принадлежат одному расширению.
- **Попробовать CLI 0.8.1:** [прочитать текст через RSVP и отдельно открыть проект его разработки](examples/rsvp/README.md), [разобрать противоречие и исправить два Markdown-файла](examples/development/README.md) или [собрать своё расширение для двух проектов](process/knowledge/packages/core/choose-extension.md). [Границы реализации и проверок](process/work/proposals/spaces/status.md).

## Один вопрос — от поиска до правки

В [проекте карточек](examples/development/README.md) спрашивают: «Можно ли сохранить черновик без ссылки на книгу?» После `flowkit session open cards --context` сохраните ключ как `SESSION`. Процесс `discuss` подходит для уточнения правила. Наличие второго процесса `deliver` не означает, что нужно менять код.

```bash
flowkit processes cards discuss --session "$SESSION"
flowkit material find cards 'ссылк' --session "$SESSION"
flowkit material impact cards docs/card.md --session "$SESSION"
```

Контракт требует ссылку при любом сохранении, а пример опирается на прежнюю редакцию. Агент объясняет разницу и предлагает требовать ссылку только при публикации. После решения автора для карты формата 2:

```bash
flowkit material open cards docs/card.md --session "$SESSION"
# Если нет незарегистрированной правки, измените Markdown в редакторе.
flowkit material save cards docs/card.md --session "$SESSION"
```

FlowKit ведёт индекс и архив. Агент проверяет смысл связанного примера. При неожиданной правке он показывает разницу и спрашивает, что с ней делать. Проекты с картой формата 1, включая `flowkit-dev`, продолжают использовать отдельный черновик и `place`. Установка новой версии сама не переводит файлы или проекты на другой формат.

## Как выглядит работа агента

[Указатель сквозных сценариев](process/knowledge/scenarios/runtime/index.md) ведёт от запроса человека к командам, полученным инструкциям и результату. Для просмотра начните с нужного проекта.

| Что хочется увидеть | Файл |
|---|---|
| Агент в чистом кодовом проекте начинает обсуждение архитектуры | [Кодовый проект без подключений](process/knowledge/scenarios/runtime/10-code-discussion.md) |
| Кодовый проект передаёт вопрос в подключённое исследование | [Задание, контекст исследователя и отчёт](process/knowledge/scenarios/runtime/11-code-research.md) |
| Три кодовых проекта получают правила своей ветви в вики | [Дерево вики и входы проектов](process/knowledge/scenarios/runtime/05-wiki-projects.md) |
| Родитель поручает работу подагенту, который запускает ещё одного | [Фактические команды и выдача трём агентам](process/knowledge/scenarios/runtime/12-agent-delegation.md) |
| Проект переключает пакет и возвращается на прежнюю версию | [Обновление и откат](process/knowledge/scenarios/runtime/13-upgrade-roundtrip.md) |
| Автор фиксирует человеческое принятие конкретной редакции | [Отметка human_accepted](process/knowledge/scenarios/runtime/14-human-acceptance.md) |
| Агент продолжает по результату записи и восстанавливает потерянный ответ | [Подтверждение и восстановление](process/knowledge/scenarios/runtime/07-recovery.md) |

Для новых пакетов смотрите [задание из проекта в лабораторию и проверку области вики](extensions/README.md#связать-три-пространства). Первые два исторических прогона в таблице закреплены за `code-process@0.2.0` и `research@0.2.0`. Для их повтора с этими версиями выполните `uv run --offline --locked python tests/replay_code_research.py` из корня FlowKit. Ссылки на исходники, запросы и отчёты исторических прогонов ведут в соседние каталоги `flowkit-code`, `flowkit-wiki`, `flowkit-scenario-results` и локальные файлы той рабочей области. Их версии могут отличаться. Для [примера RSVP](examples/rsvp/README.md) соседние репозитории не нужны. По умолчанию программа берёт пакеты из соседних `flowkit-code` и `flowkit-wiki`, создаёт отдельный workspace и печатает пути к журналу команд и двум отчётам. Пути к пакетам можно передать через `--code-package` и `--research-package`. [Программа воспроизведения](tests/replay_code_research.py)

## Установка

На Linux и macOS запустите установщик из локальной копии репозитория.

```bash
git clone https://github.com/NOTMOVETON/flowkit.git
cd flowkit
./install.sh
flowkit --version
```

Установщик делает команду `flowkit` доступной текущему пользователю из любого каталога. Он использует `uv` и Python 3.10 или новее. Если `uv` отсутствует, скрипт устанавливает его через `curl` из официального дистрибутива Astral. При необходимости `uv` загружает подходящий Python. [Установка uv](https://docs.astral.sh/uv/getting-started/installation/)

Если установщик добавил каталог команд в `PATH`, откройте новый терминал или выполните напечатанную команду `export` в текущем. Чтобы обновить FlowKit после изменения исходников, снова запустите `./install.sh`. [Установочный скрипт](install.sh)

## Как передать поручение исполнителю

Скопируйте два проверочных пакета в отдельный каталог. Команда `init` устанавливает встроенные релизы, включая рекомендованный `core@0.3.8`. Этот пример использует дерево работ и подключённый навык проверки.

```bash
demo="$(mktemp -d)"
cp -R tests/fixtures/v3 "$demo/fixtures"
flowkit init "$demo/workspace"

fk() {
  flowkit --workspace "$demo/workspace" "$@"
}

fk install "$demo/fixtures/mock-beta"
fk install "$demo/fixtures/mock-alpha"
fk register "$demo/fixtures/instances/beta-local"
fk register "$demo/fixtures/instances/alpha"
fk session open alpha --context
```

Первый ответ содержит ключ сессии, руководство FlowKit и правила маршрута проекта. Флаг `--context` добавляет полный вход и текущие работы. Подставьте возвращённый ключ в следующие команды. В проекте alpha проверка принадлежит подключённому экземпляру beta-local.

```bash
printf '%s' BLUE > "$demo/workspace/blue.txt"
fk skill brief alpha create-marker.check --session "$SESSION"
fk work create alpha --id check-blue \
  --input-file "$demo/fixtures/requests/blue-assignment.yaml" --session "$SESSION"
```

[Входной YAML](tests/fixtures/v3/requests/blue-assignment.yaml) сохраняет поручение по ID `check-blue`. Для передачи назначенного навыка достаточно указать исполнителю workspace, проект, ID работы и ключ сессии родителя. Отдельный `--parent-call` связывает вход исполнителя с конкретным вызовом родителя.

```bash
fk session open alpha --parent "$SESSION"
fk work instructions alpha check-blue --session "$CHILD_SESSION"
```

Исполнитель берёт `$CHILD_SESSION` из первого ответа с базовыми правилами зарегистрированного проекта. Во втором FlowKit выбирает навык, сохранённый в работе, и исполнитель получает один Markdown с формулировкой работы, полными инструкциями выбранной проверки и её контрактом, входными данными, ожидаемым результатом и условиями возврата. [Сценарий передачи](process/knowledge/scenarios/runtime/12-agent-delegation.md)

### Сохранение результата

После фактической сверки исполнитель сохраняет итог.

```bash
fk close check-blue --project alpha --revision 1 \
  --note "Прочитано BLUE, точное совпадение подтверждено" \
  --request-id demo-marker-check-close --session "$CHILD_SESSION"
```

Подтверждение сообщает итог для `check-blue`, статус `done` и ревизию 2. При потере ответа можно повторить ту же команду с исходным `--request-id`. [Ответы агенту](process/knowledge/contracts/semantic/agent-responses.md)

CLI по умолчанию возвращает читаемый Markdown. Для структурированных ответов укажите `--format yaml` перед командой. `flowkit operations work.create` показывает паспорт операции, а `flowkit work create --help` — её аргументы. [Команды CLI](process/knowledge/contracts/technical/16-command-api.md)

### Как сообщить о проблеме

По запросу создайте один файл: `flowkit diagnostic report SESSION --summary --output report.md`. Сводка показывает порядок операций, результаты и коды ошибок в дереве сессий без ключей, аргументов и текстов. Добавьте, что ожидали и чем отличался результат. Если проблема в содержании инструкции, полный отчёт без `--summary` позволяет локально разобрать выдачу и её источники. В нём могут быть личные материалы, пути и секреты. Просмотрите файл перед передачей. Действия агента вне FlowKit в журнал не попадают.

## Документация

- [Карта продукта](process/knowledge/concepts/flowkit.md) связывает понятия, контракты, архитектуру, пакеты и сценарии.
- [Ответы агенту](process/knowledge/contracts/semantic/agent-responses.md) описывают выдачу для выбора следующего действия.
- [Технические контракты](process/knowledge/contracts/technical/00-index.md) и [форматы данных](process/knowledge/contracts/technical/17-data-format.md) определяют входы, проверки и наблюдаемые эффекты.
- [Пакеты](process/knowledge/packages/index.md) и [сценарии](process/knowledge/scenarios/runtime/index.md) показывают устройство проектов и взаимодействие исполнителей.
- [Статус пространств](process/work/proposals/spaces/status.md) и [проверки прежней модели инструкций](process/work/proposals/instruction-model/status.md) относятся к разным этапам разработки.
- [Человеческое принятие редакции](process/knowledge/contracts/technical/22-human-acceptance.md) описывает boolean `human_accepted` в `core.note@0.3.3`; [проверки этого изменения](process/work/proposals/human-acceptance/status.md) не подменяют прежний статус реализации.

## Обновление действующих проектов

Новую точную версию пакета можно установить рядом с прежней. Предпросмотр показывает затронутые проекты, изменения файлов и несовместимые сохранённые работы. Применение использует подтверждённый digest плана, а результат сохраняет данные для обратного перехода. [Обновление пакета](process/knowledge/contracts/technical/19-workspace-upgrade.md) · [Встроенные релизы](process/knowledge/contracts/technical/21-bundled-releases.md)

Перед заменой бинарника откройте нужный workspace проверенным CLI и проверьте его формат. Для известной прежней схемы переход создаёт согласованную резервную копию. [Совместимость workspace](process/knowledge/contracts/technical/20-workspace-compatibility.md) · [Проверка обновления FlowKit и кодового пакета](process/knowledge/scenarios/runtime/09-project-upgrades.md)

## Разработка

[Восстановление `flowkit-dev` из Git](process/history/README.md) подключает локальный кодовый процесс, опубликованные материалы и действующие состояния разработки.

```bash
uv sync --locked
uv run --locked pytest -q
uv build --out-dir /tmp/flowkit-build
```

Тесты подготавливают временные рабочие области. Сборка сохраняет wheel и исходный архив в `/tmp/flowkit-build/`.
