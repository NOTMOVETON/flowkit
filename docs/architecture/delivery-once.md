# Как FlowKit не повторяет сессии одно и то же?

Ядро помнит, какие разделы вводных текстов сессия получила: имя раздела и контрольную сумму его текста. Если раздел не изменился, `open` его пропускает. Полученным раздел становится не тогда, когда ответ составлен, а когда обёртка подтвердила, что ответ дошёл. Если подтверждения нет, текст придёт ещё раз: лишний повтор безвреден, а пропавший текст — нет.

Точные обещания — в контракте [о доставке](../contracts/delivery.md). Здесь — как это устроено.

## Жизнь одного раздела в одной сессии

```mermaid
stateDiagram-v2
    state "Не получен" as unknown
    state "В ответе, ждёт подтверждения" as pending
    state "Получен" as received
    [*] --> unknown
    unknown --> pending: open дал раздел
    pending --> received: обёртка подтвердила ответ
    pending --> pending: подтверждения нет, open даёт его снова
    received --> unknown: текст изменился
    received --> unknown: reset, история разговора потеряна
```

Из состояния «Получен» раздел выходит двумя путями. Изменился текст — значит, сессия знает старый. Или разговор потерял свою историю, и обёртка вызвала `reset`. Времени на этой схеме нет: полученное не устаревает само.

## Что именно запоминается

Раздел узнают по имени из трёх частей: адрес экземпляра, часть ядра, место в ней. Например, `robotics:context:skills` — список навыков экземпляра `robotics`. У разделов проекта адрес пуст, и имя начинается сразу с части ядра: `context:core:0`.

Вместо текста хранится его контрольная сумма SHA-256. Ядру достаточно знать, тот ли это текст; прочитать его обратно не нужно никому. Отсюда следует:

- разделы независимы: новая работа повторит список работ, но не правила рядом с ним;
- вводный текст расширения разбит на части, и если среди них показано состояние, его изменение не повторяет инструкции вокруг;
- после смены адреса экземпляра все его разделы для сессии новые.

Запоминаются только разделы, которые идут перед тем, о чём спросили. То, что агент назвал сам, он получает каждый раз, знает он это или нет. Навык тоже приходит целиком при каждом открытии: работать по нему надо с полным текстом перед глазами.

## Два шага на примере

В проекте один экземпляр `robotics`. Сценарий обращается к ядру так же, как обёртка, и подтверждает только второй ответ. `python` здесь — интерпретатор той среды, где установлен FlowKit.

<!-- setup
flowkit init
mkdir -p robotics/claims && echo "# Захват" > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
bin="$(dirname "$(command -v flowkit)")"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$bin/flowkit")' exec '$(sed -n '1s/^#!//p' "$bin/flowkit")' \"\$@\""; } > "$bin/python"
chmod +x "$bin/python"
-->
<!-- file: opening.py -->
```python
from flowkit.kernel.api import dispatch

def opened(title, address, **options):
    answer = dispatch("open", {"address": address, **options}, session="s-1")
    print(title)
    for state in ("delivered", "omitted"):
        for name in answer[state]:
            print(f"  {state} {name}")
    return answer

entry = opened("1. instance", "robotics")
skill = opened("2. a skill, nothing confirmed", "robotics.frame")
dispatch("ack", {"token": skill["token"]}, session="s-1")
opened("3. the skill again", "robotics.frame")
opened("4. the instance again", "robotics")
# Место для вводных текстов и ещё одной строки. Постоянное число зависело бы от длины пути к папке.
opened("5. the skill in little space", "robotics.frame", full=True, budget=len(entry["text"]) + 200)
```

<!-- run -->
```sh
python opening.py
```

<!-- output -->
```
1. instance
  delivered context:core:0
  delivered context:core:1
  delivered context:description
  delivered robotics:context:description
  delivered robotics:context:skills
2. a skill, nothing confirmed
  delivered context:core:0
  delivered context:core:1
  delivered context:description
  delivered robotics:context:description
  delivered robotics:context:skills
  delivered robotics.frame
3. the skill again
  delivered robotics.frame
4. the instance again
  delivered robotics:context:description
  delivered robotics:context:skills
5. the skill in little space
  delivered context:core:0
  delivered context:core:1
  delivered context:description
  delivered robotics:context:description
  delivered robotics:context:skills
  omitted robotics.frame
```

- Ответ 2 повторяет вводные тексты, хотя они были в ответе 1: его никто не подтвердил.
- Ответ 3 — один навык. Остальное подтверждено.
- В ответе 4 нет части о проекте, она лишь предшествует экземпляру. Разделы самого экземпляра есть: о них спросили.
- В ответе 5 `full` повторил всё известное, и навык не поместился. Он не открыт и полученным не считается.

Агенту ничего подтверждать не нужно. Командная строка, MCP-сервер и хуки делают это сами сразу после того, как записали ответ, и метку (`token`) не показывают.

## Сомнение решается в пользу повтора

| Случай | Что будет |
|---|---|
| Подтверждение потерялось | Разделы придут ещё раз |
| Подтверждение опоздало, раздел уже подтверждён в новом тексте | Новый остаётся, старый его не заменит |
| Накопилось больше 256 неподтверждённых ответов одной сессии | Самые старые забываются, их тексты придут снова |
| Метка чужая, уже использованная или забытая | `acknowledged: false`, ничего не меняется |
| Исчезла папка `.flowkit/` | Сессия получит всё заново |

Есть и предел. Ядро знает, что текст записан, но не знает, прочитан ли он. Если среда агента обрежет длинный ответ, он всё равно считается полученным, и помогает только `--full`.

## Один текст в двух местах

Исполнитель поручения не получает вводных текстов, но часть их содержания попадает к нему по-другому: например, общие правила экземпляра стоят среди инструкций навыка. Ядро узнаёт такой текст и запоминает его как раздел вводного текста. Поэтому субагент, который после поручения откроет экземпляр как часть пути к другому навыку, правил второй раз не получит. Работает и обратное: что он уже прочитал при входе, в поручении пропускается.

## Что сообщается один раз, но иначе

Раздел можно собрать и отдать снова в любой момент. Но есть вещи, которые случаются однажды, и у них своя память:

| Что | Когда считается сказанным |
|---|---|
| [Событие](events.md) | После подтверждения, как и раздел |
| Результат операции, которую запустило правило на изменение | После подтверждения по той же метке, что и разделы ответа `open`. До этого база проекта хранит результат [до 180 дней](../contracts/delivery-confirmation.md) |
| [Уведомление](links-and-editions.md) о новом тексте заметки | Когда кто-нибудь ответит `notices <instance> --ack`, сразу для всех сессий |
| Значения состояния, которые сессия видела | Как только вошли в готовый ответ; по ним [команда `set`](../contracts/field-changed.md) решает, не затрёт ли сессия чужое |

Код: `flowkit/kernel/sessions/`, `flowkit/kernel/context/`
