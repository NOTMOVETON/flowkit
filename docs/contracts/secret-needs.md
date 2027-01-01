# Что flowkit secrets показывает о секретах экземпляров?

`flowkit secrets` перечисляет потребности экземпляров в секретах и говорит о каждой, чего ей не хватает и что должен сделать человек. Отдельными списками идут имена из хранилищ, которыми ни одна потребность не пользуется. Значения команда не показывает никогда.

Что такое потребность и сопоставление, сказано в [заметке о разрешении на секрет](secret-grants.md).

## Состояния потребности

Расширение `signature` из примеров подписывает текст ключом сервиса. Сразу после подключения ключа ему не хватает:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/signature
flowkit connect core robotics --description "Робототехника"
flowkit connect signature robotics/bot
-->

<!-- run -->
```sh
flowkit secrets robotics.bot
```

<!-- output -->
```
needs:
- instance: robotics.bot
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
  command: flowkit set-secret signing-key && flowkit allow-secret robotics.bot signing-key
```

| Поле | Смысл |
|---|---|
| `instance`, `need`, `description` | Кому это нужно и зачем, словами автора |
| `as` | `value`: код получает текст; `file`: получает путь |
| `required` | Падает ли код без него |
| `secret` | Имя, которое ищется: из сопоставления или имя потребности |
| `store` | `project`, `user` или `missing`, когда файла нет ни там, ни там |
| `granted` | Получил бы код секрет сейчас |
| `operations`, `programs` | Кто его получает. `programs` нет, когда их нет |
| `problem`, `command`, `message` | Чего не хватает и что должен выполнить человек; нет, когда всё готово |

| `problem` | Состояние | Что делать |
|---|---|---|
| `unbound` | Файла нет, и `instance.yaml` имени не называет | Сохранить секрет под именем потребности или сопоставить с существующим |
| `missing` | `instance.yaml` называет секрет, которого нет ни в одном хранилище | Сохранить его или исправить имя |
| `not_granted` | Файл есть, а под этими условиями его не разрешали | `allow-secret` |
| `invalid` | Хранилище нельзя спросить: ссылка ведёт наружу или это не настоящая папка. Что именно, говорит `message`. Во втором случае сам `flowkit secrets` падает с `invalid_secret`, и потребность видна только в `status` и `problems` | Починить хранилище |

Потребность без `problem` готова. Годится ли содержимое — не пусто ли, не слишком ли велико для значения — видно только [когда код его получает](secret-delivery.md).

`flowkit status` и `flowkit problems` показывают то же в `secrets`, но только то, чего кому-то не хватает: все неготовые обязательные потребности и необязательные, которые начали настраивать — сопоставлением, файлом или испорченным хранилищем.

## Имена, которыми никто не пользуется

<!-- setup
mkdir ~/other && cd ~/other
flowkit init
printf 'made-up-key\n' > ~/key.txt
flowkit set-secret signing-key --from-file ~/key.txt
-->

<!-- run -->
```sh
flowkit secrets
```

<!-- output -->
```
needs: []
unbound_project:
- signing-key
```

| Поле | Смысл |
|---|---|
| `needs` | По записи на каждую потребность экземпляров; здесь пусто, потому что ни одному экземпляру секрет не нужен |
| `unbound_project` | Имена в хранилище проекта, которыми не пользуется ни одна потребность |
| `unbound_user` | То же для хранилища пользователя |
| `counts` | Размеры списков, когда что-то не влезло. Каждый список идёт страницами по 50; страницу выбирают `--limit` и `--offset` |

Неиспользуемое имя — не ошибка: ключом для `ssh` пользуются только по пути. Ссылка, ведущая из хранилища, в списке не появляется. Ни размер, ни возраст секрета FlowKit не сообщает.
