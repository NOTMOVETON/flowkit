# RSVP: одно приложение, два экземпляра

В `rsvp-dev` разрабатывают расширение RSVP. В `reading` с его помощью читают. Пакет `rsvp@0.1.0` содержит [небольшое приложение](extension/app/read.py), правила и навык `read-book`. Разработчикам нужен `code-process`, а читателю — нет. Ни материалы, ни разрешения одного проекта не переносятся в другой.

## Прочитать текст

В Bash из `examples/rsvp/` с FlowKit 0.6.0 и Python 3:

```bash
demo="$(mktemp -d)"
cp -R reading "$demo/reading"
flowkit init "$demo/workspace"
fk() { flowkit --workspace "$demo/workspace" "$@"; }
fk install "$PWD/extension"
fk register "$demo/reading"
fk session open reading --context
fk skill instructions reading read-book
fk instructions pkg:rsvp@0.1.0 app/read.py
```

Установка фиксирует текст `app/read.py` в снимке пакета, но не запускает его и не ставит зависимости. Последняя команда показывает установленный исходник. Проверьте код перед запуском. Для этой демонстрации используйте неизменённый исходник из поставки:

```bash
python3 extension/app/read.py "$demo/reading/sample.txt" --start 2 --delay 0
```

Приложение выдаст «рекой.», «Лодка», «ждёт.» по одному слову на строку. Без `--delay 0` между словами есть пауза. При Ctrl+C приложение подсказывает следующий индекс. Оно не меняет книгу и не сохраняет позицию само.

## Дать прототипирование только архитектору

Продолжите в той же оболочке. Создайте **отдельный** проект исходников и лабораторию. В этом примере Python и PyYAML нужны только автору для подготовки конфигурации из [статического входа](../../tests/fixtures/spaces/extensions.yaml). У читателя нет такой зависимости.

```bash
fk install ../../extensions/research
fk install ../../extensions/code-process
cp -R ../../extensions/research/instance "$demo/lab"
cp -R ../../extensions/code-process/instance "$demo/rsvp-dev"
cp -R extension "$demo/rsvp-dev/extension"
python3 - "$demo/rsvp-dev" <<'PY'
from pathlib import Path
import sys, yaml
project = Path(sys.argv[1])
manifest = project / 'instance.yaml'
local = yaml.safe_load(Path('../../tests/fixtures/spaces/extensions.yaml').read_text())['rsvp']['development']
config = yaml.safe_load(manifest.read_text())
config.setdefault('occurrences', {}).update(local.pop('occurrences'))
manifest.write_text(yaml.safe_dump({**config, **local}, allow_unicode=True, sort_keys=False))
entry = project / 'AGENTS.md'
entry.write_text(entry.read_text().replace('session open cards', 'session open rsvp-dev'))
(project / 'project.md').write_text('Разрабатываем расширение RSVP в extension/. Используем только синтетический текст. Данные читателей недоступны.\n')
PY
fk register "$demo/lab"
fk register "$demo/rsvp-dev"
fk session open rsvp-dev --context
fk skill children rsvp-dev discuss
fk skill children rsvp-dev architecture
fk skill children rsvp-dev discuss.architecture
fk skill view rsvp-dev discuss.architecture.prototype contract
```

```text
rsvp-dev · code-process                reading · rsvp
├── discuss                             └── read-book
│   ├── scenarios
│   ├── architecture
│   │   └── prototype → lab
│   └── document
├── architecture (без prototype)
└── implement
```

Это часть дерева. `connections.experiments` указывает на лабораторию, а `occurrences.discuss.architecture` задаёт место применения. Локальные `instructions` просят архитектора согласовать вопрос **до** пробы. `brief` объясняет, зачем она нужна, `contract` — какие пять входов подготовить. Ограничения для исполнителя задаёт `shared`. Если достаточен разбор исходника, эксперимент не нужен. При передаче исполнитель получает назначение через `work instructions`, а не полное обсуждение. [Проверка передачи](../../tests/test_coordinators.py).

Правки в `rsvp-dev/extension` не меняют зарегистрированную библиотеку. Для новой поставки выпустите новую версию пакета и отдельно согласуйте [обновление экземпляра](../../process/knowledge/contracts/technical/19-workspace-upgrade.md).
