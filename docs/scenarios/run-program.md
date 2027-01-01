# Как запустить страницу расширения?

Выполните `flowkit run <instance> <program>` в своём терминале. Программа работает на переднем плане, пока вы не нажмёте Ctrl-C, а страница, если она есть, доступна по напечатанному адресу. `flowkit programs` показывает, какие программы есть в проекте и какие из них работают. Агент их видит и запустить не может, кроме той, что вы [велели системе держать запущенной](keep-program-running.md).

Вы владелец. В проекте есть экземпляр `robotics.reading` расширения `reading-list`, а в нём одна программа `board`: страница в браузере с работами и очередью чтения.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
flowkit set robotics.reading queue.dds title="Обзор DDS" status=waiting
-->

## Посмотрите, что есть

<!-- run -->
```sh
cd ~/wiki
flowkit programs
```

<!-- output -->
```
programs:
- instance: robotics.reading
  program: board
  description: A page in the browser with the works and the queue
  url: http://127.0.0.1:8321/
  running: []
  service: false
  start: flowkit run robotics.reading board
```

`url` — адрес, объявленный расширением: там программа окажется, если запустить её без аргументов. `start` — команда запуска. Список охватывает все экземпляры проекта; `flowkit programs <instance>` сужает его до одного. У программы, которую нельзя запустить, есть `problem`, например `code_not_approved`.

## Запустите

В вашем терминале:

```sh
flowkit run robotics.reading board
```

Она печатает `http://127.0.0.1:8321/` и остаётся работать. Откройте адрес в браузере. Вопросов не задаётся: код расширения вы разрешили при установке, а набранная команда и есть ваше решение запустить. Страница строится заново из состояния экземпляра при каждом запросе.

Всё после `--` достаётся программе. Аргументы у неё свои, спросите у неё: `flowkit run robotics.reading board -- --help` покажет, что `board` принимает `--port`.

## Проверьте, что работает

Пример запускает страницу в фоне на свободном порту и читает её, как читал бы браузер:

<!-- run -->
```sh
flowkit run robotics.reading board -- --port 0 > ~/board.log 2>&1 &
board=$!
until grep -q http ~/board.log; do sleep 0.1; done
python3 -c 'import sys, urllib.request; print(urllib.request.urlopen(sys.argv[1]).read().decode())' "$(head -1 ~/board.log)"
flowkit programs robotics.reading
flowkit run robotics.reading board || true
kill -INT $board
wait $board && echo stopped
```

<!-- output -->
```
<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=10><title>robotics.reading</title>
<h1>Works</h1><ul><li>nothing</ul>
<h1>Queue</h1><ul><li>Обзор DDS: waiting</ul>
programs:
- instance: robotics.reading
  program: board
  description: A page in the browser with the works and the queue
  url: http://127.0.0.1:8321/
  running:
...
error:
  code: program_running
...
stopped
```

Цель достигнута, когда страница отвечает, а в `running` стоит процесс со временем запуска. Второй запуск той же программы для того же экземпляра получает отказ `program_running` с номером процесса, если расширение не разрешило несколько. Ctrl-C или `kill` процесса `flowkit run` останавливает программу, и команда завершается с её кодом.

## Что программа получает и делает

Она стартует в папке экземпляра с вашим окружением, переменными о проекте, экземпляре и настройках и с [секретами](give-secret.md), которые вы ей разрешили. С проектом она работает теми же командами, что и агент, но под своей сессией `program:robotics.reading.board`. Поэтому записанное ею регистрируется и сливается как любое изменение, а сессии, привязанные к экземпляру, об этом узнают. Это обычный код с вашими правами, `flowkit run` его ничем не ограничивает. У страницы из примера нет пароля: прочитать её может любой, кто достаёт до `127.0.0.1` этого компьютера. [На что программа может рассчитывать](../contracts/programs.md).

## Когда не запускается

<!-- run: fails -->
```sh
flowkit run robotics.reading page
```

<!-- output -->
```
error:
  code: unknown_program
  message: reading-list has no program 'page'.
  details:
    program: page
    instance: robotics.reading
    known:
    - board
```

Неверный аргумент отклоняет сама программа, своими словами:

<!-- run: fails -->
```sh
flowkit run robotics.reading board -- --port nine
```

<!-- output -->
```
usage: board.py [-h] [--port PORT]
board.py: error: argument --port: invalid int value: 'nine'
```

Остальные отказы:

| Код ошибки | Что делать |
|---|---|
| `code_not_approved` | `flowkit approve <id>@<version>`, а для [рабочего режима](try-extension-folder.md) — с `--path` |
| `secret_missing`, `secret_not_granted` | выполнить команду из сообщения: [как дать ключ](give-secret.md) |
| `program_failed` | программы, названной в `extension.yaml`, нет на этой машине; установите её |
| `human_required` | команду вызвал агент или скрипт без терминала; запустите сами |

Занятый другим процессом порт — ошибка самой программы: она завершается со своим сообщением.

## Когда она должна пережить терминал

Вместе с терминалом программа останавливается. Чтобы она стартовала при каждом входе и после падения, [отдайте её диспетчеру служб](keep-program-running.md).

Расписания в расширения не входят. Свой код по расписанию, через cron или что-то похожее, вызывает `flowkit` как агент без плагина, со своим ключом `--session`: [работа без плагина](work-without-plugin.md). Ему доступно только то, что доступно агенту, так что `flowkit run` он выполнить не может.

Аргументы: [`programs`](../reference/commands/programs.md#programs), [`run`](../reference/commands/programs.md#run).
