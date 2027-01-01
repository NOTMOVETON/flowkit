# Какие особые случаи бывают у новой команды?

Обычной команде хватает функции и записи `Command`. Отдельно оформляют новый код ошибки, команду для человека, командной строки или другой программы, команду вне проекта, долгую, со списком в ответе и новую группу.

Пример берёт команду `outline` из [сценария о новой команде](add-command.md), уже добавленную в копию `~/flowkit`.

<!-- setup
shim="$(command -v flowkit)"
repo="$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$shim")"
python="$(sed -n '1s/^#!//p' "$shim")"
mkdir -p ~/flowkit/tests
cp -r "$repo/flowkit" "$repo/pyproject.toml" ~/flowkit/
cp -r "$repo/tests/kernel" "$repo/tests/adapters" ~/flowkit/tests/
find ~/flowkit -name __pycache__ -prune -exec rm -r {} +
{ echo '#!/bin/sh'; echo "PYTHONPATH='$HOME/flowkit' exec '$python' -B \"\$@\""; } > "$(dirname "$shim")/python"
chmod +x "$(dirname "$shim")/python"
cd ~/flowkit
python3 - "$repo/docs/scenarios/add-command.md" <<'P'
import pathlib, re, sys
text = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
pathlib.Path("outline.patch").write_text(re.search(r"^```diff\n(.*?)^```$", text, re.M | re.S)[1], encoding="utf-8")
P
git apply outline.patch
-->

## Новый код ошибки

Допустим, заметка без заголовков должна давать свою ошибку, и вы поднимаете `no_headings`:

<!-- run: fails -->
```sh
sed -i 's/^    lines = found.data.decode.*/&\n    if not any(line.startswith("#") for line in lines):\n        raise KernelError("no_headings", "The note has no headings. Read it as a whole.")/' flowkit/kernel/commands/storage.py
python -m pytest -q tests/kernel/commands/test_kernel_dispatch.py > result.txt || { grep "Extra items" -A1 result.txt; exit 1; }
```

<!-- output -->
```
E         Extra items in the left set:
E         'no_headings'
```

Сама команда работает. Тест падает, потому что коды ошибок — обещание: на них опираются агенты и программы. Поэтому каждый код стоит в `CODES` в `flowkit/kernel/errors.py` с одной строкой о смысле. Добавьте строку, и тест пройдёт. Обратное тоже находится: код в списке, который никто не поднимает.

Сначала спросите себя, нужен ли новый код. На каждый читатель должен реагировать по-своему. `outline` может просто вернуть пустой список, и тогда никому не придётся ничего учить.

## Другие виды команд

- **Для человека.** Дайте записи `audience="human"`, если команда выдаёт разрешение или меняет настройки всех проектов. Тогда `dispatch` отказывает всем, кто не за терминалом, а в списке инструментов команды нет. Вызовите `ask(kernel, …)` из `commands/consent.py` до любой записи, чтобы человек видел, на что соглашается. Добавьте имя в множество `HUMAN` в `test_kernel_dispatch.py`: тест их сравнивает.
- **Для командной строки.** `audience="cli"` даёт команду человеку и агенту из оболочки, в том числе без терминала. Например, `run` работает с потоками и сигналами процесса, а MCP публикует только команды с аудиторией `agent`.
- **Для программы вроде git.** `audience="tool"` прячет команду от агентов и позволяет запускать её без человека.
- **Вне проекта.** `project="optional"` позволяет запускать где угодно. Перед `kernel.root` спросите `kernel.has_project`.
- **Долгая.** Вызывайте `kernel.stop_if_cancelled()` в цикле и перед тем, как отметить что-то как сообщённое. `kernel.progress(done, total, seconds)` показывает человеку, сколько сделано.
- **Со списком.** Берите `paging()` и `cut()` из `commands/limits.py`, чтобы тысяча заметок не забила память агента.
- **Новая группа.** Заведите модуль в `flowkit/kernel/commands/` со своим `COMMANDS`, импортируйте его в `flowkit/kernel/api.py` и назовите в `AREAS`. Заголовок и имя страницы справочника впишите в `GROUPS` в `scripts/gen_command_reference.py`, иначе возьмётся имя модуля.
