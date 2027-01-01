# Как перенести в экземпляр уже готовые заметки?

Оставьте файлы на месте, подключите их папку как экземпляр, отсейте то, что не заметки, через `ignore` и регистрируйте папки целиком: `flowkit register <instance> <folder>`, а `.` возьмёт всё оставшееся. Ничего не переносится, не переименовывается и не переписывается: регистрация пишет только в `map.yaml` экземпляра.

```mermaid
flowchart TB
    connect["connect: папка стала экземпляром"] --> check["check: что в папке"]
    check --> ignore["ignore: отсеять лишнее"]
    ignore --> register["register: папки целиком,<br>потом точка для остального"]
    register --> describe["describe и link:<br>что в заметках и как они связаны"]
```

Есть проект `~/wiki`, где `robotics` подключён к папке с файлами. Вы просите агента с ней познакомиться. Ответ `connect` называет для этого навык в поле `initialize` (`robotics.initialize`): он велит агенту сделать то, что ниже, и доложить, что записано.

```
robotics/
  README.md
  run.log
  build/out.txt
  обзоры/Обзор DDS.md      в тексте ссылка на ../заметки/Замеры.md
  обзоры/Обзор Zenoh.md    ссылка на файл, которого нет
  заметки/Замеры.md
```

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
mkdir -p robotics/обзоры robotics/заметки robotics/build
printf '# Обзор DDS\n\nDDS без брокера, см. [замеры]''(../заметки/Замеры.md).\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Обзор Zenoh\n\nZenoh, см. [старое]''(Старое.md).\n' > "robotics/обзоры/Обзор Zenoh.md"
printf '# Замеры\n\n3 мс.\n' > robotics/заметки/Замеры.md
printf 'xx\n' > robotics/build/out.txt
printf 'log\n' > robotics/run.log
printf '# Робототехника\n' > robotics/README.md
flowkit connect core robotics --description "Робототехника"
-->

## Посмотреть, что есть

<!-- run -->
```sh
flowkit check robotics
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  other_unregistered: 4
  new:
  - README.md
  - run.log
```

В `new` — только файлы, уже похожие на заметки: лежащие прямо в папке экземпляра (если это не корень проекта), в описанной папке или рядом с зарегистрированной заметкой. Остальные четыре посчитаны в `other_unregistered`. Это не запрет их регистрировать, а лишь то, что FlowKit не предлагает их сам.

## Отсеять то, что не заметки

<!-- run -->
```sh
flowkit ignore robotics --add "build/**" "*.log"
```

<!-- output -->
```
instance: robotics
ignore:
- build/**
- '*.log'
```

Шаблон задаётся относительно папки экземпляра:

- `*` не выходит за одну папку, `**` проходит через папки;
- `build/` значит то же, что `build/**`;
- шаблон без `/`, например `*.log`, действует в любой папке.

Без шаблона отсеиваются файлы, которые игнорирует git, скрытые файлы, символические ссылки, файлы самого FlowKit и вложенные экземпляры ([полный список](../contracts/ignored-files.md)).

## Зарегистрировать папки

<!-- run -->
```sh
flowkit register robotics обзоры
```

<!-- output -->
```
instance: robotics
notes:
- status: new
  path: обзоры/Обзор DDS.md
  id: обзор-dds
  type: note
  edition: 1
- status: new
  path: обзоры/Обзор Zenoh.md
  id: обзор-zenoh
  type: note
  edition: 1
  broken_prose:
  - link: Старое.md
    line: 3
    reason: missing
```

Берутся все файлы в папке и ниже, которые ничто не отсеивает. `broken_prose` называет ссылку в тексте, ведущую в никуда: о ней сообщают, файл не меняют. Если все файлы папки одного типа, `--type <type>` даст его новым; уже зарегистрированные сохранят свой. `--about`, `--id`, `--moved-from` и `--force` описывают отдельные файлы и для папки не принимаются:

<!-- run: fails -->
```sh
flowkit register robotics обзоры --about "Обзоры технологий"
```

<!-- output -->
```
error:
  code: invalid_request
  message: обзоры is a folder; about can only be given for files. Register the folder without that, then use describe for single notes.
...
```

Поэтому сначала скажите через `describe`, для чего папки, а потом заберите остальное точкой, то есть весь экземпляр:

<!-- run -->
```sh
flowkit describe robotics обзоры --about "Обзоры технологий"
flowkit describe robotics заметки --about "Замеры и наблюдения"
flowkit register robotics .
```

<!-- output -->
```
...
unchanged: 2
notes:
- status: new
  path: README.md
  id: readme
  type: note
  edition: 1
- status: new
  path: заметки/Замеры.md
  id: замеры
  type: note
  edition: 1
```

Цель достигнута, когда `flowkit check robotics` не показывает ни `new`, ни `other_unregistered`, а `flowkit map robotics` перечисляет заметки.

Если один из обнаруженных файлов оказался недоступен, остальные регистрируются, а в `skipped` видны путь, код и причина пропуска. Восстановите доступ и повторите команду для этого файла или папки. За отказ по всей команде отвечает поле `error`, например когда указан неизвестный тип. [Что можно пропустить при регистрации папки](../contracts/register-folders.md).

Каждой заметке ещё нужна строка о том, что в ней: `flowkit describe robotics обзор-dds --about "..."`. По ней другие выбирают, что читать. А ссылкам из текстов нужен [смысл](write-and-link-notes.md). Что из этого осталось, покажет [`flowkit problems`](tidy-notes.md). Если заметок слишком много, чтобы описать все сразу, опишите сначала те, что будут искать, и скажите, где остановились.

## Папка, где много файлов

Если регистрация затронула больше 20 файлов, ответ не перечисляет все. Он считает их по статусам и называет только те, что требуют внимания: ссылка в тексте без связи, ссылка в никуда, заметки, которые на файл опираются.

<!-- run -->
```sh
mkdir robotics/статьи
for n in $(seq 1 25); do printf '# Статья %s\n' "$n" > "robotics/статьи/Статья $n.md"; done
printf '# Сводка\n\nСм. [обзор](../обзоры/Обзор%%20DDS.md).\n' > "robotics/статьи/Сводка.md"
flowkit register robotics статьи
```

<!-- output -->
```
instance: robotics
summary:
  new: 26
notes:
- status: new
  path: статьи/Сводка.md
  id: сводка
  type: note
  edition: 1
  unlinked_prose:
  - target: обзор-dds
    link: ../обзоры/Обзор DDS.md
    line: 3
```

Если потом файлы поменяются: [как зарегистрировать папку ещё раз](register-again.md).
