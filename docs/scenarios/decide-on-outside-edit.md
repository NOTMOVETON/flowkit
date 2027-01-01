# Что происходит, когда я сам правлю заметку?

Правьте в любом редакторе: ничего не блокируется и не перезаписывается. Следующая сессия, заглянувшая в экземпляр, увидит, что текст не тот, что зарегистрирован, и что меняла его не она. Сама она ваш текст в карту не берёт: показывает разницу, а выбираете вы. **Принять** (`accept`) — ваш текст станет следующей редакцией. **Отменить** (`revert`) — вернётся зарегистрированный текст. Можно и **оставить** всё как есть.

```mermaid
flowchart TB
    edit["Вы поправили файл"] --> found["Новая сессия видит<br>чужую правку"]
    found --> ask{"Что вы решили?"}
    ask -->|"accept"| next["Новая редакция,<br>зависимые получают уведомление"]
    ask -->|"revert"| back["Файл снова как<br>в зарегистрированном тексте"]
    ask -->|"ничего"| keep["Карта не меняется,<br>следующая сессия спросит снова"]
```

Участвуют владелец и агент более поздней сессии. Решение в `robotics.arm` опирается на редакцию 1 обзора в `robotics`, ссылка закреплена: `robotics:обзор-dds@1`. Как это сделано — в [записи и связывании заметок](write-and-link-notes.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
mkdir -p robotics/обзоры robotics/arm/решения
printf '# Обзор DDS\n\nDDS передаёт сообщения без брокера. Задержка зависит от настроек QoS.\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Бюджет задержки\n\nНа обмен сообщениями отводим 4 мс.\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics обзоры
flowkit register robotics.arm решения
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds@1
-->

## Вы правите, следующая сессия замечает

Вы дописали строку в обзор и закрыли редактор. Позже начинается новая сессия; `tomorrow` — это её ключ сессии.

<!-- run -->
```sh
echo "Проверено на CycloneDDS." >> "robotics/обзоры/Обзор DDS.md"
flowkit open --session tomorrow
```

<!-- output -->
```
...
## Files that need attention

`check <instance>` names them. Register your own edits and new files; ask the owner about changes from outside and missing files.

- `robotics` — 1 changed outside this session
```

Агент выясняет, какой это файл:

<!-- run -->
```sh
flowkit check robotics --session tomorrow
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  changed:
  - path: обзоры/Обзор DDS.md
    id: обзор-dds
    outside: true
```

`outside: true` — правку сделал кто-то другой. Регистрация такого файла отказывает и несёт разницу и три варианта ответа, чтобы агент показал их вам:

<!-- run: fails -->
```sh
flowkit register robotics "обзоры/Обзор DDS.md" --session tomorrow
```

<!-- output -->
```
error:
  code: changed_outside
  message: 'Not registered, because the text was already changed when you came to it: обзоры/Обзор DDS.md. Show the owner the difference and ask: `accept robotics обзор-dds` keeps the text as it is now, `revert robotics обзор-dds` restores the registered text and drops every edit since, or leave it unregistered. If you made the change yourself, for example with a shell command, accept it.'
  details:
    notes:
    - path: обзоры/Обзор DDS.md
      id: обзор-dds
      added: 1
      removed: 0
...
```

Показываются до 40 строк разницы, остальные считает `diff_lines_not_shown`.

## Принять

Вы отвечаете «оставь как есть у меня, это правда». Агент выполняет:

<!-- run -->
```sh
flowkit accept robotics обзор-dds --session tomorrow
```

<!-- output -->
```
instance: robotics
notes:
- status: accepted
  path: обзоры/Обзор DDS.md
  id: обзор-dds
  type: note
  edition: 2
  dependents:
  - note: robotics.arm:бюджет-задержки
    relation: based_on
    pinned: 1
```

У заметки новая редакция, имя и ссылки прежние. `dependents` называет заметки, ссылающиеся на неё, и редакцию, на которой закреплена каждая: решение всё ещё опирается на редакцию 1. Это надо проверить: [что делать с уведомлением](check-notice.md).

## Если нужен прежний текст

Начало то же, но вы говорите, что строка была ошибкой. `revert` восстанавливает зарегистрированный текст и выбрасывает всё, что изменено после, поэтому его запускают только с вашего согласия. Здесь вы дописываете ещё одну строку, а отменяет её сессия, которая этого экземпляра ещё не видела:

<!-- run -->
```sh
echo "Черновая строка." >> "robotics/обзоры/Обзор DDS.md"
flowkit check robotics --session friday
flowkit revert robotics обзор-dds --session friday
cat "robotics/обзоры/Обзор DDS.md"
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  changed:
  - path: обзоры/Обзор DDS.md
    id: обзор-dds
    outside: true
instance: robotics
notes:
- path: обзоры/Обзор DDS.md
  status: reverted
# Обзор DDS

DDS передаёт сообщения без брокера. Задержка зависит от настроек QoS.
Проверено на CycloneDDS.
```

Строка, принятая раньше, остаётся: она часть зарегистрированного текста. Новой редакции и уведомления нет. `revert` восстанавливает и удалённый файл. Ему нужна копия зарегистрированного текста, которую FlowKit держит в `.flowkit/` на этой машине. Без неё, например после клонирования, он отвечает отказом `no_shadow` и ничего не меняет. Тогда возьмите текст из git или примите текущий.

Если оставить файл как есть, ничего не происходит: карта хранит зарегистрированный текст, поиск на этой машине находит его же, а следующая сессия спросит снова.

## Какие правки считаются вашими

Сессия считает правку чужой, если застала её при первой проверке экземпляра, при регистрации отдельного файла до первой проверки или прямо перед тем, как агент взялся за редактирование. На последующей проверке новая правка файла без отметки считается своей. Отметка также не нужна для заметки, которую сессия уже регистрировала или [недавно застала неизменённой перед редактированием](../contracts/outside-edits.md#что-запоминает-проверка-перед-правкой).

- О правке, сделанной до того, как сессия получила вводный текст проекта, спросят. Плагины выдают его в начале. Без плагина при регистрации изменённой заметки до первой проверки сессия может спросить и о собственной правке. Начните такую сессию с `flowkit open`.
- Правка во время идущей сессии ловится, когда агент собирается править эту заметку: плагин один раз останавливает правку и показывает разницу (проверено вживую в Claude Code; в Codex вживую не проверялось). Без плагина и для файлов, которые агент не правит, более поздний `register` этой сессии возьмёт ваш текст без вопроса.
- Файл с [правилом на изменение](../concepts/change-rule.md) — исключение: там вашу правку ждут, и FlowKit [берёт её сам](answer-in-file.md).

Отметки о правках извне лежат в `.flowkit/` проекта на этой машине, в git их нет. Когда плагин останавливает первую правку изменённой заметки, агент спрашивает вас в разговоре и после ответа принимает или отменяет и повторяет правку. Агент, повторивший правку без вопроса, получит `changed_outside` на следующей регистрации.

Точные правила статусов и отметок — [в контракте об обнаружении изменений](../contracts/outside-edits.md), отказы `accept` и `revert` — [в контракте о регистрации](../contracts/accept-revert.md). Заметку, которую вы поправили и перенесли, принимают под новым путём: `flowkit accept <instance> <new path> --moved-from <old path>` ([перенос заметок](move-or-delete-note.md)).
