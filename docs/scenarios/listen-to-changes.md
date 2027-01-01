# Как добавить в ядро слушателя изменений и свой раздел вводного текста?

Написать две функции и записать их в ядро: одну в список слушателей изменений, другую в перечень разделов ответа `open`. Соседние части ядра при этом не правят. Сценарий для тех, кто меняет сам FlowKit. Автору расширения ядро трогать не нужно: на изменение заметки отвечает [правило на изменение](react-to-changed-note.md).

## Что у вас есть

Проект, в котором экземпляр `robotics` и одна зарегистрированная заметка. Слушатель будет записывать каждое изменение в файл `journal.txt`, а новый раздел — показывать последнюю строку этого файла каждому, кто открывает экземпляр.

```mermaid
flowchart LR
    reg["Команда register"] --> saved["Заметка и карта записаны"]
    saved --> listener["Слушатель"]
    listener --> file[("journal.txt")]
    file --> section["Раздел Journal"]
    section --> answer["Ответ open"]
```

Слушателя зовут, когда изменение уже сохранено. Он узнаёт о свершившемся и отменить его не может. Раздел спрашивают при каждом `open`.

## 1. Напишите обе функции и запишите их

`python` здесь — интерпретатор той среды, в которую установлен FlowKit. Функция `setup` получает ядро до выполнения команды, в ней и делают записи.

<!-- setup
flowkit init
mkdir -p robotics/claims && echo "# Захват" > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
bin="$(dirname "$(command -v flowkit)")"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$bin/flowkit")' exec '$(sed -n '1s/^#!//p' "$bin/flowkit")' \"\$@\""; } > "$bin/python"
chmod +x "$bin/python"
-->
<!-- file: journal.py -->
```python
from pathlib import Path
from flowkit.kernel.api import dispatch
from flowkit.kernel.context.providers import Section

JOURNAL = Path("journal.txt")

def note_down(changes):
    with JOURNAL.open("a") as journal:
        journal.writelines(f"{item.event}: {item.instance.address}:{item.entry.id}\n" for item in changes)
    return ()

def journal_section(kernel, session, scope):
    if scope.kind == "instance" and JOURNAL.exists():
        yield Section("latest", "## Journal\n\n" + JOURNAL.read_text().splitlines()[-1])

def setup(kernel):
    kernel.change_observers.append(note_down)
    kernel.providers.register("journal", journal_section, order=400)

Path("robotics/claims/sensor.md").write_text("# Which sensor sees the slip\n")
dispatch("register", {"instance": "robotics", "paths": ["claims/sensor.md"]}, session="s-1", setup=setup)
answer = dispatch("open", {"address": "robotics"}, session="s-1", setup=setup)
print(answer["delivered"][-1])
print(answer["text"].partition("## Journal")[2].strip())
```

<!-- run -->
```sh
python journal.py
flowkit open robotics | grep -c Journal || echo "the installed command knows nothing of it"
```

<!-- output -->
```
robotics:journal:latest
new: robotics:sensor
0
the installed command knows nothing of it
```

Первая строка вывода — имя раздела в ответе. По нему FlowKit помнит, что сессия этот раздел уже получила. Вторая строка — содержимое раздела. Значит, сработало и то, и другое: слушатель записал новую заметку, а `open` её показал.

Новый раздел живёт по общим правилам: сессии его дают [один раз](../contracts/delivery.md), а когда места мало, его [могут опустить](../contracts/answer-size.md). Число `order` задаёт место среди разделов.

## 2. Сделайте добавление общим

Последняя строка вывода показывает границу. Обычная команда `flowkit` строит своё ядро и о добавлении не знает. Чтобы оно работало для всех, функции переносят в модуль в `flowkit/kernel/commands/`, дают ему `setup` и называют модуль в списке `AREAS` в `flowkit/kernel/api.py`. Так же [добавляют команду](add-command.md).

## Когда что-то идёт не так

| Что случилось | Что увидит вызвавший команду |
|---|---|
| Слушатель отказал с ошибкой ядра | Команда отвечает ошибкой, хотя изменение уже сохранено: [что возвращается при неудаче](../architecture/command-path.md) |
| Ошибка в самом `setup` | Не работает ни одна команда: ядро строится заново для каждой |
| Два раздела с одним именем | Ядро не строится, `ValueError` |

Если изменение надо не записать, а предотвратить, слушатель не подходит: нужен список, который спрашивают до записи. Какие списки есть и когда их спрашивают, сказано в заметке [о заменяемых частях ядра](../architecture/extension-points.md).
