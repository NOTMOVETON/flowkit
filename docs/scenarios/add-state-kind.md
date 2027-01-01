# Как добавить новый вид состояния?

Унаследуйте класс от `Kind` из `flowkit/kernel/state/api.py`, напишите два обязательных метода, `validate` и `commit`, и положите объект в таблицу `KINDS`. После этого расширения могут писать `kind: <name>`, а `set`, `state`, вводные тексты, операции и слияния git работают с ним: остальное ядро обращается только к членам `Kind`.

Нужно это редко. Видов три: работы, записи и один документ, а форму записей и документа проверяет контракт. Новый вид стоит заводить, только когда правило говорит об изменении, а не о форме («это число никогда не уменьшается»), или когда две версии надо сливать особым образом. Сначала прочтите [какие есть виды состояния](../contracts/state-parts.md).

Пример — износ. У каждой детали манипулятора есть число циклов, которое только растёт, и предел. Во вводном тексте экземпляра должны стоять детали, дошедшие до предела. Контракт может сказать, что `cycles` — целое число, но не может сказать, что после 1200 не должно идти 900. Вы работаете в копии FlowKit в `~/flowkit` и пробуете в проекте `~/trial`.

```mermaid
flowchart LR
    set["set: одна запись,<br/>было и стало"]
    op["Операция: часть<br/>целиком"]
    commit["commit<br/>видит старое значение"]
    validate["validate<br/>видит только новое"]
    file["Файл части"]
    set --> commit --> file
    op --> validate --> file
```

Это главное различие: правило «не уменьшается» из `commit` на путь операции не распространяется.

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

## 1. Напишите вид

Это `flowkit/kernel/state/meters.py`:

<!-- file: flowkit/kernel/state/meters.py -->
```python
"""Parts of the kind ``meters``: named numbers of cycles that never get smaller."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Sequence

from ..errors import KernelError
from .merge import MergeForm, larger
from .parts import Kind, Listed, Part, Update

if TYPE_CHECKING:
    from .api import StateService


class MetersKind(Kind):
    """Records with ``cycles``, a ``limit`` and a ``title``. Entries list those that reached their limit."""

    record = "meter"
    removable = True
    listed = True
    merging = MergeForm(rules={"cycles": larger})

    def validate(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        """Check all meters, as an operation returns them."""
        for name, meter in content.items():
            self._check(name, meter)
        return content

    def commit(self, state: StateService, part: Part, update: Update) -> dict[str, Any]:
        """Write one meter, or remove it when the update has no fields."""
        others = {name: meter for name, meter in state.read(part).items() if name != update.record}
        if not update.after:
            state.write(part, others)
            return {"status": "removed"}
        self._check(str(update.record), update.after)
        before = (update.before or {}).get("cycles", 0)
        if update.after["cycles"] < before:
            raise KernelError("invalid_value", f"cycles of {update.record} cannot fall from {before} to "
                              f"{update.after['cycles']}. For a new part remove the meter and create it again.",
                              field="cycles")
        state.write(part, {**others, str(update.record): update.after})
        return {"left": max(0, update.after["limit"] - update.after["cycles"])}

    def overview(self, content: dict[str, Any]) -> Sequence[Listed]:
        """List what needs attention; the entry of the project shows it too."""
        return [Listed(name, meter, active=True) for name, meter in sorted(content.items())
                if meter["cycles"] >= meter["limit"]]

    @staticmethod
    def _check(name: str, meter: Any) -> None:
        if not isinstance(meter, dict) or not {"cycles", "limit"} <= meter.keys() <= {"cycles", "limit", "title"}:
            raise KernelError("invalid_fields", f"The meter {name} needs cycles and limit and may have a title.",
                              field=name)
        if any(type(meter[key]) is not int or meter[key] < 0 for key in ("cycles", "limit")):
            raise KernelError("invalid_value", f"cycles and limit of {name} are whole numbers.", field=name)
```

`commit` получает одно изменение, уже подготовленное командой: `update.before` — поля, какими были (для новой записи `None`), `update.after` — какими должны стать. Блокировка проекта взята. Метод проверяет, записывает всю часть через `state.write` и возвращает то, что ответ должен сказать сверх обычных полей.

`validate` получает всё содержимое. Его вызывают, когда часть возвращает операция, и прежнего он не видит. **Поэтому операция может уменьшить число, а `set` не может.** Если это важно, напишите об этом в инструкциях расширения или не давайте операциям писать эту часть.

## 2. Впишите в таблицу

<!-- run -->
```sh
sed -i 's/^from .parts import Kind$/from .meters import MetersKind\n&/; s/"document": DocumentKind()/&, "meters": MetersKind()/' flowkit/kernel/state/kinds.py
grep Meters flowkit/kernel/state/kinds.py
```

<!-- output -->
```
from .meters import MetersKind
    {"works": WorksKind(), "records": RecordsKind(), "document": DocumentKind(), "meters": MetersKind()})
```

## 3. Используйте из расширения

Расширение объявляет часть этого вида, как любую другую. Это `~/trial/wear/extension.yaml`:

<!-- file: ../trial/wear/extension.yaml -->
```yaml
format: 2
id: wear
version: 1.0.0
description: Count the cycles of parts and say when one is due
skills:
  replace: {description: Replace a worn part, instructions: {text: "Ask the owner, then remove the meter and create it again."}}
state:
  meters: {kind: meters}
```

<!-- run -->
```sh
cd ~/trial
flowkit connect ./wear robotics/arm --name arm --description "The arm at the test bench" > /dev/null
flowkit set robotics.arm meters.pads title="Gripper pads" cycles=1200 limit=1000
flowkit set robotics.arm meters.belt title="Belt of joint 2" cycles=300 limit=5000
cat robotics/arm/state/meters.yaml
flowkit open robotics.arm | grep -A4 "## Meters"
```

<!-- output -->
```
instance: robotics.arm
target: meters.pads
status: created
fields:
  title: Gripper pads
  cycles: 1200
  limit: 1000
left: 0
instance: robotics.arm
target: meters.belt
status: created
fields:
  title: Belt of joint 2
  cycles: 300
  limit: 5000
left: 4700
pads:
  title: Gripper pads
  cycles: 1200
  limit: 1000
belt:
  title: Belt of joint 2
  cycles: 300
  limit: 5000
## Meters

In the order of the queue; `state robotics.arm meters.<name>` shows one completely.

- `pads` — Gripper pads
```

Файл, команды, память о том, что сессия уже видела, и раздел во вводном тексте достались вместе с классом. `belt` в списке нет, потому что `overview` его не вернул.

**Готово, когда** правило держится:

<!-- run: fails -->
```sh
cd ~/trial
flowkit set robotics.arm meters.pads cycles=900
```

<!-- output -->
```
error:
  code: invalid_value
  message: cycles of pads cannot fall from 1200 to 900. For a new part remove the meter and create it again.
  details:
    field: cycles
```

## 4. Тесты и документация

Напишите в `tests/kernel/state/` тесты: разрешённое изменение, отклонённое, слияние, вводный текст. В `tests/kernel/test_kernel_replacement.py` есть три маленьких вида, на которых видно большинство членов. Опишите вид в [контракте частей состояния](../contracts/state-parts.md).

Слияние двух версий, остальные свойства вида и что будет на машине, где такого вида нет, — в заметке [«Что ещё решает вид состояния?»](state-kind-options.md).
