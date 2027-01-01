# Как добавить диспетчер служб?

Диспетчер служб — небольшой класс в списке ядра. Он запускает программу расширения вместе с сессией пользователя и останавливает её. Проверки и разрешения остаются за FlowKit, и класс не может их обойти. Из коробки есть только `systemd`.

Пример — команда робототехников, у которой на лабораторных компьютерах вместо `systemd` стоит `runit`. Его программа `runsvdir` следит за папкой и держит запущенным то, что стартует файл `run` в каждой подпапке. Вы работаете в копии FlowKit в `~/flowkit` и пробуете в проекте `~/trial`, где в `robotics.reading` подключён `reading-list`.

```mermaid
flowchart TB
    cmd["service-enable"]
    pick{"Есть доступный<br/>диспетчер?"}
    no["service_unavailable"]
    ask["Проверки и<br/>постоянное<br/>разрешение"]
    en["enable у первого<br/>доступного"]
    bad["service_failed:<br/>разрешение отозвано"]
    ok["Программа запущена"]
    cmd --> pick
    pick -->|"нет"| no
    pick -->|"да"| ask
    ask --> en
    en -->|"ошибка"| bad
    en --> ok
```

Класс участвует только в двух шагах: отвечает, доступен ли он, и запускает службу.

<!-- setup
shim="$(command -v flowkit)"
repo="$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$shim")"
python="$(sed -n '1s/^#!//p' "$shim")"
mkdir -p ~/flowkit
cp -r "$repo/flowkit" "$repo/pyproject.toml" ~/flowkit/
find ~/flowkit -name __pycache__ -prune -exec rm -r {} +
sed -i "3s|'.*'|'$HOME/flowkit'|" "$shim"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$HOME/flowkit' exec '$python' -B \"\$@\""; } > "$(dirname "$shim")/python"
chmod +x "$(dirname "$shim")/python"
mkdir -p ~/trial && cd ~/trial
flowkit init
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit install "$repo/examples/extensions/reading-list"
flowkit connect reading-list robotics/reading --name reading --description "What we read about grippers"
cd ~/flowkit
-->

## Класс

Это `flowkit/kernel/programs/runit.py`:

<!-- file: ../flowkit/flowkit/kernel/programs/runit.py -->
```python
"""The service manager runit with a service folder of one user."""

from __future__ import annotations

from pathlib import Path
import shlex
import shutil
from typing import Any

from .services import Service


class RunitUser:
    """One folder with a file ``run`` for each service. ``runsvdir`` watches them."""

    name = "runit"

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def available(self) -> bool:
        """Tell whether this user has a service folder."""
        return self._folder.is_dir()

    def enable(self, service: Service) -> dict[str, Any]:
        """Write the folder of a service; runsvdir finds it and starts the program."""
        self.disable(service.id)
        draft = self._folder / f".{service.id}"
        shutil.rmtree(draft, ignore_errors=True)
        draft.mkdir()
        run = draft / "run"
        variables = [f"{name}={value}" for name, value in service.environment.items()]
        run.write_text(f"#!/bin/sh\nexec {shlex.join(['env', *variables, *service.command])}\n", encoding="utf-8")
        run.chmod(0o700)
        draft.rename(self._folder / service.id)
        return {"folder": str(self._folder / service.id)}

    def disable(self, service: str) -> bool:
        """Remove the folder; runsvdir then stops the program."""
        if not self.enabled(service):
            return False
        shutil.rmtree(self._folder / service)
        return True

    def enabled(self, service: str) -> bool:
        """Tell whether the service has a folder."""
        return (self._folder / service).is_dir()
```

| Член | Что должен делать |
|---|---|
| `name` | человек видит его в ответе `service-enable` |
| `available()` | говорить, есть ли на машине диспетчер и отвечает ли он. Спрашивают при каждом `service-enable`, агенты — никогда |
| `enable(service)` | запустить программу сейчас и при каждом входе пользователя. Могут вызвать для уже существующей службы: тогда новая заменяет старую. Возвращаемое добавляется к ответу, поэтому скажите, где журнал |
| `disable(id)` | остановить и забыть. Для неизвестной службы вернуть `False` без ошибки |
| `enabled(id)` | отвечать быстро: `flowkit programs` спрашивает о каждой программе, а агенты вызывают его часто |

У `Service` есть `id` из имени программы и контрольной суммы, `description` в одну строку, `command` списком с полным путём первым словом и `environment`. В нём только `PATH` и `FLOWKIT_HOME` и никогда секретов: секреты программа получает от FlowKit при запуске. Заключайте в кавычки каждое слово команды: в путях бывают пробелы.

## Проба

Скрипт `~/trial/keep.py` заменяет весь список диспетчеров, так что `systemd` вашего компьютера никто не спрашивает:

<!-- file: ../trial/keep.py -->
```python
from pathlib import Path
import sys

from flowkit.kernel.api import dispatch, dump
from flowkit.kernel.programs.runit import RunitUser


def setup(kernel):
    kernel.service_managers[:] = [RunitUser(Path.home() / "service")]


answer = dispatch(sys.argv[1], {"instance": "robotics.reading", "program": "board"}, human=True, setup=setup)
print(dump(answer.get("error") or {key: answer[key] for key in ("program", "manager", "changed") if key in answer}))
listed = dispatch("programs", {}, setup=setup)["programs"]
print(dump({"service": [item["service"] for item in listed]}))
```

<!-- run -->
```sh
cd ~/trial
mkdir ~/service
python keep.py service-enable
cat ~/service/flowkit-board-*/run | grep -o "robotics.reading board"
echo "--- and off"
python keep.py service-disable
ls ~/service
```

<!-- output -->
```
program: board
manager: runit

service:
- true

robotics.reading board
--- and off
program: board
changed: true

service:
- false
```

Команда в файле — это `flowkit run robotics.reading board --root <project>` с полными путями. Диспетчер запускает FlowKit, а не саму программу, поэтому при каждом запуске идут обычные проверки: разрешён ли проект, разрешён ли код расширения, есть ли постоянное разрешение на эту службу. Если хоть одна не прошла, программа не стартует.

## Сделайте постоянным

Положите объект в список `service_managers` в `flowkit/kernel/api.py` и подумайте о месте. `service-enable` берёт первый доступный диспетчер. Объект после `SystemdUser` используется только там, где `systemd` не отвечает, — для `runit` это и нужно. Тот, кто должен побеждать `systemd`, стоит перед ним. `service-disable` спрашивает всех, так что служба, созданная одним диспетчером, удаляется и тогда, когда первым стал другой.

**Готово, когда** программа отвечает после выхода и повторного входа, а `flowkit service-disable` её останавливает. Пример выше показывает только то, что делают FlowKit и класс. Запустит ли программу система, видно лишь на машине с этим диспетчером.

## Когда нет ни одного диспетчера

<!-- run -->
```sh
cd ~/trial
rmdir ~/service
python keep.py service-enable
```

<!-- output -->
```
code: service_unavailable
message: 'This machine has no service manager that FlowKit can use. Start the program yourself: flowkit run robotics.reading board'
details:
  command: flowkit run robotics.reading board

service:
- false
```

Ничего не разрешено и не записано, а сообщение называет команду, которая работает без диспетчера. Если `enable` упал на полпути, уберите записанное и поднимите `KernelError` с кодом `service_failed`: тогда FlowKit отзовёт постоянное разрешение, которое уже сохранил для службы.

## Тесты

Смотрите `tests/kernel/programs/test_kernel_services.py`. Ни один тест не должен обращаться к настоящему диспетчеру компьютера: передайте папку в конструктор, как здесь, или поставьте в начало `PATH` поддельную программу, как делает фикстура `systemctl`. Что видит человек: [постоянная работа программы](keep-program-running.md).
