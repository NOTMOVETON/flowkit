# Что получает программа при запуске?

Программа узнаёт из переменных окружения, для какого экземпляра она работает, с какими настройками и секретами и как вызывать FlowKit. Остальное окружение наследуется от процесса `flowkit run`. Запускается она в папке экземпляра, а слова после `--` приходят ей без изменений.

Кто и когда может её запустить, сказано в [контракте о flowkit run](programs.md).

Расширение `lab` объявляет программу `monitor`, которая следит за током стенда. Со словом `--once` она печатает то, что получила, и заканчивается:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/programs
echo "Измерь ток привода." > lab/measure.md
cat > lab/extension.yaml <<'Y'
format: 2
id: lab
version: 1.0.0
description: Измерения на стенде
skills:
  measure: {description: Измерить ток привода, instructions: measure.md, inputs: brief.yaml}
programs:
  monitor:
    description: Следить за током стенда
    run: [python3, programs/monitor.py]
    url: "http://127.0.0.1:{{settings.port}}/"
Y
printf 'properties: {port: {type: integer}}\nsettings: {port: 8400}\n' > lab/brief.yaml
cat > lab/programs/monitor.py <<'P'
import os, pathlib, sys, time
if "--once" in sys.argv:
    print("words:", *sys.argv[1:])
    print("folder:", pathlib.Path.cwd())
    for name in sorted(os.environ):
        if name.startswith("FLOWKIT_") and name not in ("FLOWKIT_HOME", "FLOWKIT_BIN"):
            print(f"{name}={os.environ[name]}")
    sys.exit(3)
print("Слежу за током", flush=True)
time.sleep(110)
P
flowkit connect ./lab robotics/lab
flowkit approve --path ./lab
-->

```yaml
programs:
  monitor:
    description: Следить за током стенда
    run: [python3, programs/monitor.py]
    url: "http://127.0.0.1:{{settings.port}}/"
```

<!-- run: fails -->
```sh
flowkit run robotics.lab monitor -- --once
```

<!-- output -->
```
words: --once
folder: /home/you/wiki/robotics/lab
FLOWKIT_EXTENSION_FOLDER=/home/you/wiki/lab
FLOWKIT_INSTANCE=robotics.lab
FLOWKIT_INSTANCE_FOLDER=/home/you/wiki/robotics/lab
FLOWKIT_PROJECT_ROOT=/home/you/wiki
FLOWKIT_SESSION=program:robotics.lab.monitor
FLOWKIT_SETTINGS={"port":8400}
```

(Переменная `FLOWKIT_BIN` здесь не показана: она зависит от установки.)

## Процесс

| Что | Значение |
|---|---|
| Команда | Слова из `run`, затем слова после `--` из командной строки, без изменений и без оболочки |
| Рабочая папка | Папка **экземпляра**. Операция стартует в папке расширения, а программа работает на один экземпляр |
| Ввод, вывод и ошибки | Те же потоки, которые получила команда `flowkit run`. FlowKit их не читает, не сохраняет и не очищает |

## Переменные окружения

Всё, что FlowKit задаёт, заменяет одноимённые переменные окружения команды:

| Переменная | Когда | Значение |
|---|---|---|
| `FLOWKIT_PROJECT_ROOT` | Всегда | Абсолютный путь проекта |
| `FLOWKIT_INSTANCE` | Всегда | Адрес экземпляра |
| `FLOWKIT_INSTANCE_FOLDER` | Всегда | Абсолютный путь его папки |
| `FLOWKIT_EXTENSION_FOLDER` | Всегда | Абсолютный путь папки расширения, чтобы читать его файлы |
| `FLOWKIT_SETTINGS` | Всегда, без настроек `{}` | Один объект JSON со всеми настройками, которые объявляет какой-либо навык расширения: значение экземпляра, иначе по умолчанию |
| `FLOWKIT_BIN` | Всегда | Полный путь `flowkit`: из переменной `FLOWKIT_BIN` окружения команды, если она называет программу, иначе из этой установки, иначе первый в `PATH` |
| `FLOWKIT_SESSION` | Всегда | `program:<address>.<name>` — сессия, под которой идут её вызовы |
| `FLOWKIT_SECRET_<NEED>`, `FLOWKIT_SECRET_<NEED>_FILE` | Для каждой разрешённой потребности, названной программой | Текст секрета или путь его файла ([как код получает секрет](secret-delivery.md)) |
| Все прочие | Как у команды `flowkit run` | Без изменений. Например, `PATH`, `HOME` и `FLOWKIT_HOME`, если она задана. Унаследованные переменные `FLOWKIT_SECRET_…` убираются |

Настройки и секреты читаются один раз, при запуске: изменения дойдут только со следующим. Состояние не передаётся вовсе; программа спрашивает его сама командой `$FLOWKIT_BIN state`.

## Какой файл означает слово

Слова из `run`, которые называют файлы расширения, приходят программе полными путями, остальные — как записаны ([какое слово считается файлом](extension-skills-and-code.md#программы)). Первое слово ищется по `PATH`. Так `python3` из примера берётся из окружения запустившей программу оболочки вместе с установленными в нём пакетами. Отсутствующий файл расширения обнаруживается при проверке расширения, а не при запуске.

## Сессия программы

Ключ сессии одинаков при каждом запуске. Поэтому все вызовы программы — одна сессия: повторный `--request-id` узнаётся после перезапуска, а `set` знает, что программа видела в прошлый раз ([какой ключ у сессии](session-keys.md)). Подпроцессу, который должен быть отдельной сессией, нужен другой ключ. Изменения программы обрабатываются как работа агента: объединяются по полям, и о них узнают сессии, [привязанные к экземпляру](bindings.md).
