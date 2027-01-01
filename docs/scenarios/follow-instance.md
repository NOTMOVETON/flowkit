# Как сделать, чтобы сессия узнавала о новостях экземпляра?

Скажите агенту работать с этим экземпляром, и он выполнит `flowkit follow <instance>`. С этого момента сессия узнаёт, когда кто-то другой создаёт, меняет или закрывает там работу, правит файл с правилом на изменение или кладёт новый файл в папку с правилом. Кончает это `unfollow`. Открытие экземпляра, чтение и поиск ни к чему сессию не привязывают.

Участвуете вы и две сессии агентов: ваша и ещё одна, работающая в том же проекте в то же время. Начальное состояние: в `robotics.reading` есть папка `входящие` с правилом на изменение, куда кладут новые тексты. Ваша сессия уже ведёт работу `расчёт` в `robotics.arm` и написала там заметку `бюджет-задержки` с правилом.

```mermaid
flowchart LR
    follow["follow экземпляра"] --> binding["Привязки сессии"]
    work["Ведёт работу"] --> binding
    note["Написала заметку с правилом"] --> binding
    binding --> news["Новости сессии"]
    others["Чужие изменения"] --> news
```

На схеме: сессия привязывается тремя способами, а новостью для неё становится чужое изменение того, к чему она привязана.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
mkdir -p robotics/arm/решения robotics/reading/входящие
flowkit describe robotics.reading входящие --about "Присланные тексты" --on-change '{hint: "Добавь в очередь чтения."}'
printf '# Бюджет задержки\n\n4 мс.\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.arm "решения/Бюджет задержки.md"
flowkit describe robotics.arm бюджет-задержки --on-change notify
echo "Запас?" >> "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.arm "решения/Бюджет задержки.md"
flowkit set robotics.arm works.расчёт title="Расчёт задержки" status=active
-->

## Начать следить

<!-- run -->
```sh
flowkit follow robotics.reading
```

<!-- output -->
```
bound:
- instance: robotics.arm
  why: work
  work: works.расчёт
- instance: robotics.arm
  why: wrote
  note: бюджет-задержки
  path: решения/Бюджет задержки.md
- instance: robotics.reading
  why: follow
```

Ответ перечисляет всё, что привязывает сессию, с причиной: экземпляр, за которым она следит, [работу, которую она ведёт](../concepts/binding.md), и написанную ею заметку с правилом. Команда понадобилась только для первого. То, что уже лежало там, когда вы начали следить, новостью не считается.

## Приходят новости

Другая сессия, здесь с ключом `other`, кладёт текст в очередь чтения и заводит для него работу, а вы бросаете файл во `входящие`. Если вашу сессию ничто не будит, она ждёт:

<!-- run -->
```sh
flowkit set robotics.reading queue.qos title="Статья про QoS" status=waiting --session other
flowkit set robotics.reading works.qos title="Разобрать QoS" --session other
printf '# Прислали\n\nЗаметка про Zenoh.\n' > robotics/reading/входящие/zenoh.md
flowkit wait robotics.reading --timeout 30
```

<!-- output -->
```
...
Work `works.qos` of `robotics.reading` (Разобрать QoS) is new.
- status: open

входящие/zenoh.md is new in `robotics.reading` and not registered. Read the file; `register robotics.reading входящие/zenoh.md` makes it a note.

Добавь в очередь чтения.

If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.
```

Сессия узнаёт о работе и о новом файле вместе с подсказкой, заданной для папки. О записи в очереди она не узнаёт: тем, кто следит, говорят о работах и о файлах под правилом, но не о других частях состояния.

Последний абзац велит агенту не бросать начатое. С `urgent: true` в правиле или `urgent=true` у работы этот абзац велит заняться изменением сразу:

<!-- run -->
```sh
flowkit set robotics.reading works.qos urgent=true --session other
flowkit wait robotics.reading --timeout 30
```

<!-- output -->
```
...
Work `works.qos` of `robotics.reading` (Разобрать QoS) changed.
- urgent: true

This is urgent, handle it now: `works.qos` of `robotics.reading`.
```

Цель достигнута: сессия знает, что другие делают в списке чтения, и не открывает его заново. В Claude Code с плагином ждать не нужно: изменение файла или работы, за которыми следят, будит простаивающую сессию тем же текстом. Будит ли новый файл в папке сразу, вживую не проверено; если нет, о нём скажут со следующим событием. В других средах агент вызывает `flowkit wait <instance>` ради следующего события там или `flowkit wait` ради любого, к которому привязан. Как доставляет каждая среда — [в её таблице](../contracts/environments.md).

## Что не новость

Сессия никогда не узнаёт о своих же изменениях. Новость — то, что сделал кто-то другой: другая сессия, программа или вы в редакторе. Здесь ваша сессия пишет в работу, за которой следит, и ожидание кончается ничем:

<!-- run -->
```sh
flowkit set robotics.reading works.qos now="Начинаю"
flowkit wait robotics.reading --timeout 1
```

<!-- output -->
```
...
Nothing happened within 1 seconds that this session is bound to.
```

Третья сессия, ни к чему не привязанная, ничего об этом не услышит. Она ничего не теряет: вводный текст экземпляра показывает изменённые и новые файлы, уведомления и работы каждому, кто его открывает. Две сессии, привязанные к одному, узнают обе, каждая один раз. Сообщения, ждущие привязанную сессию, хранятся сутки ([события](../contracts/events.md)).

## Когда другая сессия забирает вашу работу

Сессия, которая ставит работе `status=active`, забирает её у всех остальных, даже если работа уже была активной:

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт status=active --session other
flowkit follow
flowkit wait robotics.arm --timeout 1
```

<!-- output -->
```
...
bound:
- instance: robotics.arm
  why: wrote
  note: бюджет-задержки
  path: решения/Бюджет задержки.md
- instance: robotics.reading
  why: follow
Work `works.расчёт` of `robotics.arm` (Расчёт задержки) was taken over by another session.

If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.
```

Работа пропала из списка привязок. Ваша сессия получила один отчёт о перехвате. Чтобы и дальше узнавать о работах экземпляра, запустите `flowkit follow robotics.arm`. О перехвате здесь сообщает командная строка. Пробуждение агента при перехвате вживую не проверяли. Что приходит при закрытии работы, описано в [контракте о ведении работы](../contracts/carrying-work.md).

## Перестать слушать

`unfollow` снимает слежение, ведение работ и привязки к написанным там заметкам. Ожидающие отчёты по этим привязкам тоже пропадают.

<!-- run -->
```sh
flowkit unfollow robotics.reading
flowkit unfollow robotics.arm
```

<!-- output -->
```
changed: true
bound:
- instance: robotics.arm
  why: wrote
  note: бюджет-задержки
  path: решения/Бюджет задержки.md
changed: true
bound: []
```

Когда не осталось ничего, ожидание новостей не кончилось бы никогда, поэтому в нём отказывают:

<!-- run: fails -->
```sh
flowkit wait
```

<!-- output -->
```
error:
  code: nothing_followed
  message: This session is bound to nothing, so no event would end the wait. `follow <instance>` binds it, or name the notes to wait for.
...
```

Чтобы дождаться одного файла, ни за чем не следя, назовите его: `flowkit wait <instance> <note>` ([ответить в файле](answer-in-file.md)). Сессию, которой не пользовались 30 дней, забывают вместе с привязками. Точные правила — [в контракте о привязках](../contracts/binding-lifetime.md).
