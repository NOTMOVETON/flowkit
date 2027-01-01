# Как дать расширению ключ?

Двумя командами в своём терминале: `flowkit set-secret <name>` сохраняет значение на вашей машине, а `flowkit allow-secret <instance> <need>` разрешает коду этого экземпляра его получать. `flowkit secrets` показывает, что нужно каждому экземпляру, и печатает эти команды. FlowKit отдаёт значение только разрешённому коду и никогда агенту, и ни одну из двух команд агент выполнить не может.

Вы владелец и хотите, чтобы агент подписывал сообщения для сервиса, который выдал вам ключ. Расширение `signature` из примеров объявляет потребность `signing-key` и имеет одну операцию `sign`, которая его получает.

```mermaid
flowchart LR
    none["Секрета нет<br/>secret_missing"]
    stored["Сохранён<br/>secret_not_granted"]
    granted["Разрешён:<br/>код получает ключ"]
    none -->|"set-secret"| stored
    stored -->|"allow-secret"| granted
    granted -->|"revoke-secret"| stored
```

Сохранить и разрешить — два отдельных шага. Под каждым состоянием названо, чем кончается вызов операции.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/signature
flowkit connect signature signature
-->

## Посмотрите, что нужно

<!-- run -->
```sh
cd ~/wiki
flowkit secrets signature
```

<!-- output -->
```
needs:
- instance: signature
  need: signing-key
  description: The key that the service gave for checking signatures
  as: value
  required: true
  secret: signing-key
  store: missing
  granted: false
  operations:
  - sign
  problem: unbound
  command: flowkit set-secret signing-key && flowkit allow-secret signature signing-key
```

Потребность (`need`) — то, что просит расширение, под своим именем. Секрет — то, что храните вы; по умолчанию его имя совпадает с именем потребности: [потребности, имена и хранилища](../concepts/secret.md). Агент, который вызовет операцию сейчас, получит `secret_missing` с той же командой в сообщении и передаст её вам:

<!-- run: fails -->
```sh
flowkit call signature sign '{text: "Оплачено"}' --request-id first
```

<!-- output -->
```
error:
  code: secret_missing
  message: 'signature needs the secret signing-key for signing-key, and no store has it. A person can store and allow it in a terminal with: flowkit set-secret signing-key && flowkit allow-secret signature signing-key If it is stored under another name, write that name under secrets in instance.yaml.'
...
```

## Сохраните значение

В вашем терминале:

```sh
flowkit set-secret signing-key
```

После вашего `yes` команда спрашивает `Value of signing-key:` и не показывает набранное. Ключ из нескольких строк берут из файла, `--from-file <path>`; так сделано и в примере:

<!-- run -->
```sh
printf 'made-up-key\n' > ~/key
flowkit set-secret signing-key --from-file ~/key
```

<!-- output -->
```
Store a secret:
  secret: signing-key
  store: project, for this project
  file: /home/you/wiki/.secrets/signing-key
  content: the file /home/you/key

Type yes to go on: yes
secret: signing-key
store: project
path: /home/you/wiki/.secrets/signing-key
replaced: false
```

Теперь секрет лежит в `.secrets/` проекта: папку и файл читает только ваш пользователь. Создавая эту папку, FlowKit добавляет `.secrets/` в `.gitignore`. Если папка уже была, всё остаётся как есть, поэтому сами проверьте, что git её игнорирует. С `--user` секрет сохраняется для всех ваших проектов. Пустое значение отклоняется с `invalid_value`, а значение, которое передаётся программе текстом, может быть не больше 64 КиБ в UTF-8. Остальное: [где лежат секреты](../contracts/secret-stores.md).

## Разрешите коду его получить

Сохранить ещё не значит разрешить. Пока вы не разрешили, тот же вызов кончается `secret_not_granted`. Если `allow-secret` вместо вопроса ответит `invalid_secret`, вы увидите, что исправить. Для непригодного значения сохраните ключ командой из `details.command` и повторите `allow-secret`.

<!-- run -->
```sh
flowkit allow-secret signature signing-key
```

<!-- output -->
```
Give a secret to the code of an extension:
  project: /home/you/wiki
  instance: signature (signature)
  extension: signature@1.0.0
  description: Sign a text with a key, so that a service which has the same key can check where it came from
  digest: <digest>
  need: signing-key: The key that the service gave for checking signatures
  secret: signing-key
  store: project (/home/you/wiki/.secrets/signing-key)
  given as: its text, in FLOWKIT_SECRET_SIGNING_KEY
  operations that receive it:
    sign: Return the HMAC-SHA256 signature of a text

Type yes to go on: yes
instance: signature
need: signing-key
secret: signing-key
store: project
operations:
- sign
granted: true
```

## Проверьте

<!-- run -->
```sh
flowkit call signature sign '{text: "Оплачено"}' --request-id first
flowkit secrets signature
```

<!-- output -->
```
signature: <digest>
needs:
- instance: signature
  need: signing-key
  description: The key that the service gave for checking signatures
  as: value
  required: true
  secret: signing-key
  store: project
  granted: true
  operations:
  - sign
```

Цель достигнута: `granted: true`, поля `problem` нет, операция отвечает. Ключ при каждом запуске получает только код операций и программ, перечисленных в вопросе.

## От чего это не защищает

FlowKit заменяет точный текст секрета в ответе операции на `[secret]`. Он не может помешать разрешённому коду записать секрет в файл или отправить куда-то. Кроме того, любая программа с вашими правами, в том числе оболочка агента, может прочитать файлы в `.secrets/`. Правило, что агенты их не открывают, — это указание агенту, а не защита. Разрешайте секрет только коду, которому доверяете.

## Дальше

Другое имя секрета, повторный вопрос, отзыв разрешения и разбор `problem` — в заметке [«Как изменить или забрать выданный ключ?»](change-secret-grant.md). Какой код получает разрешение и как оно хранится: [разрешения на секреты](../contracts/secret-grants.md). Как значение попадает в программу: [передача секрета](../contracts/secret-delivery.md). Аргументы: [`set-secret`](../reference/commands/secrets.md#set-secret), [`allow-secret`](../reference/commands/secrets.md#allow-secret), [`secrets`](../reference/commands/secrets.md#secrets).
