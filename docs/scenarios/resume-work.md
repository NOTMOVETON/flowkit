# Как продолжить работу, если сессия оборвалась?

Просто начните новую сессию. Зарегистрированные заметки, ссылки и запись работы лежат в проекте, а вводный текст новой сессии называет активные работы и то, что осталось незаписанным. Агент читает запись работы и открывает навык с `--work`.

Участвуют вы и агент в новой сессии. Начальное состояние: проект с экземпляром `robotics.reading` и конспектом `zaderzhka`, который записала прежняя сессия.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
mkdir -p robotics/reading/summaries
printf '# Задержка DDS\n\nЗадержка зависит от настроек QoS.\n' > robotics/reading/summaries/zaderzhka.md
flowkit register robotics.reading summaries/zaderzhka.md --type summary --about "От чего зависит задержка DDS"
-->

## Сессия обрывается

Сессия кончилась посреди работы `queue`: окно закрыли или пропала история разговора. Перед этим агент ещё раз поправил конспект и не зарегистрировал правку. Следующая сессия приходит с другим ключом и видит и работу, и то, что происходило.

<!-- run -->
```sh
flowkit set robotics.reading works.queue title="Очередь чтения" > /dev/null
flowkit set robotics.reading works.queue status=active now="Читаю раздел про QoS" open+="Что даёт deadline?" > /dev/null
echo "Уточнить цифры по Reliability." >> robotics/reading/summaries/zaderzhka.md
flowkit open --session next-day
```

<!-- output -->
```
...
## Active works

- `robotics.reading` · `queue` — Очередь чтения — now: Читаю раздел про QoS — also open in another session

## Files that need attention

`check <instance>` names them. Register your own edits and new files; ask the owner about changes from outside and missing files.

- `robotics.reading` — 1 changed outside this session
```

Что сохранилось:

- каждая зарегистрированная заметка и ссылка;
- запись работы с `question`, `now`, `open` и `materials`;
- незарегистрированная правка — в самом файле.

Чего не происходит: FlowKit не регистрирует эту правку за новую сессию, потому что сделала её не она. Он обходится с правкой как с вашей и спрашивает, что с ней делать ([как решить о правке извне](decide-on-outside-edit.md)). С плагином это редкий случай, потому что правки инструментами редактирования регистрируются сразу. Так бывает с файлами, изменёнными командами оболочки, или без плагина.

Пометка `also open in another session` — это отметка, а не блокировка: другая сессия трогала эту работу за последние 12 часов.

## Новая сессия берёт работу

Она читает запись и продолжает:

<!-- run -->
```sh
flowkit state robotics.reading works.queue --session next-day
```

<!-- output -->
```
instance: robotics.reading
state:
  works.queue:
    title: Очередь чтения
    status: active
    open:
    - Что даёт deadline?
    now: Читаю раздел про QoS
...
open_in_another_session:
- works.queue
```

Потом она открывает навык с `--work queue`. С этого момента она тоже ведёт работу и узнаёт о переменах в ней и в её материалах. Чтобы вести работу одной, новая сессия выполняет `set` с `status=active`. Прежние ведущие получают [отчёт о перехвате](../contracts/carrying-work.md).

Если работа была на паузе, открытие навыка позволяет сверить инструкцию и запись работы. Когда можно снова взяться за неё, выполните `set` с `status=active`.

## Тот же разговор после сокращения истории

В том же разговоре историю сократили, и текстов, полученных сессией, в её контексте больше нет, а FlowKit всё ещё считает их доставленными. `flowkit reset` забывает, что сессии уже говорили, и следующий `open` выдаёт всё заново. Плагин для Claude Code делает это сам после `/clear`, возобновления и сжатия разговора. Без плагина команду должен выполнить агент.
