# Как написать программу, которая продолжает работать?

Объявите её в `extension.yaml` под `programs`: описание и командная строка запуска. Запускает её человек командой `flowkit run <instance> <program>` или держит службой; агент видит, что программа есть, а запустить её не может. Она работает в папке экземпляра с окружением этого человека, узнаёт проект из переменных `FLOWKIT_*` и читает и меняет его только командой `flowkit`. Операция отвечает на один вызов и завершается; программа нужна тому, что продолжает работать: странице в браузере или приёму почты ([операция или программа](../concepts/operation-and-program.md)). Расписаний у расширений нет.

Автору `decisions` нужна страница с открытыми вопросами и способ подать вопрос снаружи так, чтобы агент о нём узнал.

## С чего начинаем

У расширения есть навык `decide`, программ нет.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/programs
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
-->

## Сама программа

Это обычный скрипт. Интерпретатор и пакеты — любые из тех, что есть у человека. Здесь хватает стандартной библиотеки Python:

<!-- file: extensions/decisions/programs/board.py -->
```python
"""Show the works of the instance on a page, or add one, through the flowkit command."""

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import subprocess

INSTANCE = os.environ["FLOWKIT_INSTANCE"]


def flowkit(*words):
    """Run a command of FlowKit in this project and return its answer."""
    command = [os.environ["FLOWKIT_BIN"], *words, "--root", os.environ["FLOWKIT_PROJECT_ROOT"], "--json"]
    answer = json.loads(subprocess.run(command, capture_output=True, text=True, check=False).stdout)
    if not answer["ok"]:
        raise RuntimeError(answer["error"]["message"])
    return answer


def page():
    """Return the page as HTML."""
    works = flowkit("state", INSTANCE, "works")["state"]["works"]
    items = "".join(f"<li>{escape(work['title'])}" for work in works.values())
    return f"<!doctype html><meta charset=utf-8><h1>{escape(INSTANCE)}</h1><ul>{items or '<li>nothing'}</ul>"


class Handler(BaseHTTPRequestHandler):
    """Answers every request with the page."""

    def do_GET(self):
        """Send the page, read anew for every request."""
        body = page().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    """Serve the page until Ctrl-C; with --print show it once, with --add record a question."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print", action="store_true", dest="show")
    parser.add_argument("--add", nargs=2, metavar=("NAME", "TITLE"))
    args = parser.parse_args()
    if args.add:
        flowkit("set", INSTANCE, f"works.{args.add[0]}", f"title={args.add[1]}")
        print("added", args.add[0])
    elif args.show:
        print(page())
    else:
        server = ThreadingHTTPServer(("127.0.0.1", 8322), Handler)
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


main()
```

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
entry: {text: "Run `flowkit follow <instance>` when you wait for new questions."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md

programs:
  board:
    description: A page in the browser with the open questions
    run: [python3, programs/bord.py]
    url: http://127.0.0.1:8322/

state:
  works: core.works
```

- `description` человек читает перед тем, как запустить или разрешить программу.
- `run` — командная строка списком слов. Оболочка её не читает. Слово со слешем или с `.py` на конце означает файл расширения; `python3` ищется как обычная программа.
- `url` необязателен и говорит, где программу видно. `{{settings.<name>}}` в нём подставляет [настройку](define-brief-and-result.md), например порт, который может менять владелец.

Программа может перечислить и [`secrets`](use-secret-in-extension.md). `several: true` разрешает запустить вторую рядом с первой; без него второй запуск получает `program_running`. Точные правила — в [том, что бывает в extension.yaml](../contracts/extension-skills-and-code.md).

`validate` проверяет, что файлы из командной строки есть. Выше допущена опечатка:

<!-- run: fails -->
```sh
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: missing_file
  message: 'program board run: Missing file or directory: /home/you/wiki/extensions/decisions/programs/bord.py A word with a slash names a file of the extension.'
...
```

## Подключите и посмотрите

<!-- run -->
```sh
sed -i 's/bord.py/board.py/' extensions/decisions/extension.yaml
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit programs choices
```

<!-- output -->
```
...
programs:
- instance: choices
  program: board
  description: A page in the browser with the open questions
  url: http://127.0.0.1:8322/
  running: []
  service: false
  start: flowkit run choices board
  problem: code_not_approved
```

`programs` — то, что видит агент: какие программы есть, работают ли они, где смотреть и какой командой их запускает человек. Вводный текст экземпляра тоже называет программы.

## Запускает человек

Программа — код расширения, поэтому сначала человек должен его разрешить:

<!-- run: fails -->
```sh
flowkit run choices board
```

<!-- output -->
```
error:
  code: code_not_approved
...
```

После `flowkit approve --path` для расширения в рабочем режиме или `flowkit install` для установленной версии человек запускает программу в терминале. Агент получает `human_required` ([команды для человека](../contracts/human-commands.md)). Здесь вторая сессия, `agent`, сначала привязывается к экземпляру через `follow`, потом человек запускает программу с `--add`. Слова после `--` достаются самой программе:

<!-- run -->
```sh
flowkit approve --path extensions/decisions
flowkit open choices --session agent > /dev/null
flowkit follow choices --session agent
flowkit run choices board -- --add dds "Какой DDS взять?"
flowkit wait --session agent --timeout 5
```

<!-- output -->
```
...
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the open questions
...
added dds
Work `works.dds` of `choices` (Какой DDS взять?) is new.
- status: open

If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.
```

Агент узнал о новой работе. Так программа и передаёт что-то агенту: создаёт работу через `set` или сохраняет заметку в папку с [правилом на изменение](react-to-changed-note.md) и регистрирует её. Изменение записи в обычной части состояния само ни до кого не доходит. Слышат сессии, привязанные к экземпляру, поэтому в `entry` или в навыке напишите, когда вызывать `flowkit follow` ([что слышит сессия](../contracts/bindings.md)). FlowKit сам добавляет во вводный текст экземпляра с программами, что `follow` существует, но не знает, когда он нужен вашему методу.

Страницу можно проверить и без сервера:

<!-- run -->
```sh
flowkit run choices board -- --print
```

<!-- output -->
```
<!doctype html><meta charset=utf-8><h1>choices</h1><ul><li>Какой DDS взять?</ul>
```

Без аргументов программа отдаёт страницу на `127.0.0.1` до Ctrl-C. Цель достигнута: человек открывает `http://127.0.0.1:8322/` и видит вопросы, которые читаются из экземпляра при каждом запросе.

Что достаётся программе при запуске и каких правил держаться автору, сказано в заметке [«Что получает программа?»](program-environment.md). Как владелец запускает программу и держит её после перезагрузки: [запуск страницы расширения](run-program.md), [постоянная работа](keep-program-running.md). Страница побольше, с работами и очередью, лежит в `examples/extensions/reading-list/programs/board.py` репозитория FlowKit.
