# Готовые расширения для FlowKit 0.6.0

Один пакет можно поставить без двух других. Для всех нужен `core@0.3.5` с его зависимостями — их устанавливает `init` из FlowKit 0.6.0. В отличие от [учебного примера](../examples/development/README.md), здесь есть самостоятельные практики и пустые рабочие пространства, без истории и демонстрационных данных.

| Где предстоит работать | Что установить | Что скопировать |
|---|---|---|
| Проектирование и разработка продукта | [code-process](code-process/README.md) | `code-process/instance` → `cards` |
| Проектная документация одного или нескольких продуктов без разработки | тот же `code-process` | `code-process/docs-only` → `manual` |
| Общая библиотека и правила для её ветвей | [wiki](wiki/README.md) | `wiki/instance` → `library` |
| Самостоятельная проверка источников и эксперименты по поручению | [research](research/README.md) | `research/instance` → `lab` |

## Установить одно расширение

Команды ниже выполняются в Bash из корня репозитория FlowKit. Проверьте `flowkit --version`. Если в `PATH` осталась прежняя версия, укажите путь к CLI 0.6.0 в `FLOWKIT`, например `export FLOWKIT="$PWD/.venv/bin/flowkit"` для подготовленного окружения разработки. `install` принимает каталог пакета с `extension.yaml`, а `register` — отдельную рабочую копию с `instance.yaml`.

```bash
W=$(mktemp -d)
fk() { "${FLOWKIT:-flowkit}" --workspace "$W" "$@"; }
"${FLOWKIT:-flowkit}" init "$W"
fk install extensions/code-process
cp -R extensions/code-process/docs-only "$W/manual"
fk register "$W/manual"
fk session open manual --context
```

Спросите агента: «Где мы определяем, нужна ли ссылка на книгу для сохранения карточки?» В новом справочнике ещё нет ответа. Агент должен проверить источники, назвать пробел и предложить различить черновик и публикацию, а не утверждать непроверенное или начинать реализацию. Для рабочего проекта до регистрации задайте свободный `id`, обновите одноимённую команду в `AGENTS.md` и внесите факты в `project.md`. Для следующих вызовов в сессии добавляйте `--session КЛЮЧ` из её ответа.

## Связать три пространства

Продолжите в той же оболочке. Подготовим новый `cards` внутри библиотеки и поручим вопросы лаборатории **вне** вики. Уже зарегистрированный `manual` остаётся независимым.

```bash
fk install extensions/wiki
fk install extensions/research
cp -R extensions/wiki/instance "$W/library"
cp -R extensions/research/instance "$W/lab"
cp -R extensions/code-process/instance "$W/cards"
printf '\nparent: library\nconnections: {research: lab}\n' >> "$W/cards/instance.yaml"
fk register "$W/library"
fk register "$W/lab"
fk register "$W/cards"
fk session open cards --context
fk skill brief cards library::curate
fk skill brief cards discuss.investigate
fk material find cards ISBN --wiki
```

`library::curate` доступен по родительской цепочке. `discuss.investigate` появился благодаря подключению. Общий поиск работает только по `library` и `cards`; пока заметок нет, результат пуст. Чтобы увидеть разницу, заведите в библиотеке заметку с ISBN и сравните поиск из `cards` с ключом `--wiki` и без него. Общий поиск не даёт разрешения изменять соседа.

Для локальной настройки **только архитектора** возьмите другой пример: [RSVP](../examples/rsvp/README.md). Там нет связи `research` для всего обсуждения. Архитектор может прочитать контракт прототипирования и отказаться от лишнего эксперимента. Для проверки всей цепочки на [контрольных входах](../tests/fixtures/spaces/extensions.yaml) запустите `uv run --offline --locked python -m pytest -q tests/test_extensions.py tests/test_coordinators.py`. Там добавлена промежуточная ветвь `books`, реальные заметки, поручение дочерней сессии и возврат отчёта. Это проверка контрактов и выдачи CLI; агент выполняет задания в своей среде.

## Что не меняется при установке

Пакеты `code-process@0.5.1`, `wiki@0.5.0` и `research@0.5.0` ставятся явно из исходного дерева или распакованного архива исходников. Они не входят в автоматическую установку core. Шаблоны рассчитаны на новые проекты с картой формата 2. Не копируйте их поверх существующих `map.yaml`, `work/tree.yaml` или правил проекта. Установка не обновляет действующие экземпляры, не переводит заметки между типами и не объединяет графы старых проектов. Для прежних данных оставьте их точные зависимости и порядок публикации. [Обновление и откат](../process/knowledge/contracts/technical/19-workspace-upgrade.md).
