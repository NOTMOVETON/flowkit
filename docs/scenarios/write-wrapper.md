# Как подключить другую среду агента?

Если среда умеет запускать MCP-сервер, начните с `flowkit mcp` и строки в `AGENTS.md`: кода для этого не нужно. Чтобы вводный текст приходил сам, правки регистрировались, а агент не думал о ключе сессии, напишите один класс, наследник `Host`, и внесите его в одну таблицу. Здесь это сделано для выдуманной среды Pal в копии репозитория FlowKit `~/flowkit`. В конце беседа в Pal открывает проект, сохраняет заметку и вызывает инструмент, и всё это под одним ключом.

## Сначала без кода

`flowkit mcp` обслуживает любую программу, которая говорит по MCP через стандартный ввод и вывод. Агент получает все инструменты. Свой ключ он передаёт в `_session`, а проект называет в `project_root`, если сервер запущен не в нём. В оболочке и без того работает каждая команда: [работа без плагина](work-without-plugin.md).

Не хватает того, что может дать только сама среда: момента до первого слова, знака, что файл сохранён, и имени каждого агента. Найдите в её документации ответы на пять вопросов. Им соответствуют члены класса `Host`:

| Вопрос | Член класса | Если ответа нет |
|---|---|---|
| Запускает ли среда программу при своих событиях и что ей передаёт? | `hook(event, payload, services)` | на каждое событие пустой ответ |
| Несёт ли вызов инструмента номер беседы? | `call_key(meta)` | нет; тогда ключ берётся из `_session` или из процесса |
| Может ли хук менять аргументы вызова? | `fills_session_key = True`, а меняет их `hook` | `False`: вводный текст называет агенту его ключ |
| Названы ли беседа или проект в переменных запущенного процесса? | `process_key(environ)`, `process_folder(environ)` | ключа нет; рабочая папка сервера |
| Сколько может длиться вызов и читает ли среда дополнительные данные инструментов? | `call_seconds`, `tool_meta` | предела нет, дополнений нет |

Последний член, `name`, — имя среды. Оно стоит в командной строке и в начале каждого ключа.

У Pal два события. `hello` приходит, когда начинается беседа, `saved` — когда его редактор записал файл. Оба передают JSON с номером беседы и папкой. То, что надо сказать агенту, Pal ждёт в виде `{"tell": "…"}`. Каждый вызов инструмента несёт номер беседы в `_meta.talk`, а ответа Pal ждёт 60 секунд.

```mermaid
sequenceDiagram
    participant p as Pal
    participant h as Хук
    participant s as MCP-сервер
    participant k as FlowKit
    p->>h: hello, беседа 7, папка
    h->>k: запомнить проект для pal:7, дать вводный текст
    h-->>p: tell
    p->>h: saved, беседа 7, файл
    h->>k: зарегистрировать под ключом pal:7
    p->>s: вызов инструмента, talk 7
    s->>k: выполнить в проекте, записанном для pal:7
    s-->>p: ответ
```

Хук и сервер встречаются только на ключе `pal:7`. Если они построят его по-разному, сервер не найдёт проект.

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

## 1. Напишите модуль

Это `flowkit/adapters/pal/host.py`:

<!-- file: flowkit/adapters/pal/host.py -->
```python
"""Translate between Pal and the shared wrapper code."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from ..common.agent import Services
from ..common.budget import Budget, fit_lines
from ..common.edits import Edit
from ..common.entry import Message, Seat, session_entry
from ..common.host import Host, Reply
from ..common.payload import InvalidPayload, folder_field, text_field
from ..common.registration import register_edits
from ..common.sessions import agent_key

_BUDGET = Budget(8_000)


class PalHost(Host):
    """Pal announces a conversation as ``hello`` and a written file as ``saved``."""

    name = "pal"
    call_seconds = 60

    def hook(self, event: str, payload: Mapping[str, Any], services: Services) -> Reply:
        """Answer an event."""
        handler = {"hello": _hello, "saved": _saved}.get(event)
        return handler(payload, services) if handler else Reply()

    def call_key(self, meta: Mapping[str, Any]) -> str | None:
        """The conversation that made the call."""
        return agent_key(self.name, meta.get("talk"))

    def process_folder(self, environ: Mapping[str, str]) -> Path | None:
        """Nothing: one server works for all conversations."""
        return None


def _key(payload: Mapping[str, Any]) -> str:
    key = agent_key(PalHost.name, payload.get("talk"))
    if key is None:
        raise InvalidPayload("The event names no usable conversation.")
    return key


def _tell(message: Message) -> Reply:
    return Reply({"tell": message.text}, confirm=message.confirm) if message.text else Reply()


def _hello(payload: Mapping[str, Any], services: Services) -> Reply:
    seat = Seat(_key(payload), folder_field(payload, "folder"), f"{PalHost.name}:<number>")
    return _tell(session_entry(services, seat, "startup", _BUDGET))


def _saved(payload: Mapping[str, Any], services: Services) -> Reply:
    folder = folder_field(payload, "folder")
    text = register_edits(services, _key(payload), folder, [Edit(folder / text_field(payload, "file"))])
    return _tell(Message(fit_lines(text, _BUDGET, "The message was cut here.")))
```

Модуль не открывает проект, не сравнивает файлы и не сочиняет фраз о заметках: для всех сред это делают `session_entry` и `register_edits`. Он выбирает поля из сообщения и придаёт тексту вид, которого ждёт Pal.

Два правила важнее остальных:

- **Один агент — один ключ.** `hook` и `call_key` должны строить для одного агента одинаковый ключ, оба через `agent_key`. Иначе вызов инструмента не найдёт проект, который запомнил хук, а собственные правки агента будут выглядеть чужими.
- **Подтверждать после отправки.** Передайте `message.confirm` дальше в `Reply`. Его вызовут, когда текст покинет процесс. Если его потерять, агент будет получать один и тот же вводный текст снова и снова. Если вызвать его самому раньше, пропавший текст будет считаться рассказанным.

## 2. Внесите среду в таблицу

В `HOSTS` из `flowkit/adapters/hosts.py` лежит по одному объекту каждого класса. Правка добавляет импорт и объект:

<!-- run -->
```sh
echo '"""The wrapper of Pal."""

from .host import PalHost

__all__ = ["PalHost"]' > flowkit/adapters/pal/__init__.py
sed -i 's/^from .common.host import Host$/&\nfrom .pal import PalHost/; s/(ClaudeHost(), CodexHost())/(ClaudeHost(), CodexHost(), PalHost())/' flowkit/adapters/hosts.py
grep Pal flowkit/adapters/hosts.py
```

<!-- output -->
```
from .pal import PalHost
HOSTS: Mapping[str, Host] = MappingProxyType({host.name: host for host in (ClaudeHost(), CodexHost(), PalHost())})
```

С этого момента есть `flowkit hook pal <event>` и `flowkit mcp pal`: командная строка берёт имена из таблицы.

## 3. Сыграйте роль среды

Сама среда для пробы не нужна: хук — это программа, которая читает JSON. В `~/trial` лежит проект с экземпляром `robotics`. Сначала начинается беседа номер 7:

<!-- run -->
```sh
cd ~/trial
echo "{\"talk\": \"7\", \"folder\": \"$PWD\"}" | flowkit hook pal hello > hello.json
python -c 'import json; print(json.load(open("hello.json"))["tell"])' | tail -4
```

<!-- output -->
```
- `robotics` — core@1.0.0 — Wiki about robots

Use FlowKit tools named `flowkit_<command>` when available. Use `flowkit run` in a shell only at the owner's explicit request. The FlowKit session key of this agent is `pal:7`; every call takes it as `_session`, the command line as `--session`. Every subagent has its own key, `pal:<number>`; `flowkit_assignments_create` with `delegate` hands it work.
```

Перед этими строками стоит вводный текст проекта. Последний абзац называет ключ, потому что вписать его сам Pal не может. Если среда передаёт ключ с каждым вызовом, агенту не нужно о нём думать.

Теперь редактор Pal сохраняет новую заметку, которая ссылается на первую:

<!-- run -->
```sh
echo "# Which sensor sees the slip, see [the gripper](grip.md)" > robotics/claims/sensor.md
echo "{\"talk\": \"7\", \"folder\": \"$PWD\", \"file\": \"robotics/claims/sensor.md\"}" | flowkit hook pal saved
```

<!-- output -->
```
{"tell": "FlowKit registered the edit in `robotics`. The kernel reports:\n- `sensor` (claims/sensor.md, edition 1)\n  - the text links to `grip` (line 1) without a relation in the map; `link` adds one"}
```

И агент вызывает инструмент. Сервер намеренно запущен в другой папке:

<!-- run -->
```sh
cd /
echo '{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "flowkit_check", "arguments": {}, "_meta": {"talk": "7"}}}' |
  flowkit mcp pal | python -c 'import json, sys; print(json.load(sys.stdin)["result"]["content"][0]["text"])'
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 2
```

**Всё готово, если это сработало.** Сервер нашёл проект, хотя его никто не назвал: по ключу `pal:7` он прочёл запись, которую оставил хук `hello`. Обе заметки `unchanged`, значит, хук зарегистрировал сохранённую.

## Что дальше

Пока роль Pal играли вы сами. Чтобы хуки запускала среда, нужен плагин, а другие её события дают агенту больше: [как довести обёртку до плагина](finish-wrapper.md). Чего обёртке делать нельзя, объяснено в [устройстве обёрток](../architecture/wrappers.md#чего-ядро-не-отдаёт).
