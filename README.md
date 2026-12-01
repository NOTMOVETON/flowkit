# FlowKit

FlowKit — локальная CLI для работы с несколькими проектами и параллельными агентскими процессами на одном компьютере. Агент получает через неё назначение, инструкции, контракты, материалы и состояние проекта. Агентская среда выполняет внешнюю работу и управляет исполнителями.

## Как выглядит работа агента

[Указатель сквозных сценариев](process/knowledge/scenarios/runtime/index.md) ведёт от запроса человека к командам, полученным инструкциям и результату. Для просмотра начните с нужного проекта.

| Что хочется увидеть | Файл |
|---|---|
| Агент в чистом кодовом проекте начинает обсуждение архитектуры | [Кодовый проект без подключений](process/knowledge/scenarios/runtime/10-code-discussion.md) |
| Кодовый проект передаёт вопрос в подключённое исследование | [Задание, контекст исследователя и отчёт](process/knowledge/scenarios/runtime/11-code-research.md) |
| Три кодовых проекта получают правила своей ветви в вики | [Дерево вики и входы проектов](process/knowledge/scenarios/runtime/05-wiki-projects.md) |
| Родитель поручает работу подагенту, который запускает ещё одного | [Фактические команды и выдача трём агентам](process/knowledge/scenarios/runtime/12-agent-delegation.md) |
| Проект переключает пакет и возвращается на прежнюю версию | [Обновление и откат](process/knowledge/scenarios/runtime/13-upgrade-roundtrip.md) |

Для повтора первых двух сценариев выполните `uv run --offline --locked python tests/replay_code_research.py` из корня FlowKit. По умолчанию программа берёт пакеты из соседних `flowkit-code` и `flowkit-wiki`, создаёт отдельный workspace и печатает пути к журналу команд и двум отчётам. Пути к пакетам можно передать через `--code-package` и `--research-package`. [Программа воспроизведения](tests/replay_code_research.py)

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

## Первое чтение

Из корня репозитория скопируйте проверочные пакеты и проекты в отдельный временный каталог. `init` устанавливает встроенные релизы `core@0.2.0` и `core@0.2.1`. Для новых проектов рекомендуется `core@0.2.1`. В этом примере проверочные пакеты явно выбирают `core@0.2.0`.

```bash
demo="$(mktemp -d)"
cp -R tests/fixtures/v2 "$demo/fixtures"
flowkit init "$demo/workspace"

fk() {
  flowkit --workspace "$demo/workspace" "$@"
}

fk install "$demo/fixtures/mock-beta"
fk install "$demo/fixtures/mock-alpha"
for instance in mock-root mock-branch beta-mirror beta-local alpha; do
  fk register "$demo/fixtures/instances/$instance"
done

fk session open alpha --context
fk skill describe alpha create-marker.marker
fk roadmap next alpha release
```

Первый ответ содержит ключ сессии, руководство core, общие правила корня и ветви и контекст проекта. Укажите возвращённый ключ через `--session`, чтобы связать дальнейшие команды с этой сессией. Просмотр контекста и плана сохраняет их текущее состояние. `work create` принимает фактическое назначение из YAML и сохраняет выбранное применение навыка. `work instructions` возвращает инструкции для сохранённого выбора. [Первое задание в alpha](process/knowledge/scenarios/runtime/01-fresh-alpha.md)

CLI по умолчанию возвращает читаемый Markdown. Для структурированных ответов укажите `--format yaml` перед командой. `flowkit operations work.create` показывает паспорт операции, а `flowkit work create --help` — её аргументы. Исторический отчёт создаётся по явному запросу `flowkit diagnostic report SESSION --output FILE`. [Команды CLI](process/knowledge/contracts/technical/16-command-api.md)

## Документация

- [Карта продукта](process/knowledge/concepts/flowkit.md) связывает понятия, контракты, архитектуру, пакеты и сценарии.
- [Ответы агенту](process/knowledge/contracts/semantic/agent-responses.md) описывают выдачу для выбора следующего действия.
- [Технические контракты](process/knowledge/contracts/technical/00-index.md) и [форматы данных](process/knowledge/contracts/technical/17-data-format.md) определяют входы, проверки и наблюдаемые эффекты.
- [Пакеты](process/knowledge/packages/index.md) и [сценарии](process/knowledge/scenarios/runtime/index.md) показывают устройство проектов и взаимодействие исполнителей.
- [Статус реализации](process/work/proposals/instruction-model/status.md) отделяет выполненные проверки от запланированных.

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
