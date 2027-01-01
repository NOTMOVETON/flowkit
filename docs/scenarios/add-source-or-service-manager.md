# Как добавить источник расширений?

Источник расширений — небольшой класс, который вы кладёте в список ядра. Он получает текст вроде `team:reading-list` и отдаёт папку, а FlowKit проверяет, копирует и разрешает её как любую другую. Что разрешить, класс не решает.

Пример — команда робототехников. Их расширения лежат в папке на общем диске, и на каждой машине путь к ней свой. Вы работаете в копии FlowKit в `~/flowkit` и пробуете в проекте `~/trial` с экземпляром `robotics`. Общая папка здесь `~/shared/extensions`, в ней расширение `reading-list`. Так же, списком в ядре, добавляется и [диспетчер служб](add-service-manager.md).

```mermaid
flowchart TB
    text["Текст источника"]
    ask["Виды спрашивают по очереди:<br/>team, git, bundled, папка"]
    first{"Кто-то узнал<br/>текст?"}
    no["unsupported_source"]
    check["Первый узнавший даёт папку:<br/>проверка, копия, разрешение"]
    text --> ask --> first
    first -->|"нет"| no
    first -->|"да"| check
```

Берётся первый вид, который узнал текст. Дальше путь для всех один.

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
mkdir -p ~/shared/extensions && cp -r "$repo/examples/extensions/reading-list" ~/shared/extensions/
cd ~/flowkit
-->

## Свой вид источника

FlowKit знает три вида: адрес git, `bundled:` для того, что идёт с программой, и локальную папку. Путь к общей папке сработал бы сразу. Но тогда в `flowkit.yaml` попал бы путь, неверный на соседней машине. Свой вид источника это решает: проект записывает `team:reading-list`, а где лежит папка команды, знает каждая машина.

Это `flowkit/kernel/extensions/team.py`:

<!-- file: flowkit/kernel/extensions/team.py -->
```python
"""Extensions from the shared folder of a team: ``team:<name>``."""

from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
from typing import Iterator

from ..errors import KernelError
from ..fields import is_name
from .sources import Fetched

_PREFIX = "team:"


class TeamSource:
    """Folders below the one that ``TEAM_EXTENSIONS`` names."""

    name = "team"

    def accepts(self, source: str) -> bool:
        """Accept the texts that begin with ``team:``."""
        return source.startswith(_PREFIX)

    @contextmanager
    def fetch(self, source: str, base: Path, extension_id: str | None) -> Iterator[Fetched]:
        """Provide the folder in place."""
        shared, name = os.environ.get("TEAM_EXTENSIONS"), source.removeprefix(_PREFIX)
        if not shared:
            raise KernelError("source_failed", "Set TEAM_EXTENSIONS to the shared folder of the team.", source=source)
        if not is_name(name) or not (Path(shared) / name).is_dir():
            raise KernelError("source_failed", f"The team folder {shared} has no extension {name!r}.", source=source)
        yield Fetched((Path(shared) / name).resolve(), source)
```

| Член | Что делает |
|---|---|
| `name` | виден в сообщении о тексте, который не понял ни один источник |
| `accepts(source)` | смотрит только на текст. Его спрашивают о каждом тексте источника, поэтому открывать он ничего не должен |
| `fetch(source, base, extension_id)` | контекстный менеджер. Папка должна существовать до конца блока `with`. Источник, который скачивает, делает временную папку и удаляет её после `yield`, как `GitSource`. `base` — папка, от которой считается относительный путь. `extension_id` известен, когда проект восстанавливает расширения, и равен `None` при первой установке |

`Fetched` хранит папку и текст, который будет записан. Он может отличаться от набранного: вид для локальных папок превращает относительный путь в полный. Паролей в нём не должно быть: `flowkit.yaml` общий. Адрес, набранный с паролем, `<scheme>://<user>:<password>@…`, отклоняется ещё до вашего кода.

## Попробуйте, ничего больше не меняя

`setup=` кладёт класс в ядро на один вызов. Это `~/trial/team.py`:

<!-- file: ../trial/team.py -->
```python
import sys

from flowkit.kernel.api import dispatch, dump
from flowkit.kernel.extensions.team import TeamSource

command, source = sys.argv[1], sys.argv[2:]
answer = dispatch(command, {"source": source[0]} if source else {}, session="s-1", human=True,
                  setup=lambda kernel: kernel.sources.register(TeamSource()))
print(dump(answer.get("error", {"ok": answer["ok"]})))
```

`human=True` отвечает на вопрос, который задали бы человеку. Так можно только в пробном проекте со своим домашним каталогом FlowKit.

<!-- run -->
```sh
cd ~/trial
export TEAM_EXTENSIONS=~/shared/extensions
python team.py install team:reading-list
flowkit connect reading-list robotics/reading --name reading --description "What we read about grippers" > /dev/null
grep -A6 "reading-list:" flowkit.yaml
```

<!-- output -->
```
ok: true

  reading-list:
    version: 1.0.0
    source: team:reading-list
    digest: <digest>
```

В проекте записано `team:reading-list` и никакого пути. Второй домашний каталог FlowKit показывает, что будет на другой машине, где есть проект, но нет расширения:

<!-- run -->
```sh
cd ~/trial
export TEAM_EXTENSIONS=~/shared/extensions FLOWKIT_HOME=~/second-machine
python team.py allow > /dev/null
flowkit status | grep "code:" | sort -u
python team.py sync
flowkit status | grep "address:"
```

<!-- output -->
```
    code: extension_not_installed
ok: true

- address: robotics
- address: robotics.reading
```

`sync` снова отдал записанный текст источнику и установил полученное. В папке должны быть те id и версия, что названы в `flowkit.yaml`, и те файлы, контрольная сумма которых там стоит: если общую папку поменяли под той же версией, `sync` откажет с `source_mismatch`. Источник, который умеет назвать точное состояние, пусть включает его в свой текст, как git делает с `@<tag>`: тогда он и дальше отдаёт записанные файлы.

`register` ставит новый вид перед имеющимися. Это важно: вид для локальных папок принимает любой текст без `://`, в том числе `team:reading-list`, и стал бы искать папку с таким именем. Объект в конце списка никогда бы не спросили.

## Сделайте постоянным

Добавьте объект в `default_sources()` в `flowkit/kernel/extensions/sources.py`, перед `FolderSource()`. Команда `flowkit` не передаёт `setup=`, так что без этого шага вид есть только в вашем скрипте.

**Готово, когда** машина без расширения восстанавливает его через `flowkit sync`, а `flowkit status` показывает экземпляр рабочим.

## Когда источник недоступен

<!-- run -->
```sh
cd ~/trial
python team.py install team:reading-list
TEAM_EXTENSIONS=~/shared/extensions python team.py install team:welding
```

<!-- output -->
```
code: source_failed
message: Set TEAM_EXTENSIONS to the shared folder of the team.
details:
  source: team:reading-list

code: source_failed
message: The team folder /home/you/shared/extensions has no extension 'welding'.
details:
  source: team:welding
```

Ничего не установлено и не записано. Уже установленное расширение работает дальше: FlowKit пользуется своей копией, а не общей папкой. Источник нужен только для установки и `sync`. На всё, что здесь может пойти не так, поднимайте `KernelError` с кодом `source_failed` и пишите, что поможет.

## Тесты

В `tests/kernel/test_kernel_replacement.py` есть полный тест выдуманного вида `shelf:`, от установки до восстановления на другом компьютере. Что видит человек, описано в [установке и подключении расширения](connect-extension.md).
