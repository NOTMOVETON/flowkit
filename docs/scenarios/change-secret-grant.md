# Как изменить или забрать выданный расширению ключ?

Другое имя секрета для экземпляра пишут в его `instance.yaml` под `secrets`, после чего разрешают заново через `allow-secret`. Забирает разрешение `flowkit revoke-secret <instance> <need>`, сам секрет при этом остаётся. Новое значение под тем же именем нового разрешения не требует.

Пример начинается там, где кончается [выдача ключа](give-secret.md): экземпляр `signature` подключён, секрет `signing-key` сохранён в проекте и разрешён.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/signature
flowkit connect signature signature
printf 'made-up-key\n' > ~/key
flowkit set-secret signing-key --from-file ~/key
flowkit allow-secret signature signing-key
-->

## Другое имя или два аккаунта

Если ваш секрет называется иначе или два экземпляра работают с разными аккаунтами, впишите имя в `instance.yaml` экземпляра. Это может сделать и агент: само по себе это ничего не разрешает.

<!-- run -->
```sh
printf 'second-account-key\n' > ~/key2
flowkit set-secret service/second-account --from-file ~/key2 --user
flowkit connect signature signature-2
printf 'secrets: {signing-key: service/second-account}\n' >> signature-2/instance.yaml
flowkit allow-secret signature-2 signing-key
flowkit secrets signature-2
```

<!-- output -->
```
...
needs:
- instance: signature-2
  need: signing-key
  description: The key that the service gave for checking signatures
  as: value
  required: true
  secret: service/second-account
  store: user
  granted: true
  operations:
  - sign
```

Каждый экземпляр разрешается отдельно. Разрешение для `signature` ничего не даёт экземпляру `signature-2`.

## Когда спросят снова

Новое значение под тем же именем не требует нового разрешения. Новая версия расширения тоже, если она отдаёт секрет тем же операциям и программам. Вас спросят снова, если сменилось имя, хранилище, где секрет находится, расширение или этот список.

Хранилище входит в условия намеренно. Здесь под именем вашего пользовательского секрета появляется секрет проекта, а в проекте ищут первым:

<!-- run: fails -->
```sh
printf 'project-copy\n' > ~/key3
flowkit set-secret service/second-account --from-file ~/key3
flowkit call signature-2 sign '{text: "Оплачено"}' --request-id second
```

<!-- output -->
```
...
error:
  code: secret_not_granted
  message: 'A person has not allowed signature-2 to use the secret service/second-account for signing-key. What was allowed before had another name, store, extension or list of operations and programs. They can do it in a terminal with: flowkit allow-secret signature-2 signing-key'
...
```

Код не получил ни того, ни другого значения. Если вы имели в виду секрет проекта, выполните `allow-secret` снова. Иначе удалите файл из `.secrets/`, и прежнее разрешение заработает опять.

## Забрать

<!-- run -->
```sh
flowkit revoke-secret signature signing-key
```

<!-- output -->
```
Stop giving a secret to the code of an extension:
  project: /home/you/wiki
  instance: signature (signature)
  need: signing-key

Type yes to go on: yes
instance: signature
need: signing-key
granted: false
changed: true
```

Секрет остаётся сохранённым. Чтобы убрать и его, удалите файл.

## Ключ для другой программы

Программе, которая читает ключ из файла, например `ssh`, агент спрашивает путь и никогда содержимое:

<!-- run -->
```sh
flowkit secrets --path signing-key
```

<!-- output -->
```
secret: signing-key
store: project
path: /home/you/wiki/.secrets/signing-key
```

Потом он выполняет `ssh -i <path> …`. `allow-secret` здесь не нужен: эта команда — про код расширений.

## Что значит `problem`

| `problem` | Смысл | Что делать |
|---|---|---|
| `unbound` | ни в одном хранилище нет секрета с именем потребности | две команды из `command` или имя сохранённого секрета под `secrets` в `instance.yaml` |
| `missing` | `instance.yaml` называет секрет, которого нет ни в одном хранилище | две команды из `command` |
| `invalid` | секрет — ссылка, ведущая за пределы хранилища, хранилище не настоящая папка или значение пустое, не текст либо больше 64 КиБ | то, что говорит `message`: положить туда сам файл или сохранить значение заново командой из `command` |
| `not_granted` | сохранён, но на этих условиях не разрешён | `allow-secret <instance> <need>` |

FlowKit смотрит в значение только затем, чтобы понять, можно ли его передать. Принимает ли сервис этот ключ, видно, когда им пользуются.
