# Как долго действует разрешение на секрет?

Разрешение `flowkit allow-secret` действует без срока, пока четыре вещи остаются такими, какими их видел человек: имя секрета, хранилище, расширение и список операций и программ, которые его получают. Изменение любой из них лишает код секрета, пока человек не разрешит снова. Новое содержимое секрета и новая версия расширения с теми же списками разрешение не отменяют.

Где лежат файлы — в заметке [о хранилищах секретов](secret-stores.md), как код получает секрет — [здесь](secret-delivery.md), что видно о каждой потребности — в заметке [о flowkit secrets](secret-needs.md).

## Три стороны и три имени

```mermaid
flowchart LR
    author["Автор расширения"] -->|объявляет потребность| need["secrets в extension.yaml"]
    project["Проект"] -->|называет секрет| link["secrets в instance.yaml"]
    human["Человек на этой машине"] -->|разрешает| grant["allow-secret, вне проекта"]
    need --> code["Код получает секрет"]
    link --> code
    grant --> code
```

Код получает секрет, только когда сошлись все три.

| Кто | Что решает | Где |
|---|---|---|
| Автор расширения | Что нужно коду, под каким именем, каким операциям и программам | `secrets` в `extension.yaml`: **потребность** |
| Проект | Какой секрет отвечает этой потребности в этом экземпляре | `secrets: {<need>: <name>}` в `instance.yaml`: **сопоставление**. Без записи имя потребности и есть имя секрета |
| Человек за компьютером | Что этот код действительно может получить этот секрет | `flowkit allow-secret <instance> <need>`: **разрешение** |

Сопоставление — обычная настройка: агент может его писать, оно попадает в git и ничего не открывает. Разрешение хранится для этого пользователя на этой машине, вне проекта, поэтому клон или `git pull` его не принесут. Неверное сопоставление — ошибка настройки, она [отключает экземпляр](broken-instances.md): `invalid_instance` для потребности, которой расширение не объявляет, `invalid_path` для значения, не похожего на имя секрета.

## Как дают разрешение

Расширение `signature` из примеров подписывает текст ключом сервиса:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/signature
flowkit connect core robotics --description "Робототехника"
flowkit connect signature robotics/bot
printf 'made-up-key' > ~/key.txt
printf 'another-made-up-key' > ~/new-key.txt
-->

<!-- run -->
```sh
flowkit set-secret signing-key --from-file ~/key.txt > /dev/null
flowkit allow-secret robotics.bot signing-key
```

<!-- output -->
```
Give a secret to the code of an extension:
  project: /home/you/wiki
  instance: robotics.bot (robotics/bot)
  extension: signature@1.0.0
  description: Sign a text with a key, so that a service which has the same key can check where it came from
  digest: 9b71d3c71d8ab8551b1c05ecb26616b5d55b8d6ada73a4f494672bbc20556780
  need: signing-key: The key that the service gave for checking signatures
  secret: signing-key
  store: project (/home/you/wiki/.secrets/signing-key)
  given as: its text, in FLOWKIT_SECRET_SIGNING_KEY
  operations that receive it:
    sign: Return the HMAC-SHA256 signature of a text

Type yes to go on: yes
instance: robotics.bot
need: signing-key
secret: signing-key
store: project
operations:
- sign
granted: true
```

Вопрос показывает всё, от чего зависит разрешение, с описанием каждой операции, а также «programs that receive it», если такие есть. Для [рабочей папки](../concepts/working-mode.md) добавляется строка, что код может измениться в любой момент.

До вопроса `allow-secret` проверяет, что секрет можно передать в объявленной форме. Отсутствующий файл даёт `secret_missing`. Непригодное хранилище, ссылка за его пределы, пустой, слишком большой или нетекстовый секрет для `as: value` дают `invalid_secret`. Для `as: file` код получает путь к файлу, поэтому его содержимое на пригодность текста не проверяется. Потребность, которой у расширения нет, даёт `unknown_secret` с известными в `known`.

После согласия FlowKit снова проверяет секрет и условия. Если секрет стал недоступен, команда сообщает причину. Если секрет пригоден, но изменились условия или папка экземпляра, она отвечает `secret_not_granted` и предлагает запустить команду заново. При отказе прежняя запись о разрешении сохраняется, а новой не появляется. Что исправить в секрете, подсказывает [`flowkit secrets`](secret-needs.md#состояния-потребности).

Это разрешение **не** заменяет разрешение на код. Нужны оба: `approve` говорит, что код вообще может выполняться, `allow-secret` — что он получает этот секрет. Кто разрешает секрет, должен доверять коду: тот сделает с секретом что угодно.

## Что его отменяет, а что нет

| Изменение | Разрешение |
|---|---|
| Новое содержимое секрета, повторный `set-secret` | Действует |
| Новая версия расширения с теми же операциями и программами для этой потребности | Действует; новому коду нужно своё разрешение |
| Экземпляр отключён и подключён снова в той же папке с тем же расширением | Действует |
| Изменился адрес экземпляра, а папка нет | Действует |
| Другое имя в `instance.yaml` | Кончается |
| В хранилище проекта появился файл с тем же именем, а разрешён был пользовательский | Кончается |
| Версия или правка рабочей папки, которая даёт потребность на одну операцию или программу больше или меньше | Кончается |
| Другое расширение в той же папке | Кончается |
| Смена установленной версии на рабочую папку и обратно, или одной рабочей папки на другую | Кончается |
| Папку экземпляра переместили внутри проекта | Кончается: разрешение принадлежит папке |
| Проект скопирован, клонирован или перенесён | В новом месте его нет |
| Папка проекта создана заново по тому же пути, например из резервной копии | Кончается вместе с разрешением на проект: для системы это другая папка |

FlowKit сравнивает это при каждом запуске кода, поэтому изменённое расширение ни на миг не получает секрет. В момент изменения никому не сообщается: следующий вызов отклоняется, а `status` называет потребность.

<!-- run: fails -->
```sh
printf 'secrets: {signing-key: bot/service}\n' >> robotics/bot/instance.yaml
flowkit set-secret bot/service --from-file ~/new-key.txt > /dev/null
flowkit call robotics.bot sign '{text: "Оплачено"}' --request-id first
```

<!-- output -->
```
error:
  code: secret_not_granted
  message: 'A person has not allowed robotics.bot to use the secret bot/service for signing-key. What was allowed before had another name, store, extension or list of operations and programs. They can do it in a terminal with: flowkit allow-secret robotics.bot signing-key'
  details:
    instance: robotics.bot
    need: signing-key
    secret: bot/service
    command: flowkit allow-secret robotics.bot signing-key
```

**Если вернутся прежние условия, разрешение снова действует**, пока для этой потребности не разрешили ничего другого: человек соглашался ровно на эти условия. FlowKit хранит один набор условий на потребность, и новый `allow-secret` заменяет прежний.

<!-- run -->
```sh
sed -i '/^secrets:/d' robotics/bot/instance.yaml
flowkit call robotics.bot sign '{text: "Оплачено"}' --request-id first
```

<!-- output -->
```
signature: 88a65ab1ef9168761fe41184a7cceb643460bc19f8ab8036deea06734aa06432
```

## Как забрать

<!-- run -->
```sh
flowkit revoke-secret robotics.bot signing-key
```

<!-- output -->
```
Stop giving a secret to the code of an extension:
  project: /home/you/wiki
  instance: robotics.bot (robotics/bot)
  need: signing-key

Type yes to go on: yes
instance: robotics.bot
need: signing-key
granted: false
changed: true
```

`changed: false` значит, что разрешено ничего не было. Команда работает и для сломанного экземпляра, так что разрешение всегда можно отозвать. Для уже не подключённого — нет: сначала снова подключите папку или удалите сам секрет.

Отзыв касается следующего запуска кода. Работающая программа сохраняет полученное, а ключ, который кто-то увидел, лучше заменить у сервиса, который его выдал. Забрать больше сразу: `unapprove` останавливает весь код расширения ([разрешения](code-approval.md)), а удаление файла секрета отнимает его у всех.
