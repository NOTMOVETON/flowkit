# Как проверить изменение FlowKit и не задеть свои данные?

В каждой оболочке до запуска любого кода FlowKit задайте `FLOWKIT_HOME` — пустую временную папку. Прогоните четыре папки тестов через `pytest`, а руками пробуйте изменённую программу в проекте вне репозитория. С `FLOWKIT_HOME` разрешения, установленные расширения, секреты, настройки и кэш программы лежат в этой папке, а ваши остаются нетронутыми.

Это нужно, как только вы сами пользуетесь FlowKit на компьютере, где его меняете. Тестовый скрипт без переменной установил бы вам свои пробные расширения или разрешил проект, которого вы не видели.

```mermaid
flowchart TB
    subgraph moved["FLOWKIT_HOME переносит"]
        cfg["Настройки, разрешения,<br/>секреты"]
        ext["Установленные<br/>расширения"]
        cache["Кэш и модели"]
    end
    subgraph stays["Не переносит"]
        proj["Проект: заметки,<br/>карты, состояние"]
        unit["Службы systemd"]
        env["Настройки Claude Code<br/>и Codex"]
    end
    moved ~~~ stays
```

То, что переменная не переносит, приходится беречь отдельно.

<!-- setup
shim="$(command -v flowkit)"
repo="$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$shim")"
python="$(sed -n '1s/^#!//p' "$shim")"
mkdir -p ~/flowkit/tests ~/flowkit/docs/reference
cp -r "$repo/flowkit" "$repo/scripts" "$repo/pyproject.toml" ~/flowkit/
cp -r "$repo/tests/kernel" "$repo/tests/adapters" ~/flowkit/tests/
cp -r "$repo/docs/reference/commands" ~/flowkit/docs/reference/
find ~/flowkit -name __pycache__ -prune -exec rm -r {} +
sed -i "3s|'.*'|'$HOME/flowkit'|" "$shim"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$HOME/flowkit' exec '$python' -B \"\$@\""; } > "$(dirname "$shim")/python"
chmod +x "$(dirname "$shim")/python"
mkdir -p ~/trial && cd ~/trial
flowkit init
mkdir -p robotics/claims
printf '# Захват\n\n## Почему проскальзывает\n\nГладкая накладка.\n\n## Что проверить\n\n### Сила\n' > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
cd ~/flowkit
-->

## 1. Защитите свои данные

Вы находитесь в копии репозитория, здесь это `~/flowkit`.

<!-- run -->
```sh
cd ~/flowkit
export FLOWKIT_HOME=$(mktemp -d)
flowkit config > /dev/null
echo "home: ${FLOWKIT_HOME:+a temporary folder}"
```

<!-- output -->
```
home: a temporary folder
```

Переменная действует только в этой оболочке. Второму терминалу, скрипту из cron или агенту, который открывает новую оболочку на каждую команду, она нужна заново. Пишите её в той же строке или том же скрипте, что и команду, а не один раз в начале работы.

Чего `FLOWKIT_HOME` не переносит:

- **Проект.** Заметки, карты и состояние меняются там, где лежит проект. Отсюда пробный проект вместо настоящего.
- **Файлы служб `systemd`.** `flowkit service-enable` пишет их в папку настроек пользователя при любом `FLOWKIT_HOME`. Руками эту команду не пробуйте. Тесты используют поддельный `systemctl` и другой `HOME`.
- **Настройки сред агента.** Установка плагина в Claude Code или Codex меняет их собственные файлы.

## 2. Прогоните тесты

```sh
export FLOWKIT_HOME=$(mktemp -d)
uv run --project . --locked pytest tests/kernel tests/adapters tests/extensions tests/docs
```

Называйте все четыре папки. Голый `pytest` соберёт ещё файлы прямо в `tests/` и папку `tests/engine`, а они относятся к другой, старой программе в этом репозитории.

| Папка | Что там падает, если что-то не так |
|---|---|
| `tests/kernel` | команда, формат файла, граница между модулями |
| `tests/adapters` | опция командной строки, инструмент MCP-сервера, хук, файл плагина |
| `tests/extensions` | текст или операция Core, `authoring` или примера |
| `tests/docs` | пример в документе печатает другое, битая ссылка, устаревший справочник команд |

Во время работы запускайте только близкое. Папки в `tests/kernel` названы по областям кода, а что упало, видно в `result.txt`:

<!-- run -->
```sh
cd ~/flowkit
export FLOWKIT_HOME=$(mktemp -d)
python -m pytest -q tests/kernel/sessions > result.txt && echo "sessions: all passed"
python -m pytest -q tests/kernel/test_kernel_architecture.py > result.txt && echo "borders: all passed"
```

<!-- output -->
```
sessions: all passed
borders: all passed
```

Второй файл проверяет границы и идёт секунду-две. Запускайте его после каждого нового импорта: [кто кем может пользоваться](../architecture/layers.md).

Каждый тест получает от `tests/kernel/conftest.py` свои `FLOWKIT_HOME`, `HOME` и пустую рабочую папку. Переменную всё равно задавайте: она защищает от кода, который выполняется до фикстуры, и от нового теста, где о ней забыли. Тестам не нужны ни сеть, ни Claude Code, ни Codex. Один файл, `test_kernel_search_quality.py`, требует настоящих поисковых моделей и пропускается, если `FLOWKIT_TEST_MODELS` не называет папку с ними.

## 3. Напишите тест на своё изменение

Команду проверяют через `dispatch`, как её зовут обёртки, а не через внутреннюю функцию. Фикстура `project` — разрешённый пустой проект, в `sample` установлено маленькое расширение. Их методы `ok` и `fails` вызывают команду и проверяют исход. Это `tests/kernel/storage/test_kernel_two_folders.py`:

<!-- file: tests/kernel/storage/test_kernel_two_folders.py -->
```python
"""Notes of one name in two folders."""


def test_two_notes_of_one_name_get_different_ids(project):
    project.ok("connect", extension="core", folder="robotics")
    project.write("robotics/claims/grip.md", "# Grip\n")
    project.write("robotics/tests/grip.md", "# Test of the grip\n")
    done = project.ok("register", instance="robotics", paths=["claims/grip.md", "tests/grip.md"])
    assert [note["id"] for note in done["notes"]] == ["grip", "grip-2"]


def test_a_note_outside_the_instance_is_refused(project):
    project.ok("connect", extension="core", folder="robotics")
    project.write("elsewhere.md", "# Elsewhere\n")
    project.fails("register", "invalid_path", instance="robotics", paths=["../elsewhere.md"])
```

<!-- run -->
```sh
cd ~/flowkit
export FLOWKIT_HOME=$(mktemp -d)
python -m pytest -q tests/kernel/storage/test_kernel_two_folders.py | grep -o "[0-9]* passed"
```

<!-- output -->
```
2 passed
```

Первый тест проверяет то, что должно работать, второй — что должно быть отклонено и с каким кодом. Изменению нужны оба. Логика без файлов, например слияние или разбор, получает тест самой функции.

Эти методы вызывают `dispatch(..., human=True)`, то есть отвечают за человека. В папке, которую тест выбросит, это правильно. **Никогда не разрешайте так что-либо в настоящем проекте:** вопрос нужен, чтобы человек видел, что разрешает.

## 4. Попробуйте руками

`flowkit` на вашем компьютере может быть установленной версией, а не вашей копией. Называйте копию явно:

```sh
export FLOWKIT_HOME=$(mktemp -d)
mkdir -p /tmp/trial && cd /tmp/trial
uv run --project ~/flowkit python -m flowkit.adapters.cli init
uv run --project ~/flowkit python -m flowkit.adapters.cli status
```

`init` — команда для человека и спрашивает в терминале, поэтому в скрипте и у агента не сработает. Агент, который меняет FlowKit, пишет для пробного проекта короткий скрипт на Python:

<!-- file: ../trial/prepare.py -->
```python
import os
from pathlib import Path

from flowkit.kernel.api import dispatch

assert os.environ.get("FLOWKIT_HOME"), "Set FLOWKIT_HOME to a temporary folder first."
root = Path.home() / "second-trial"
root.mkdir()
print(dispatch("init", {}, human=True, root=root)["ok"])
print(dispatch("connect", {"extension": "core", "folder": "robotics"}, human=True, root=root)["address"])
```

<!-- run -->
```sh
export FLOWKIT_HOME=$(mktemp -d)
cd ~/trial
python prepare.py
```

<!-- output -->
```
True
robotics
```

Пробный проект держите вне репозитория. Внутри него FlowKit мог бы принять за проект другую папку, а пробные файлы могли бы попасть в коммит. Если пробуете обёртку, её хуки и MCP-сервер тоже должны запускать вашу копию. `FLOWKIT_BIN` называет программу, которую запускают плагины для Claude Code и Codex и которую получают программы расширений.

## 5. Что ещё приносит изменение

- Аннотации типов и docstring у каждой публичной функции. Код работает на Python 3.10. Неиспользуемого кода нет.
- Тест на каждую команду через `dispatch`, без сети и без настоящего домашнего каталога.
- Новый код ошибки стоит в `flowkit/kernel/errors.py`. Потом коды не меняются: обёртки и расширения их сравнивают. Сообщение говорит, что делать дальше.
- Документ, который обещает это поведение, — в том же коммите. После изменения команды ещё `uv run --project . python scripts/gen_command_reference.py`.

**Готово, когда** четыре папки проходят, а новый тест падает без вашего изменения. Проверьте и это: тест, который проходит в обоих случаях, ничего не доказывает.

## Если забыли переменную

Пусть `python prepare.py` запустили в оболочке без неё. Строка с `assert` останавливает скрипт раньше, чем он дойдёт до FlowKit:

<!-- run: fails -->
```sh
cd ~/trial
unset FLOWKIT_HOME
python prepare.py 2>&1 | grep Error
exit 1
```

<!-- output -->
```
AssertionError: Set FLOWKIT_HOME to a temporary folder first.
```

Без такой строки проба записала бы в `~/.config/flowkit` и `~/.local/share/flowkit`. Ничего вашего это не затрёт, но останутся разрешение на папку, которую вы удалите, и, возможно, ненужное расширение. Уберите их: `flowkit revoke` в пробном проекте и `flowkit uninstall <id>@<version>`. Не удаляйте эти две папки целиком: в них ваши настоящие разрешения и секреты.
