# Что агент получает, открыв экземпляр?

`flowkit open <instance>` отдаёт вводный текст экземпляра: для чего он, его правила, папки, навыки и работы, и то, что требует внимания в нём одном. Перед ним идёт то из [вводного текста проекта](entries.md), чего сессия ещё не получала. Местные правила действуют в своём экземпляре. Общие правила расширения можно задать в [настройках пользователя](extension-rules.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core . --name wiki --description "Общие заметки"
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
printf 'instructions: Пиши заметки по-русски.\n' >> flowkit.yaml
printf 'rules: У каждого числа указывай единицу измерения.\n' >> robotics/instance.yaml
printf '# Датчик тока\n\nПоказания запаздывают на 5 мс.\n' > robotics/sensor.md
printf '# Расчёт тока\n\nСм. заметку о датчике.\n' > robotics/calc.md
flowkit register robotics sensor.md calc.md
flowkit link robotics calc based_on sensor
flowkit set robotics works.arm title="Собрать руку" status=active now="Выбираю редуктор"
flowkit set robotics works.arm-sensor title="Проверить датчик" parent=arm urgent=true
printf '# Датчик тока\n\nПоказания запаздывают на 7 мс.\n' > robotics/sensor.md
flowkit register robotics sensor.md
printf '# Датчик тока\n\nПоказания запаздывают на 9 мс.\n' > robotics/sensor.md
printf '# Редуктор\n' > robotics/gear.md
flowkit open --session first > /dev/null
-->

Сессия `first` уже открыла проект, поэтому ответ начинается с экземпляра:

<!-- run -->
```sh
flowkit open robotics --session first
```

<!-- output -->
```
# robotics

Extension: core@1.0.0
Folder: `/home/you/wiki/robotics`
Contains: `robotics.reading`. The rules of this instance do not apply there.

Робототехника

## Rules of `robotics`

У каждого числа указывай единицу измерения.

## Skills

- `robotics.use-flowkit` — The manual of FlowKit by task: find, keep notes, works, other methods, assignments, rules, feedback, repairs
- `robotics.frame` — Turn a short request into a full brief without starting the job
- `robotics.initialize` — Get to know a newly connected instance and describe what its folder already holds

## Other extensions

Open `ext:<extension>.<skill>` for a single call without an instance, with from `robotics` when it is about this one.

- `ext:reading-list` — Keep a queue of things to read and turn each into a short summary — skills: frame, read, initialize

## Works

In the order of the queue; `state robotics works.<name>` shows one completely.

- `arm` [active] — Собрать руку — now: Выбираю редуктор — also open in another session
  - `arm-sensor` [open, urgent] — Проверить датчик — also open in another session

## Files that need attention

`check <instance>` names them. Register your own edits and new files; ask the owner about changes from outside and missing files.

- `robotics` — 1 changed outside this session, 1 new

## Notices

These notes got new texts. Check whether the notes that rely on them are still right, then run `notices robotics --ack`.

- `sensor` changed, edition 1 → 2; `calc` relies on it
```

## Разделы

Каждое имя в `delivered` начинается с адреса экземпляра, например `robotics:context:skills`.

| Раздел | Имя после адреса | Что в нём |
|---|---|---|
| Адрес как заголовок | `context:description` | Расширение с версией, абсолютный путь папки, внешние и вложенные экземпляры, описание |
| Тексты расширения | `context:entry:0`, `:1`, … | [`entry`](extension-texts.md) расширения, по разделу на часть. Если `entry` показывает состояние, оно берётся текущее. У экземпляра Core их нет: с них начинается любой вводный текст проекта |
| User rules for `<id>` | `:context:user-rules:<id>`, общий для расширения | [Правила пользователя](extension-rules.md) для всех навыков расширения |
| Rules | `context:rules` | `rules` из [`instance.yaml`](instance-yaml.md) целиком при входе в экземпляр |
| What it works on | `context:facts` | Папки кода и документации и файл правил из `project` в `instance.yaml`. Факт, которым нельзя пользоваться, стоит как `Not available:` с причиной |
| Repository rules | `context:repository` | Текст файла `project.rules`, если сессия не работает внутри `project.code` (ниже) |
| Folders | `context:folders` | Папки, описанные в карте, с описаниями |
| Skills | `context:skills` | Адрес и описание каждого навыка, который не выключен |
| Other extensions | `context:extensions` | Расширения, которые можно вызвать отсюда один раз через [`ext:`](../scenarios/use-method-once.md): объявленные проектом и установленные у пользователя, если их [видно](visibility.md) из экземпляра. Поэтому список зависит от машины |
| Works | `state:works`, по имени части | Все живые работы в порядке очереди, дочерние под родителем: статус, `urgent`, название, `now`, `after` |
| Files that need attention | `storage:files` | Как во вводном тексте проекта, но для этого экземпляра |
| Changes with a rule | `storage:hooks` | Как там же, но с самой разницей, подсказкой или результатом |
| Notices | `notices:list` | Сами ждущие уведомления |
| Programs | `programs:list` | Имена [программ](programs.md) расширения, которые запускает только человек |
| Following | `following:how` | Как узнавать о происходящем, при условиях ниже |

Перед вводным текстом экземпляра сессия получает то, чего у неё ещё нет: тексты Core, корень и описание проекта, инструкции проекта и `git:driver`. Общих списков проекта нет: ни экземпляров, ни активных работ, ни внимания по всему проекту. Их даёт `flowkit open`. Что сокращается в списках, сказано в [заметке о вводном тексте проекта](entries.md).

## Когда предлагается следить за экземпляром

Последней строкой может стоять:

> Nobody tells you what happens here meanwhile. `follow robotics` changes that; run it when the person wants you to work with this instance.

Строка появляется, если в экземпляре что-то может случиться, пока агент занят другим. Достаточно одного:

- у расширения есть [программы](programs.md);
- у папки из карты есть [правило на изменение](change-rules.md);
- правило есть у зарегистрированной заметки: своё, от папки или от типа. Тип с правилом, под который ещё нет ни одной заметки, не считается.

Строки нет, когда сессия уже [следит](bindings.md) за экземпляром. Привязка к одной работе или заметке её не убирает. Если карта не читается, считаются только программы.

## Правила не спускаются внутрь

```mermaid
flowchart TB
  general["Инструкции проекта в flowkit.yaml"]
  outer["Правила экземпляра robotics"]
  subgraph robotics["robotics"]
    own["Вводный текст robotics"]
    subgraph reading["robotics.reading"]
      inner["Вводный текст robotics.reading"]
    end
  end
  general --> own
  general --> inner
  outer --> own
```

Инструкции проекта получают все экземпляры, а правила `robotics` — только он сам. `robotics.reading` лежит внутри `robotics`, его вводный текст так и говорит, но правила о единицах измерения в нём нет:

<!-- run -->
```sh
flowkit open robotics.reading --session first
```

<!-- output -->
```
# robotics.reading

Extension: reading-list@1.0.0
Folder: `/home/you/wiki/robotics/reading`
Lies inside: `robotics`. Their rules do not apply here.

Keep a queue of things to read and turn each into a short summary

# Reading list
...
## Folders

- `sources` — Texts that were read, one note for each
- `summaries` — Summaries, one for each source and question
...
```

## Правила репозитория не читаются дважды

Среда агента часто сама читает `AGENTS.md` или `CLAUDE.md` рабочей папки. Поэтому `open` принимает `--cwd <absolute folder>` — абсолютный путь рабочей папки сессии. Если она равна `project.code` или лежит внутри, раздел `context:repository` пропускается, а путь к файлу остаётся в разделе «What it works on». Символические ссылки в пути сначала раскрываются. Без `--cwd` или с папкой вне кода текст выдаётся. Плагины передают `cwd` сами. Относительный путь отклоняется с `invalid_path`.

## Как заметить нарушение

Гарантия нарушена, если во вводном тексте вложенного экземпляра есть правила внешнего.
