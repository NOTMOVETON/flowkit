# Где кончается защита секрета и что должен учесть автор расширения?

FlowKit прячет только точный текст секрета в ответе и тексте ошибки операции. Всё остальное, что код делает с ключом, на совести автора. Разрешение владельца привязано к списку операций и программ, получающих секрет: расширите список, и старое разрешение перестанет действовать.

Пример продолжает [сценарий о ключе для расширения](use-secret-in-extension.md): операция `publish` подключённого экземпляра `choices` получает `board-key` и `board-login`, оба сохранены и разрешены.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n' > extensions/decisions/instructions/decide.md
printf 'b0ard-key-7Qx9' > ~/board-key.txt
printf '{"user": "wiki-bot", "token": "l0gin-42"}' > ~/board-login.json
repo="$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$(command -v flowkit)")"
python3 - "$repo/docs/scenarios/use-secret-in-extension.md" <<'P'
import pathlib, re, sys
text = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
for path, body in re.findall(r"^<!-- file: (\S+) \S+\n```\w*\n(.*?)^```$", text, re.M | re.S):
    pathlib.Path(path).write_text(body, encoding="utf-8")
P
sed -i 's/secrets: \[board-key\]/secrets: [board-key, board-login]/' extensions/decisions/extension.yaml
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit approve --path extensions/decisions
flowkit set-secret board-key --from-file ~/board-key.txt
flowkit allow-secret choices board-key
flowkit set-secret board-login --from-file ~/board-login.json
flowkit allow-secret choices board-login
-->

## Что FlowKit скрывает

Пусть обработчик по ошибке вернул ключ:

<!-- run -->
```sh
sed -i 's/"login": login is not None}/"login": login is not None, "used": key}/' extensions/decisions/operations/publish.py
sed -i 's/^  login: .*/&\n  used: Only to see what FlowKit hides/' extensions/decisions/contracts/published.yaml
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id four
```

<!-- output -->
```
signature: 118b402d256a9fa56de04ecbe4f569c347b9aeb9c47520758a25f83419ff24e5
login: true
used: '[secret]'
```

FlowKit заменяет точный текст секрета в ответе и в тексте ошибки операции на `[secret]`. Он не замечает часть секрета, другую кодировку, то, что код пишет в файлы или отправляет наружу. Поэтому не возвращайте, не печатайте и не сохраняйте секрет, а другой программе передавайте его через её ввод или файл, но не аргументом команды. Вывод программы, которую запускает человек, не фильтруется вообще ([как код получает секрет](../contracts/secret-delivery.md)).

## Расширили круг получателей — спросят снова

Владелец согласился отдавать `board-key` операции `publish`. Добавьте вторую операцию с той же потребностью:

<!-- run: fails -->
```sh
sed -i 's/^secrets:/  check:\n    description: Ask the board whether it is reachable\n    inputs: contracts\/decision.yaml\n    outputs: contracts\/published.yaml\n    handler: operations\/publish.py\n    secrets: [board-key]\n\n&/' extensions/decisions/extension.yaml
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id five
```

<!-- output -->
```
error:
  code: secret_not_granted
  message: 'A person has not allowed choices to use the secret board-key for board-key. What was allowed before had another name, store, extension or list of operations and programs. They can do it in a terminal with: flowkit allow-secret choices board-key'
...
```

Даже `publish`, которая не менялась, останавливается, пока человек не разрешит новый список. Новая версия с тем же списком нового ответа не требует ([сколько держится разрешение](../contracts/secret-grants.md)). Поэтому сообщайте пользователям, когда версия отдаёт секрет большему числу кода.

## Где секрета не бывает

У вызова через `ext:` нет экземпляра, а значит, и владельца, который мог бы что-то разрешить. Необязательного секрета там нет, а обязательный отменяет вызов:

<!-- run: fails -->
```sh
flowkit call ext:decisions publish '{text: "Берём Cyclone DDS"}' --request-id six
```

<!-- output -->
```
error:
  code: secret_not_granted
  message: publish needs the secret board-key, which only an instance can have. Connect one of decisions and call the operation there.
...
```

Операция, названная в `migrate`, секретами пользоваться не может: такое объявление отклоняется. [Программа](write-program.md) перечисляет потребности так же и находит их в тех же переменных.

## Две потребности и одна переменная

Две потребности не должны давать одно имя переменной:

<!-- run: fails -->
```sh
sed -i 's/  board-key: {.*/&\n  board_key: {description: Another key}/; s/secrets: \[board-key, board-login\]/secrets: [board-key, board_key, board-login]/' extensions/decisions/extension.yaml
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: invalid_manifest
  message: The secrets board-key and board_key would share one environment variable. Rename one.
...
```

Самое маленькое рабочее расширение с секретом — `examples/extensions/signature` в репозитории FlowKit.
