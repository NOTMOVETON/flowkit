# Что получает программа расширения и каких правил ей держаться?

Программа получает окружение команды `flowkit run`, переменные `FLOWKIT_*` с адресом проекта и экземпляра и свои секреты. Работает она в папке экземпляра, без лимита времени. Взамен она меняет проект только командой `flowkit` и сама отвечает за то, что открывает наружу.

Пример продолжает [сценарий о программе](write-program.md): расширение `decisions` с программой `board` подключено как `choices`, код разрешён.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/programs
printf '# Decide\n' > extensions/decisions/instructions/decide.md
printf 'print("board")\n' > extensions/decisions/programs/board.py
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
programs:
  board:
    description: A page in the browser with the open questions
    run: [python3, programs/board.py]
state:
  works: core.works
Y
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit approve --path extensions/decisions
-->

## Что приходит в окружении

Чтобы увидеть это, запустите программу, которая всё печатает:

<!-- run -->
```sh
cat > extensions/decisions/programs/env.py <<'P'
import os
for name in sorted(os.environ):
    if name.startswith("FLOWKIT_") and name != "FLOWKIT_HOME":
        print(name, "=", os.environ[name])
print("folder", os.getcwd())
P
sed -i 's/programs\/board.py/programs\/env.py/' extensions/decisions/extension.yaml
flowkit run choices board
```

<!-- output -->
```
...
FLOWKIT_EXTENSION_FOLDER = /home/you/wiki/extensions/decisions
FLOWKIT_INSTANCE = choices
FLOWKIT_INSTANCE_FOLDER = /home/you/wiki/choices
FLOWKIT_PROJECT_ROOT = /home/you/wiki
FLOWKIT_SESSION = program:choices.board
FLOWKIT_SETTINGS = {}
folder /home/you/wiki/choices
```

- `FLOWKIT_SETTINGS` — действующие настройки объектом JSON. Здесь он пуст, потому что ни один навык настроек не объявляет.
- `FLOWKIT_BIN`, в выводе выше пропущенная, — полный путь к программе `flowkit`.
- `FLOWKIT_SECRET_...` — секреты, которые перечислила программа.

Все остальные переменные, потоки ввода и вывода и доступные пакеты зависят от окружения запуска. Точные гарантии: [что `run` даёт программе](../contracts/program-environment.md).

## Правила для автора

- Работайте с проектом только так: `$FLOWKIT_BIN <command> --root "$FLOWKIT_PROJECT_ROOT" --json`. Карты и файлы состояния руками не меняйте. Ключ сессии из окружения отмечает изменения как сделанные программой, и они сливаются с изменениями агентов как любые другие.
- Обрабатывайте Ctrl-C и `SIGTERM`, чтобы программа успела завершить свою работу. Код завершения доходит до оболочки.
- Страницу на `127.0.0.1` может открыть любой пользователь и любая программа этой машины. Не показывайте на ней того, чего не показали бы им, и не принимайте через неё изменений, которых не приняли бы от них.
- Вывод программы не фильтруется: не печатайте секреты.

## Опечатка в имени

Неизвестное имя программы отклоняется с перечнем тех, что есть:

<!-- run: fails -->
```sh
flowkit run choices bord
```

<!-- output -->
```
error:
  code: unknown_program
  message: decisions has no program 'bord'.
  details:
    program: bord
    instance: choices
    known:
    - board
```
