# Как добавить команду?

Напишите одну функцию и назовите её в одной записи `Command` в модуле её области. Команда появится в оболочке и среди инструментов агента, а после запуска скрипта и в справочнике. Здесь в копию репозитория FlowKit в `~/flowkit` добавляется `outline`: она показывает заголовки заметки.

Сначала решите, где команде место. `outline` читает заметку, значит, ей место среди команд о заметках, в `flowkit/kernel/commands/storage.py`. Если что-то нужно только одному методу, лучше операция расширения: FlowKit менять не придётся.

```mermaid
flowchart LR
    cmd["Запись Command<br/>и функция"]
    shell["Командная строка:<br/>разбор и --help"]
    tools["Инструменты агента<br/>(MCP)"]
    ref["Справочник команд:<br/>после скрипта"]
    cmd --> shell
    cmd --> tools
    cmd --> ref
```

Всё, что видно снаружи, берётся из одной записи: парсер и справку никто отдельно не пишет.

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

## 1. Функция и запись

Команда — это функция `(kernel, session, args)`, которая возвращает отображение. `args` к этому моменту уже проверены по схеме из записи. Вот всё изменение, сохранённое в копии как `outline.patch`:

<!-- file: outline.patch -->
```diff
--- a/flowkit/kernel/commands/storage.py
+++ b/flowkit/kernel/commands/storage.py
@@ -19,1 +19,2 @@
+from ..io.content import read_content
 from ..io.files import project_lock
@@ -299,1 +300,14 @@
+def _outline(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
+    storage = open_storage(kernel)
+    target = storage.resolve(storage.project.instance(args["instance"]), parse_ref(args["ref"]))
+    path = join(target.instance.path, target.path)
+    found = read_content(kernel.root, path)
+    if found is None or found.data is None:
+        raise KernelError("missing_file", f"The file {path} cannot be read. `check` tells what happened to it.",
+                          path=path)
+    lines = found.data.decode("utf-8", errors="replace").splitlines()
+    return {"instance": target.instance.address, "note": target.entry.id, "path": path,
+            "headings": [line for line in lines if line.startswith("#")]}
+
+
 def _map(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
@@ -454,1 +468,4 @@
+    Command("outline", "Show the headings of a note, to choose what to read of a long one.",
+            arguments({"instance": _INSTANCE, "ref": _REF}, ["instance", "ref"]), _outline,
+            positional=("instance", "ref")),
     Command("map", "List the folders and notes of an instance.",
```

Почти у каждой команды есть три шага:

- `open_storage(kernel)` отклоняет проект, который не разрешил человек, и открывает заметки такими, какие они сейчас на диске;
- `resolve` превращает ссылку в заметку: знает имена, заметки других экземпляров и редакции и сам поднимает нужные ошибки;
- `read_content` читает файл внутри проекта и не выходит за него по ссылкам файловой системы.

Заголовки ищутся самым простым способом: строка начинается с `#`. Такая строка внутри блока кода тоже попадёт. У поиска есть функция точнее, но область `search` разрешает другим импортировать только свой `api.py`, и тест архитектуры такой импорт отклонит: [кто кем может пользоваться](../architecture/layers.md).

Функция только читает, поэтому блокировку не берёт. Команда, меняющая карты, работает внутри `with changing(kernel, result) as storage:` из того же файла: там берётся блокировка проекта, а потом оповещаются наблюдатели.

Запись повторяет соседнюю `read`. `arguments(...)` закрывает схему, так что необъявленный аргумент отклоняется до запуска функции. `positional` позволяет передать в оболочке оба аргумента без флагов. Описание кончается точкой и говорит агенту, когда вызывать команду: больше в списке инструментов ничего нет.

<!-- run -->
```sh
git apply outline.patch
```

## 2. Попробуйте

Нужны проект вне репозитория и отдельный домашний каталог FlowKit: [как проверять изменения](test-a-change.md). В `~/trial` уже есть проект с экземпляром `robotics` и заметкой `grip`:

<!-- run -->
```sh
cd ~/trial
flowkit outline robotics grip
flowkit outline --help | head -5
```

<!-- output -->
```
instance: robotics
note: grip
path: robotics/claims/grip.md
headings:
- '# Захват'
- '## Почему проскальзывает'
- '## Что проверить'
- '### Сила'
usage: flowkit outline [options] INSTANCE REF

Show the headings of a note, to choose what to read of a long one.

positional arguments:
```

`flowkit` здесь — код из копии: `uv run --project ~/flowkit python -m flowkit.adapters.cli outline robotics grip`.

## 3. Тесты

Тест вызывает команду через `dispatch` во временном проекте. Проект дают фикстуры из `tests/kernel/conftest.py` и из папки области: в `one` подключён экземпляр `a`, `note` записывает и регистрирует файл, `ok` и `fails` вызывают команду и проверяют исход. Сохраните как `tests/kernel/storage/test_kernel_outline.py`:

<!-- file: ../flowkit/tests/kernel/storage/test_kernel_outline.py -->
```python
"""The headings of a note."""


def test_the_headings_come_in_order(one, note):
    note(one, "a", "x.md", "# Title\n\nText\n\n## Part\n")
    found = one.ok("outline", instance="a", ref="x")
    assert found["headings"] == ["# Title", "## Part"] and found["path"] == "a/x.md"


def test_a_note_without_a_file_says_what_to_do(one, note):
    note(one, "a", "x.md")
    (one.root / "a/x.md").unlink()
    assert "check" in one.fails("outline", "missing_file", instance="a", ref="x")["message"]


def test_an_unknown_note_is_refused(one):
    one.fails("outline", "unknown_note", instance="a", ref="nothing")
```

<!-- run -->
```sh
cd ~/flowkit
python -m pytest -q tests/kernel/storage/test_kernel_outline.py | grep -o "[0-9]* passed"
```

<!-- output -->
```
3 passed
```

В копии обычный вызов — `uv run --project . --locked pytest tests/kernel/storage/test_kernel_outline.py`. Тесты в `tests/kernel/commands/test_kernel_dispatch.py` проверят новую запись и без изменений: описание кончается точкой, каждый позиционный аргумент объявлен, схему можно записать в JSON.

## 4. Скажите, что команда только читает

Клиент реже переспрашивает человека об инструменте, который ничего не меняет, если знает это. Из записи этого не видно, поэтому это указывают в `flowkit/adapters/mcp/tools.py`: добавьте `"outline"` в множество `READ_ONLY`. Команда, которая только добавляет, идёт в `ADDITIVE`. Та, что может что-то отнять, не идёт никуда: тогда у инструмента нет подсказки, и это осторожный вариант.

<!-- run -->
```sh
sed -i 's/^READ_ONLY = frozenset({$/&\n    "outline",/' flowkit/adapters/mcp/tools.py
echo '{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}' | flowkit mcp > tools.json
python -c '
import json
tools = json.load(open("tools.json"))["result"]["tools"]
print(*(json.dumps([tool["name"], tool["annotations"]]) for tool in tools if "outline" in tool["name"]))'
```

<!-- output -->
```
["flowkit_outline", {"readOnlyHint": true, "destructiveHint": false, "openWorldHint": false}]
```

## 5. Справочник и документы

<!-- run -->
```sh
python scripts/gen_command_reference.py
grep -A2 '^## `outline`' docs/reference/commands/notes.md
```

<!-- output -->
```
## `outline`

Show the headings of a note, to choose what to read of a long one.
```

Скрипт заменяет всё ниже отметки на каждой странице, а начало оставляет вам. Пока страницы старее таблицы команд, `tests/docs` не проходят. Потом опишите поведение в заметке на эту тему, здесь это [что возвращают read, map, types и links](../contracts/looking-up-notes.md), в том же коммите.

**Готово, когда** команда отвечает в оболочке, стоит в списке инструментов и в справочнике, а все тесты проходят, включая тесты обёрток и документов.

Свой код ошибки, команды для человека, долгие команды и новые группы — в заметке [«Какие особые случаи бывают у новой команды?»](command-special-cases.md). Что значит каждое поле записи и что происходит между вызывающим и функцией, сказано в [пути команды](../architecture/command-path.md).
